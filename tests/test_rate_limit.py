from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv6Address
from threading import BoundedSemaphore
from unittest.mock import Mock
from uuid import uuid4

import pytest

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.transaction import transaction
from app.main import application
from app.repositories import rate_limit_repository
from app.services import rate_limit_service

import app.security.password as password_module


PASSWORD = "PytestSecurity123!"


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def contexto_rate_limit(monkeypatch):

    ip = str(IPv6Address(uuid4().int))

    usuario = f"pytest_{uuid4().hex}"

    monkeypatch.setattr(
        rate_limit_service,
        "AUTH_RATE_LIMIT_IP_ATTEMPTS",
        10,
    )

    monkeypatch.setattr(
        rate_limit_service,
        "AUTH_RATE_LIMIT_USER_ATTEMPTS",
        5,
    )

    monkeypatch.setattr(
        rate_limit_service,
        "AUTH_RATE_LIMIT_WINDOW_SECONDS",
        900,
    )

    ip_identifier = (
        rate_limit_service._generar_identificador(
            scope="ip",
            value=ip,
        )
    )

    user_identifier = (
        rate_limit_service._generar_identificador(
            scope="ip_user",
            value=f"{ip}|{usuario}",
        )
    )

    try:

        yield {
            "ip": ip,
            "usuario": usuario,
            "ip_identifier": ip_identifier,
            "user_identifier": user_identifier,
        }

    finally:

        with transaction() as conn:

            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    DELETE FROM public.auth_rate_limits
                    WHERE identifier IN (%s, %s)
                    """,
                    (
                        ip_identifier,
                        user_identifier,
                    ),
                )


def registrar_intento(contexto):

    rate_limit_service.verificar_limite_login(
        client_ip=contexto["ip"],
        usuario=contexto["usuario"],
    )


def obtener_intentos(scope, identifier):

    with transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT attempts
                FROM public.auth_rate_limits
                WHERE scope = %s
                  AND identifier = %s
                """,
                (scope, identifier),
            )

            resultado = cursor.fetchone()

            return resultado[0] if resultado else None


# ==========================================
# RATE LIMITING
# ==========================================

def test_primer_intento_permitido(
    contexto_rate_limit,
):

    registrar_intento(contexto_rate_limit)

    assert obtener_intentos(
        "ip",
        contexto_rate_limit["ip_identifier"],
    ) == 1

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 1


def test_cinco_intentos_permitidos(
    contexto_rate_limit,
):

    for _ in range(5):

        registrar_intento(contexto_rate_limit)

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 5


def test_sexto_intento_bloqueado(
    contexto_rate_limit,
):

    for _ in range(5):

        registrar_intento(contexto_rate_limit)

    with pytest.raises(HTTPException) as error:

        registrar_intento(contexto_rate_limit)

    assert error.value.status_code == 429

    assert 1 <= int(
        error.value.headers["Retry-After"]
    ) <= 900


def test_intento_bloqueado_persiste(
    contexto_rate_limit,
):

    for _ in range(5):

        registrar_intento(contexto_rate_limit)

    with pytest.raises(HTTPException):

        registrar_intento(contexto_rate_limit)

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 6


def test_limite_por_ip(
    contexto_rate_limit,
    monkeypatch,
):

    monkeypatch.setattr(
        rate_limit_service,
        "AUTH_RATE_LIMIT_IP_ATTEMPTS",
        3,
    )

    monkeypatch.setattr(
        rate_limit_service,
        "AUTH_RATE_LIMIT_USER_ATTEMPTS",
        3,
    )

    for _ in range(3):

        registrar_intento(contexto_rate_limit)

    with pytest.raises(HTTPException) as error:

        registrar_intento(contexto_rate_limit)

    assert error.value.status_code == 429

    assert obtener_intentos(
        "ip",
        contexto_rate_limit["ip_identifier"],
    ) == 4

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 3


