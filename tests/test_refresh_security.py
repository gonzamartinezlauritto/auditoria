
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.cookies import SimpleCookie
from threading import Barrier
from uuid import uuid4

import httpx
import pytest

from app.config import (
    AUTH_COOKIE_NAME,
    AUTH_COOKIE_SECURE,
    AUTH_COOKIE_SAMESITE,
)

from app.core.transaction import transaction

from app.security.jwt import decode_access_token

from app.security.refresh_token import (
    generate_refresh_token,
    hash_refresh_token,
)


BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 30.0

PASSWORD = "PytestPassword123!"

REFRESH_ENDPOINT = "/auth/refresh"


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def verificar_status(response, status_esperado):

    assert response.status_code == status_esperado, (
        f"HTTP esperado: {status_esperado}. "
        f"HTTP recibido: {response.status_code}."
    )


def verificar_error(response, status, codigo):

    verificar_status(response, status)

    resultado = response.json()

    assert resultado["ok"] is False
    assert resultado["error"]["code"] == codigo


def verificar_headers_seguridad(response):

    assert response.headers.get(
        "Cache-Control"
    ) == "no-store"

    assert response.headers.get(
        "Pragma"
    ) == "no-cache"


def generar_usuario():

    identificador = uuid4().hex[:16]

    return {
        "username": f"pytest_{identificador}",
        "nombre": "Usuario Temporal Refresh",
        "email": f"pytest_{identificador}@example.com",
        "password": PASSWORD,
        "rol": "operador",
    }


def obtener_cookie_refresh(response):

    cookies = SimpleCookie()

    for header in response.headers.get_list(
        "set-cookie"
    ):

        cookies.load(header)

    assert AUTH_COOKIE_NAME in cookies

    return cookies[AUTH_COOKIE_NAME]


def obtener_refresh_token(response):

    cookie = obtener_cookie_refresh(response)

    assert cookie.value

    return cookie.value


def iniciar_sesion(client, username):

    response = client.post(
        "/auth/login",
        json={
            "usuario": username,
            "password": PASSWORD,
        },
    )

    verificar_status(response, 200)

    resultado = response.json()

    access_token = resultado["access_token"]

    refresh_token = obtener_refresh_token(
        response
    )

    payload = decode_access_token(
        access_token
    )

    client.headers["Authorization"] = (
        f"Bearer {access_token}"
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "session_id": payload["sid"],
        "session_expires_at": (
            resultado["session_expires_at"]
        ),
        "usuario_id": resultado["usuario"]["id"],
    }


def enviar_refresh(token):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        return client.post(
            REFRESH_ENDPOINT,
            headers={
                "Cookie": (
                    f"{AUTH_COOKIE_NAME}={token}"
                ),
            },
        )


def consultar_usuario(access_token):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        return client.get(
            "/users/me",
            headers={
                "Authorization": (
                    f"Bearer {access_token}"
                ),
            },
        )


def verificar_refresh_exitoso(response):

    verificar_status(response, 200)

    verificar_headers_seguridad(response)

    resultado = response.json()

    assert resultado.get("access_token")
    assert resultado["token_type"] == "bearer"
    assert resultado.get("session_expires_at")
    assert resultado.get("usuario")

    assert "refresh_token" not in resultado
    assert "password" not in resultado
    assert "password_hash" not in resultado

    refresh_token = obtener_refresh_token(
        response
    )

    assert refresh_token not in response.text

    return resultado


def obtener_sesion(session_id):

    sql = """
        SELECT
            id,
            usuario_id,
            created_at,
            expires_at,
            revoked_at,
            updated_at
        FROM public.sesiones_usuario
        WHERE id = %s
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                sql,
                (str(session_id),),
            )

            resultado = cur.fetchone()

            assert resultado is not None

    return {
        "id": resultado[0],
        "usuario_id": resultado[1],
        "created_at": resultado[2],
        "expires_at": resultado[3],
        "revoked_at": resultado[4],
        "updated_at": resultado[5],
    }


def obtener_token_db(refresh_token):

    sql = """
        SELECT
            id,
            sesion_id,
            token_hash,
            created_at,
            used_at
        FROM public.refresh_tokens
        WHERE token_hash = %s
    """

    token_hash = hash_refresh_token(
        refresh_token
    )

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                sql,
                (token_hash,),
            )

            resultado = cur.fetchone()

            assert resultado is not None

    return {
        "id": resultado[0],
        "sesion_id": resultado[1],
        "token_hash": resultado[2],
        "created_at": resultado[3],
        "used_at": resultado[4],
    }


def contar_tokens_sesion(session_id):

    sql = """
        SELECT
            COUNT(*),
            COUNT(*) FILTER (
                WHERE used_at IS NULL
            ),
            COUNT(*) FILTER (
                WHERE used_at IS NOT NULL
            )
        FROM public.refresh_tokens
        WHERE sesion_id = %s
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                sql,
                (str(session_id),),
            )

            total, disponibles, consumidos = (
                cur.fetchone()
            )

    return {
        "total": total,
        "disponibles": disponibles,
        "consumidos": consumidos,
    }


def expirar_sesion_temporal(
    session_id,
    usuario_id,
):

    # Solamente modifica sesiones pertenecientes
    # a usuarios temporales creados por pytest.

    sql = """
        UPDATE public.sesiones_usuario AS s
        SET
            created_at = (
                clock_timestamp() - INTERVAL '2 hours'
            ),
            expires_at = (
                clock_timestamp() - INTERVAL '1 hour'
            ),
            updated_at = clock_timestamp()
        FROM public.usuarios AS u
        WHERE s.id = %s
          AND s.usuario_id = %s
          AND u.id = s.usuario_id
          AND LEFT(u.username, 7) = 'pytest_'
          AND s.revoked_at IS NULL
        RETURNING s.id
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                sql,
                (
                    str(session_id),
                    usuario_id,
                ),
            )

            assert cur.fetchone() is not None


# =========================================================
# FIXTURE - USUARIO TEMPORAL
# =========================================================

@pytest.fixture
def usuario_temporal(admin_client):

    datos = generar_usuario()

    response = admin_client.post(
        "/users",
        json=datos,
    )

    verificar_status(response, 201)

    usuario_id = response.json()["id"]

    try:

        yield {
            "id": usuario_id,
            "username": datos["username"],
        }

    finally:

        response = admin_client.delete(
            f"/users/{usuario_id}"
        )

        assert response.status_code in (200, 404), (
            "No se pudo eliminar el usuario temporal. "
            f"ID: {usuario_id}. "
            f"HTTP: {response.status_code}."
        )


# =========================================================
# FIXTURE - SESIÓN TEMPORAL
# =========================================================

@pytest.fixture
def sesion_temporal(usuario_temporal):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        sesion = iniciar_sesion(
            client,
            usuario_temporal["username"],
        )

        try:

            yield sesion

        finally:

            client.post("/auth/logout")


# =========================================================
# GENERACIÓN Y HASH
# =========================================================

def test_refresh_token_generation_is_unique():

    tokens = [
        generate_refresh_token()
        for _ in range(100)
    ]

    assert all(tokens)

    assert len(set(tokens)) == 100


def test_refresh_token_hash_is_deterministic():

    token = generate_refresh_token()

    hash_1 = hash_refresh_token(token)
    hash_2 = hash_refresh_token(token)

    assert hash_1 == hash_2
    assert len(hash_1) == 64
    assert hash_1 != token

    assert all(
        caracter in "0123456789abcdef"
        for caracter in hash_1
    )


def test_different_refresh_tokens_have_different_hashes():

    token_1 = generate_refresh_token()
    token_2 = generate_refresh_token()

    assert hash_refresh_token(
        token_1
    ) != hash_refresh_token(
        token_2
    )


# =========================================================
# VALIDACIÓN DE ENTRADA
# =========================================================

def test_refresh_requires_cookie(client):

    response = client.post(
        REFRESH_ENDPOINT
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    verificar_headers_seguridad(response)


@pytest.mark.parametrize(
    "token",
    [
        "",
        "invalid-refresh-token",
        "a" * 4097,
    ],
    ids=[
        "empty",
        "invalid",
        "too-long",
    ],
)
def test_refresh_rejects_invalid_token(token):

    response = enviar_refresh(token)

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    verificar_headers_seguridad(response)

    if token:

        assert token not in response.text


# =========================================================
# REFRESH EXITOSO
# =========================================================

def test_refresh_success(sesion_temporal):

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    resultado = verificar_refresh_exitoso(
        response
    )

    assert resultado["usuario"]["id"] == (
        sesion_temporal["usuario_id"]
    )

    response = consultar_usuario(
        resultado["access_token"]
    )

    verificar_status(response, 200)


def test_refresh_rotates_refresh_token(
    sesion_temporal,
):

    token_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        token_anterior
    )

    verificar_refresh_exitoso(response)

    token_nuevo = obtener_refresh_token(
        response
    )

    assert token_nuevo != token_anterior


def test_refresh_generates_new_access_token(
    sesion_temporal,
):

    access_anterior = (
        sesion_temporal["access_token"]
    )

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    resultado = verificar_refresh_exitoso(
        response
    )

    access_nuevo = resultado["access_token"]

    assert access_nuevo != access_anterior

    payload_anterior = decode_access_token(
        access_anterior
    )

    payload_nuevo = decode_access_token(
        access_nuevo
    )

    assert payload_nuevo["jti"] != (
        payload_anterior["jti"]
    )

    assert payload_nuevo["sid"] == (
        payload_anterior["sid"]
    )


def test_refresh_preserves_session_id(
    sesion_temporal,
):

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    resultado = verificar_refresh_exitoso(
        response
    )

    payload = decode_access_token(
        resultado["access_token"]
    )

    assert payload["sid"] == (
        sesion_temporal["session_id"]
    )


# =========================================================
# PERSISTENCIA DE TOKENS
# =========================================================

def test_refresh_token_is_stored_as_hash(
    sesion_temporal,
):

    refresh_token = (
        sesion_temporal["refresh_token"]
    )

    token_db = obtener_token_db(
        refresh_token
    )

    assert token_db["token_hash"] == (
        hash_refresh_token(refresh_token)
    )

    assert token_db["token_hash"] != (
        refresh_token
    )

    assert token_db["used_at"] is None

    assert str(token_db["sesion_id"]) == (
        sesion_temporal["session_id"]
    )


def test_refresh_marks_previous_token_as_used(
    sesion_temporal,
):

    token_anterior = (
        sesion_temporal["refresh_token"]
    )

    token_db_antes = obtener_token_db(
        token_anterior
    )

    assert token_db_antes["used_at"] is None

    response = enviar_refresh(
        token_anterior
    )

    verificar_refresh_exitoso(response)

    token_db_despues = obtener_token_db(
        token_anterior
    )

    assert token_db_despues["used_at"] is not None

    assert token_db_despues["used_at"] >= (
        token_db_despues["created_at"]
    )


def test_refresh_stores_new_unused_token(
    sesion_temporal,
):

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    verificar_refresh_exitoso(response)

    token_nuevo = obtener_refresh_token(
        response
    )

    token_db = obtener_token_db(
        token_nuevo
    )

    assert token_db["used_at"] is None

    assert str(token_db["sesion_id"]) == (
        sesion_temporal["session_id"]
    )


def test_refresh_preserves_token_history(
    sesion_temporal,
):

    session_id = (
        sesion_temporal["session_id"]
    )

    antes = contar_tokens_sesion(
        session_id
    )

    assert antes == {
        "total": 1,
        "disponibles": 1,
        "consumidos": 0,
    }

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    verificar_refresh_exitoso(response)

    despues = contar_tokens_sesion(
        session_id
    )

    assert despues == {
        "total": 2,
        "disponibles": 1,
        "consumidos": 1,
    }


# =========================================================
# REUTILIZACIÓN DE REFRESH TOKEN
# =========================================================

def test_refresh_rejects_consumed_token(
    sesion_temporal,
):

    token_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        token_anterior
    )

    verificar_refresh_exitoso(response)

    response = enviar_refresh(
        token_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )


def test_refresh_reuse_revokes_database_session(
    sesion_temporal,
):

    session_id = (
        sesion_temporal["session_id"]
    )

    token_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        token_anterior
    )

    verificar_refresh_exitoso(response)

    sesion = obtener_sesion(session_id)

    assert sesion["revoked_at"] is None

    response = enviar_refresh(
        token_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    sesion = obtener_sesion(session_id)

    assert sesion["revoked_at"] is not None


def test_refresh_reuse_revokes_old_access_token(
    sesion_temporal,
):

    access_anterior = (
        sesion_temporal["access_token"]
    )

    refresh_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_refresh_exitoso(response)

    response = consultar_usuario(
        access_anterior
    )

    verificar_status(response, 200)

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    response = consultar_usuario(
        access_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_session",
    )


def test_refresh_reuse_revokes_new_access_token(
    sesion_temporal,
):

    refresh_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        refresh_anterior
    )

    resultado = verificar_refresh_exitoso(
        response
    )

    access_nuevo = resultado["access_token"]

    response = consultar_usuario(
        access_nuevo
    )

    verificar_status(response, 200)

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    response = consultar_usuario(
        access_nuevo
    )

    verificar_error(
        response,
        401,
        "invalid_session",
    )


def test_refresh_reuse_revokes_new_refresh_token(
    sesion_temporal,
):

    refresh_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_refresh_exitoso(response)

    refresh_nuevo = obtener_refresh_token(
        response
    )

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    response = enviar_refresh(
        refresh_nuevo
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )


def test_refresh_reuse_does_not_generate_more_tokens(
    sesion_temporal,
):

    session_id = (
        sesion_temporal["session_id"]
    )

    refresh_anterior = (
        sesion_temporal["refresh_token"]
    )

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_refresh_exitoso(response)

    antes = contar_tokens_sesion(
        session_id
    )

    response = enviar_refresh(
        refresh_anterior
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    despues = contar_tokens_sesion(
        session_id
    )

    assert despues == antes


# =========================================================
# AISLAMIENTO ENTRE SESIONES
# =========================================================

def test_refresh_reuse_preserves_independent_session(
    usuario_temporal,
    sesion_temporal,
):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as segundo_client:

        segunda_sesion = iniciar_sesion(
            segundo_client,
            usuario_temporal["username"],
        )

        try:

            assert segunda_sesion["session_id"] != (
                sesion_temporal["session_id"]
            )

            refresh_anterior = (
                sesion_temporal["refresh_token"]
            )

            response = enviar_refresh(
                refresh_anterior
            )

            verificar_refresh_exitoso(response)

            response = enviar_refresh(
                refresh_anterior
            )

            verificar_error(
                response,
                401,
                "invalid_refresh_token",
            )

            response = consultar_usuario(
                segunda_sesion["access_token"]
            )

            verificar_status(response, 200)

            response = enviar_refresh(
                segunda_sesion["refresh_token"]
            )

            verificar_refresh_exitoso(response)

            primera = obtener_sesion(
                sesion_temporal["session_id"]
            )

            segunda = obtener_sesion(
                segunda_sesion["session_id"]
            )

            assert primera["revoked_at"] is not None
            assert segunda["revoked_at"] is None

        finally:

            segundo_client.post("/auth/logout")


# =========================================================
# EXPIRACIÓN
# =========================================================

def test_refresh_rejects_expired_session(
    sesion_temporal,
):

    expirar_sesion_temporal(
        session_id=sesion_temporal["session_id"],
        usuario_id=sesion_temporal["usuario_id"],
    )

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )


def test_access_token_rejects_expired_session(
    sesion_temporal,
):

    response = consultar_usuario(
        sesion_temporal["access_token"]
    )

    verificar_status(response, 200)

    expirar_sesion_temporal(
        session_id=sesion_temporal["session_id"],
        usuario_id=sesion_temporal["usuario_id"],
    )

    response = consultar_usuario(
        sesion_temporal["access_token"]
    )

    verificar_error(
        response,
        401,
        "invalid_session",
    )


def test_expired_session_does_not_consume_refresh(
    sesion_temporal,
):

    refresh_token = (
        sesion_temporal["refresh_token"]
    )

    expirar_sesion_temporal(
        session_id=sesion_temporal["session_id"],
        usuario_id=sesion_temporal["usuario_id"],
    )

    response = enviar_refresh(
        refresh_token
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    token_db = obtener_token_db(
        refresh_token
    )

    assert token_db["used_at"] is None


# =========================================================
# DURACIÓN DE SESIÓN
# =========================================================

def test_refresh_does_not_extend_session_expiration(
    sesion_temporal,
):

    session_id = (
        sesion_temporal["session_id"]
    )

    antes = obtener_sesion(session_id)

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    resultado = verificar_refresh_exitoso(
        response
    )

    despues = obtener_sesion(session_id)

    assert despues["expires_at"] == (
        antes["expires_at"]
    )

    assert despues["created_at"] == (
        antes["created_at"]
    )

    expiracion_respuesta = datetime.fromisoformat(
        resultado["session_expires_at"]
    )

    assert expiracion_respuesta == (
        antes["expires_at"]
    )


def test_refresh_updates_session_timestamp(
    sesion_temporal,
):

    session_id = (
        sesion_temporal["session_id"]
    )

    antes = obtener_sesion(session_id)

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    verificar_refresh_exitoso(response)

    despues = obtener_sesion(session_id)

    assert despues["updated_at"] > (
        antes["updated_at"]
    )


def test_access_token_expiration_respects_session(
    sesion_temporal,
):

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    resultado = verificar_refresh_exitoso(
        response
    )

    payload = decode_access_token(
        resultado["access_token"]
    )

    sesion = obtener_sesion(
        sesion_temporal["session_id"]
    )

    assert payload["exp"] <= int(
        sesion["expires_at"].timestamp()
    )


# =========================================================
# SEGURIDAD DE COOKIE
# =========================================================

def test_refresh_cookie_security_attributes(
    sesion_temporal,
):

    response = enviar_refresh(
        sesion_temporal["refresh_token"]
    )

    verificar_refresh_exitoso(response)

    cookie = obtener_cookie_refresh(
        response
    )

    assert cookie["path"] == "/auth"

    assert bool(cookie["httponly"]) is True

    assert bool(cookie["secure"]) == (
        AUTH_COOKIE_SECURE
    )

    assert cookie["samesite"].lower() == (
        AUTH_COOKIE_SAMESITE.lower()
    )

    assert int(cookie["max-age"]) > 0

    assert cookie["expires"]


# =========================================================
# PROTECCIÓN DE ORIGEN
# =========================================================

def test_refresh_rejects_untrusted_origin(
    sesion_temporal,
):

    refresh_token = (
        sesion_temporal["refresh_token"]
    )

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        response = client.post(
            REFRESH_ENDPOINT,
            headers={
                "Origin": "https://untrusted.invalid",
                "Sec-Fetch-Site": "cross-site",
                "Cookie": (
                    f"{AUTH_COOKIE_NAME}={refresh_token}"
                ),
            },
        )

    verificar_error(
        response,
        403,
        "permission_denied",
    )

    token_db = obtener_token_db(
        refresh_token
    )

    assert token_db["used_at"] is None

    response = enviar_refresh(
        refresh_token
    )

    verificar_refresh_exitoso(response)


# =========================================================
# REFRESH CONCURRENTE
# =========================================================

def test_concurrent_refresh_revokes_reused_session(
    sesion_temporal,
):

    refresh_token = (
        sesion_temporal["refresh_token"]
    )

    session_id = (
        sesion_temporal["session_id"]
    )

    barrier = Barrier(2)

    def ejecutar_refresh():

        barrier.wait(timeout=10)

        return enviar_refresh(
            refresh_token
        )

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:

        future_1 = executor.submit(
            ejecutar_refresh
        )

        future_2 = executor.submit(
            ejecutar_refresh
        )

        responses = [
            future_1.result(timeout=40),
            future_2.result(timeout=40),
        ]

    status_codes = sorted(
        response.status_code
        for response in responses
    )

    assert status_codes == [200, 401]

    exitosa = next(
        response
        for response in responses
        if response.status_code == 200
    )

    rechazada = next(
        response
        for response in responses
        if response.status_code == 401
    )

    resultado = verificar_refresh_exitoso(
        exitosa
    )

    verificar_error(
        rechazada,
        401,
        "invalid_refresh_token",
    )

    sesion = obtener_sesion(
        session_id
    )

    assert sesion["revoked_at"] is not None

    tokens = contar_tokens_sesion(
        session_id
    )

    assert tokens["total"] == 2
    assert tokens["consumidos"] == 1
    assert tokens["disponibles"] == 1

    # El token nuevo existe, pero no puede
    # utilizarse porque su sesión está revocada.

    refresh_nuevo = obtener_refresh_token(
        exitosa
    )

    response = enviar_refresh(
        refresh_nuevo
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )

    response = consultar_usuario(
        resultado["access_token"]
    )

    verificar_error(
        response,
        401,
        "invalid_session",
    )