def test_ventana_expirada_reinicia_contador(
    contexto_rate_limit,
):

    for _ in range(5):

        registrar_intento(contexto_rate_limit)

    with transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                UPDATE public.auth_rate_limits
                SET expires_at =
                    clock_timestamp() - INTERVAL '1 second'
                WHERE identifier IN (%s, %s)
                """,
                (
                    contexto_rate_limit["ip_identifier"],
                    contexto_rate_limit["user_identifier"],
                ),
            )

    registrar_intento(contexto_rate_limit)

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 1

    assert obtener_intentos(
        "ip",
        contexto_rate_limit["ip_identifier"],
    ) == 1


def test_normalizacion_identificador(
    contexto_rate_limit,
):

    registrar_intento(contexto_rate_limit)

    rate_limit_service.verificar_limite_login(
        client_ip=contexto_rate_limit["ip"],
        usuario=(
            f"  {contexto_rate_limit['usuario'].upper()}  "
        ),
    )

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 2


def test_identificadores_no_contienen_datos_originales(
    contexto_rate_limit,
):

    identificador = contexto_rate_limit["user_identifier"]

    assert len(identificador) == 64

    assert contexto_rate_limit["usuario"] not in identificador

    assert contexto_rate_limit["ip"] not in identificador

    assert all(
        caracter in "0123456789abcdef"
        for caracter in identificador
    )


# ==========================================
# CONCURRENCIA
# ==========================================

def test_intentos_concurrentes(
    contexto_rate_limit,
):

    def intentar():

        try:

            registrar_intento(contexto_rate_limit)

            return 200

        except HTTPException as error:

            return error.status_code

    with ThreadPoolExecutor(max_workers=8) as executor:

        futures = [
            executor.submit(intentar)
            for _ in range(8)
        ]

        resultados = [
            future.result(timeout=30)
            for future in futures
        ]

    assert resultados.count(200) == 5

    assert resultados.count(429) == 3

    assert obtener_intentos(
        "ip",
        contexto_rate_limit["ip_identifier"],
    ) == 8

    assert obtener_intentos(
        "ip_user",
        contexto_rate_limit["user_identifier"],
    ) == 6


# ==========================================
# LIMPIEZA
# ==========================================

def test_limpieza_registros_expirados(
    contexto_rate_limit,
):

    registrar_intento(contexto_rate_limit)

    with transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                UPDATE public.auth_rate_limits
                SET expires_at =
                    clock_timestamp() - INTERVAL '1 second'
                WHERE scope = 'ip_user'
                  AND identifier = %s
                """,
                (
                    contexto_rate_limit["user_identifier"],
                ),
            )

    # Ejecutamos la limpieza dentro de una transacción
    # que revertimos para no eliminar otros registros.

    with pytest.raises(RuntimeError, match="rollback_test"):

        with transaction() as conn:

            eliminados = (
                rate_limit_repository.delete_expired_limits(
                    conn=conn,
                )
            )

            assert eliminados >= 1

            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM public.auth_rate_limits
                    WHERE scope = 'ip_user'
                      AND identifier = %s
                    """,
                    (
                        contexto_rate_limit["user_identifier"],
                    ),
                )

                assert cursor.fetchone()[0] == 0

                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM public.auth_rate_limits
                    WHERE scope = 'ip'
                      AND identifier = %s
                    """,
                    (
                        contexto_rate_limit["ip_identifier"],
                    ),
                )

                assert cursor.fetchone()[0] == 1

            raise RuntimeError("rollback_test")


# ==========================================
# INTEGRACIÓN HTTP
# ==========================================

def test_login_rate_limit_http(monkeypatch):

    from app.routers import auth_router

    verificar_limite = Mock(
        side_effect=HTTPException(
            status_code=429,
            detail="Demasiados intentos",
            headers={
                "Retry-After": "60",
            },
        )
    )

    login_mock = Mock()

    monkeypatch.setattr(
        auth_router,
        "verificar_limite_login",
        verificar_limite,
    )

    monkeypatch.setattr(
        auth_router,
        "login",
        login_mock,
    )

    with_client = TestClient(application)

    try:

        response = with_client.post(
            "/auth/login",
            json={
                "usuario": "pytest_rate_limit",
                "password": PASSWORD,
            },
        )

        assert response.status_code == 429

        assert response.headers["Retry-After"] == "60"

        verificar_limite.assert_called_once()

        login_mock.assert_not_called()

    finally:

        with_client.close()


# ==========================================
# FORMATO ARGON2
# ==========================================

@pytest.mark.parametrize(
    "transformacion",
    [
        lambda value: value.replace(
            "m=65536",
            "m=65536,m=65536",
        ),

        lambda value: value.replace(
            ",t=3",
            "",
        ),

        lambda value: value.replace(
            ",p=4",
            ",p=4,x=1",
        ),

        lambda value: value + "=",

        lambda value: value + "!",
    ],
)
def test_hash_malformado_rechazado(
    transformacion,
    monkeypatch,
):

    hash_valido = password_module.hash_password(
        PASSWORD
    )

    hash_invalido = transformacion(hash_valido)

    verificador = Mock()

    monkeypatch.setattr(
        password_module.password_hash,
        "verify",
        verificador,
    )

    assert password_module.verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    verificador.assert_not_called()


# ==========================================
# SEMÁFORO CRIPTOGRÁFICO
# ==========================================

def test_capacidad_criptografica_agotada(
    monkeypatch,
):

    semaforo = BoundedSemaphore(1)

    monkeypatch.setattr(
        password_module,
        "_crypto_semaphore",
        semaforo,
    )

    monkeypatch.setattr(
        password_module,
        "AUTH_CRYPTO_WAIT_SECONDS",
        0,
    )

    generador = Mock()

    monkeypatch.setattr(
        password_module.password_hash,
        "hash",
        generador,
    )

    semaforo.acquire()

    try:

        with pytest.raises(HTTPException) as error:

            password_module.hash_password(PASSWORD)

        assert error.value.status_code == 503

        generador.assert_not_called()

    finally:

        semaforo.release()


def test_semaforo_se_libera_despues_de_error(
    monkeypatch,
):

    semaforo = BoundedSemaphore(1)

    monkeypatch.setattr(
        password_module,
        "_crypto_semaphore",
        semaforo,
    )

    monkeypatch.setattr(
        password_module.password_hash,
        "hash",
        Mock(
            side_effect=RuntimeError(
                "Error criptografico simulado"
            )
        ),
    )

    with pytest.raises(RuntimeError):

        password_module.hash_password(PASSWORD)

    assert semaforo.acquire(blocking=False)

    semaforo.release()


def test_semaforo_se_libera_despues_de_exito(
    monkeypatch,
):

    semaforo = BoundedSemaphore(1)

    monkeypatch.setattr(
        password_module,
        "_crypto_semaphore",
        semaforo,
    )

    hash_generado = password_module.hash_password(
        PASSWORD
    )

    assert password_module.verify_password(
        PASSWORD,
        hash_generado,
    ) is True

    assert semaforo.acquire(blocking=False)

    semaforo.release()