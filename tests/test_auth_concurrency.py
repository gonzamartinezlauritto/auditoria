
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest

from app.core.transaction import transaction

from app.exceptions.security_exceptions import (
    RefreshTokenInvalidoError,
    SesionInvalidaError,
    TokenInvalidoError,
)

from app.exceptions.user_exceptions import (
    CredencialesInvalidasError,
    UsuarioInactivoError,
)

from app.repositories import (
    session_repository,
    user_repository,
)

from app.security.jwt import decode_access_token

from app.security.password import verify_password

from app.services import (
    auth_service,
    user_service,
)


# ==========================================
# CONSTANTES
# ==========================================

PASSWORD = "PytestConcurrency123!"

NEW_PASSWORD = "PytestConcurrency456!"

OTHER_PASSWORD = "PytestConcurrency789!"

BARRIER_TIMEOUT = 15

RESULT_TIMEOUT = 60


# ==========================================
# HELPERS
# ==========================================

def obtener_session_id(tokens):

    payload = decode_access_token(
        tokens["access_token"]
    )

    return UUID(payload["sid"])


def ejecutar_operaciones_simultaneas(
    *operaciones,
):

    barrera = Barrier(
        len(operaciones),
        timeout=BARRIER_TIMEOUT,
    )

    def ejecutar(operacion):

        barrera.wait()

        try:

            resultado = operacion()

            return {
                "ok": True,
                "resultado": resultado,
                "error": None,
            }

        except (
            RefreshTokenInvalidoError,
            SesionInvalidaError,
            TokenInvalidoError,
            CredencialesInvalidasError,
            UsuarioInactivoError,
        ) as error:

            return {
                "ok": False,
                "resultado": None,
                "error": error,
            }

    with ThreadPoolExecutor(
        max_workers=len(operaciones)
    ) as executor:

        futures = [
            executor.submit(
                ejecutar,
                operacion,
            )
            for operacion in operaciones
        ]

        return [
            future.result(
                timeout=RESULT_TIMEOUT
            )
            for future in futures
        ]


def obtener_usuario(usuario_id):

    with transaction() as conn:

        return user_repository.find_by_id(
            conn=conn,
            usuario_id=usuario_id,
        )


def obtener_hash_password(usuario_id):

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT password_hash
                FROM public.usuarios
                WHERE id = %s
                """,
                (usuario_id,),
            )

            resultado = cur.fetchone()

    assert resultado is not None

    return resultado[0]


def obtener_sesiones(usuario_id):

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT
                    id,
                    usuario_id,
                    revoked_at,
                    expires_at
                FROM public.sesiones_usuario
                WHERE usuario_id = %s
                ORDER BY id
                """,
                (usuario_id,),
            )

            return cur.fetchall()


def contar_sesiones_activas(usuario_id):

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.sesiones_usuario
                WHERE usuario_id = %s
                  AND revoked_at IS NULL
                  AND expires_at > clock_timestamp()
                """,
                (usuario_id,),
            )

            return cur.fetchone()[0]


def contar_refresh_tokens(session_id):

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.refresh_tokens
                WHERE sesion_id = %s
                """,
                (str(session_id),),
            )

            return cur.fetchone()[0]


def contar_refresh_tokens_no_consumidos(
    session_id,
):

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.refresh_tokens
                WHERE sesion_id = %s
                  AND used_at IS NULL
                """,
                (str(session_id),),
            )

            return cur.fetchone()[0]


def verificar_sesion_activa(
    usuario_id,
    session_id,
):

    with transaction() as conn:

        sesion = (
            session_repository.find_active_session(
                conn=conn,
                session_id=session_id,
                usuario_id=usuario_id,
            )
        )

    assert sesion is not None


def verificar_sesion_revocada(
    session_id,
):

    with transaction() as conn:

        sesion = (
            session_repository.find_session_by_id(
                conn=conn,
                session_id=session_id,
            )
        )

    assert sesion is not None

    assert sesion["revoked_at"] is not None


def verificar_access_token_invalido(tokens):

    payload = decode_access_token(
        tokens["access_token"]
    )

    with pytest.raises(
        (
            SesionInvalidaError,
            TokenInvalidoError,
            UsuarioInactivoError,
        )
    ):

        auth_service.obtener_usuario_autenticado(
            usuario_id=payload["user_id"],
            session_id=UUID(payload["sid"]),
        )


def verificar_refresh_token_invalido(tokens):

    with pytest.raises(
        RefreshTokenInvalidoError
    ):

        auth_service.refresh(
            tokens["refresh_token"]
        )


def verificar_tokens_invalidos(tokens):

    verificar_access_token_invalido(
        tokens
    )

    verificar_refresh_token_invalido(
        tokens
    )


def verificar_error(resultado, tipo_error):

    assert resultado["ok"] is False

    assert isinstance(
        resultado["error"],
        tipo_error,
    )


def login_usuario(usuario):

    return auth_service.login(
        usuario=usuario["username"],
        password=PASSWORD,
    )


def cambiar_password(
    usuario,
    tokens,
    nueva_password=NEW_PASSWORD,
):

    return auth_service.change_password(
        usuario_id=usuario["id"],
        session_id=obtener_session_id(tokens),
        current_password=PASSWORD,
        new_password=nueva_password,
    )


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def usuario_temporal():

    username = (
        f"pytest_conc_{uuid4().hex}"
    )

    usuario = user_service.crear_usuario(
        username=username,
        nombre="Usuario temporal concurrencia",
        email=f"{username}@example.com",
        password=PASSWORD,
        rol="operador",
    )

    try:

        yield usuario

    finally:

        with transaction() as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """
                    DELETE FROM public.usuarios
                    WHERE id = %s
                      AND username = %s
                    """,
                    (
                        usuario["id"],
                        username,
                    ),
                )


@pytest.fixture
def sesion_temporal(usuario_temporal):

    tokens = login_usuario(
        usuario_temporal
    )

    return {
        "usuario": usuario_temporal,
        "tokens": tokens,
        "session_id": obtener_session_id(
            tokens
        ),
    }


# ==========================================
# 1. LOGINS SIMULTÁNEOS
# ==========================================

@pytest.mark.parametrize(
    "cantidad",
    [2, 3, 5],
)
def test_concurrent_logins_create_independent_sessions(
    usuario_temporal,
    cantidad,
):

    usuario = usuario_temporal

    resultados = (
        ejecutar_operaciones_simultaneas(
            *[
                lambda: login_usuario(usuario)
                for _ in range(cantidad)
            ]
        )
    )

    assert all(
        resultado["ok"]
        for resultado in resultados
    )

    tokens = [
        resultado["resultado"]
        for resultado in resultados
    ]

    session_ids = {
        obtener_session_id(token)
        for token in tokens
    }

    refresh_tokens = {
        token["refresh_token"]
        for token in tokens
    }

    access_tokens = {
        token["access_token"]
        for token in tokens
    }

    assert len(session_ids) == cantidad

    assert len(refresh_tokens) == cantidad

    assert len(access_tokens) == cantidad

    assert contar_sesiones_activas(
        usuario["id"]
    ) == cantidad

    for session_id in session_ids:

        verificar_sesion_activa(
            usuario["id"],
            session_id,
        )

        assert contar_refresh_tokens(
            session_id
        ) == 1


# ==========================================
# 2. REFRESH SIMULTÁNEO DE LA MISMA SESIÓN
# ==========================================

@pytest.mark.parametrize(
    "cantidad",
    [2, 3, 5],
)
def test_concurrent_refresh_detects_token_reuse(
    sesion_temporal,
    cantidad,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    session_id = sesion_temporal["session_id"]

    refresh_token = tokens["refresh_token"]

    resultados = (
        ejecutar_operaciones_simultaneas(
            *[
                lambda: auth_service.refresh(
                    refresh_token
                )
                for _ in range(cantidad)
            ]
        )
    )

    exitosos = [
        resultado
        for resultado in resultados
        if resultado["ok"]
    ]

    fallidos = [
        resultado
        for resultado in resultados
        if not resultado["ok"]
    ]

    assert len(exitosos) == 1

    assert len(fallidos) == cantidad - 1

    for resultado in fallidos:

        verificar_error(
            resultado,
            RefreshTokenInvalidoError,
        )

    verificar_sesion_revocada(
        session_id
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0

    assert contar_refresh_tokens(
        session_id
    ) == 2

    verificar_tokens_invalidos(
        tokens
    )

    verificar_tokens_invalidos(
        exitosos[0]["resultado"]
    )


# ==========================================
# 3. REFRESH DE SESIONES INDEPENDIENTES
# ==========================================

@pytest.mark.parametrize(
    "cantidad",
    [2, 3, 5],
)
def test_concurrent_refresh_independent_sessions(
    usuario_temporal,
    cantidad,
):

    usuario = usuario_temporal

    sesiones = [
        login_usuario(usuario)
        for _ in range(cantidad)
    ]

    resultados = (
        ejecutar_operaciones_simultaneas(
            *[
                lambda token=token: (
                    auth_service.refresh(
                        token["refresh_token"]
                    )
                )
                for token in sesiones
            ]
        )
    )

    assert all(
        resultado["ok"]
        for resultado in resultados
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == cantidad

    for anterior, resultado in zip(
        sesiones,
        resultados,
    ):

        nuevo = resultado["resultado"]

        session_id = obtener_session_id(
            anterior
        )

        assert obtener_session_id(
            nuevo
        ) == session_id

        assert nuevo["refresh_token"] != (
            anterior["refresh_token"]
        )

        verificar_sesion_activa(
            usuario["id"],
            session_id,
        )

        assert contar_refresh_tokens(
            session_id
        ) == 2

        assert contar_refresh_tokens_no_consumidos(
            session_id
        ) == 1


# ==========================================
# 4. CAMBIOS DE PASSWORD SIMULTÁNEOS
# ==========================================

@pytest.mark.parametrize(
    "misma_sesion",
    [True, False],
)
def test_concurrent_password_changes_only_one_succeeds(
    sesion_temporal,
    misma_sesion,
):

    usuario = sesion_temporal["usuario"]

    primeros_tokens = (
        sesion_temporal["tokens"]
    )

    segundos_tokens = (
        primeros_tokens
        if misma_sesion
        else login_usuario(usuario)
    )

    resultados = (
        ejecutar_operaciones_simultaneas(
            lambda: cambiar_password(
                usuario,
                primeros_tokens,
                NEW_PASSWORD,
            ),
            lambda: cambiar_password(
                usuario,
                segundos_tokens,
                OTHER_PASSWORD,
            ),
        )
    )

    assert sum(
        resultado["ok"]
        for resultado in resultados
    ) == 1

    for resultado in resultados:

        if resultado["ok"]:

            assert resultado["resultado"][
                "requires_login"
            ] is True

        else:

            verificar_error(
                resultado,
                SesionInvalidaError,
            )

    password_ganadora = (
        NEW_PASSWORD
        if resultados[0]["ok"]
        else OTHER_PASSWORD
    )

    password_perdedora = (
        OTHER_PASSWORD
        if resultados[0]["ok"]
        else NEW_PASSWORD
    )

    password_hash = obtener_hash_password(
        usuario["id"]
    )

    assert verify_password(
        plain_password=password_ganadora,
        hashed_password=password_hash,
    )

    assert not verify_password(
        plain_password=password_perdedora,
        hashed_password=password_hash,
    )

    assert not verify_password(
        plain_password=PASSWORD,
        hashed_password=password_hash,
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0

    verificar_tokens_invalidos(
        primeros_tokens
    )

    verificar_tokens_invalidos(
        segundos_tokens
    )


# ==========================================
# 5. LOGIN + CAMBIO DE PASSWORD
# ==========================================

def test_concurrent_login_and_password_change(
    sesion_temporal,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    resultado_login, resultado_password = (
        ejecutar_operaciones_simultaneas(
            lambda: login_usuario(usuario),
            lambda: cambiar_password(
                usuario,
                tokens,
            ),
        )
    )

    assert resultado_password["ok"]

    if resultado_login["ok"]:

        verificar_tokens_invalidos(
            resultado_login["resultado"]
        )

    else:

        verificar_error(
            resultado_login,
            CredencialesInvalidasError,
        )

    verificar_tokens_invalidos(
        tokens
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0

    with pytest.raises(
        CredencialesInvalidasError
    ):

        login_usuario(usuario)

    nuevos_tokens = auth_service.login(
        usuario=usuario["username"],
        password=NEW_PASSWORD,
    )

    verificar_sesion_activa(
        usuario["id"],
        obtener_session_id(nuevos_tokens),
    )


# ==========================================
# 6. REFRESH + CAMBIO DE PASSWORD
# ==========================================

@pytest.mark.parametrize(
    "misma_sesion",
    [True, False],
)
def test_concurrent_refresh_and_password_change(
    sesion_temporal,
    misma_sesion,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    tokens_refresh = (
        tokens
        if misma_sesion
        else login_usuario(usuario)
    )

    resultado_refresh, resultado_password = (
        ejecutar_operaciones_simultaneas(
            lambda: auth_service.refresh(
                tokens_refresh["refresh_token"]
            ),
            lambda: cambiar_password(
                usuario,
                tokens,
            ),
        )
    )

    assert resultado_password["ok"]

    if resultado_refresh["ok"]:

        verificar_tokens_invalidos(
            resultado_refresh["resultado"]
        )

    else:

        verificar_error(
            resultado_refresh,
            RefreshTokenInvalidoError,
        )

    verificar_tokens_invalidos(
        tokens
    )

    verificar_tokens_invalidos(
        tokens_refresh
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0


# ==========================================
# 7. REFRESH + LOGOUT
# ==========================================

def test_concurrent_refresh_and_logout(
    sesion_temporal,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    refresh_token = tokens["refresh_token"]

    resultado_refresh, resultado_logout = (
        ejecutar_operaciones_simultaneas(
            lambda: auth_service.refresh(
                refresh_token
            ),
            lambda: auth_service.logout(
                refresh_token
            ),
        )
    )

    assert resultado_logout["ok"]

    if resultado_refresh["ok"]:

        verificar_tokens_invalidos(
            resultado_refresh["resultado"]
        )

    else:

        verificar_error(
            resultado_refresh,
            RefreshTokenInvalidoError,
        )

    verificar_sesion_revocada(
        sesion_temporal["session_id"]
    )

    verificar_tokens_invalidos(
        tokens
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0


# ==========================================
# 8. LOGIN + DESACTIVACIÓN
# ==========================================

def test_concurrent_login_and_deactivation(
    usuario_temporal,
):

    usuario = usuario_temporal

    resultado_login, resultado_estado = (
        ejecutar_operaciones_simultaneas(
            lambda: login_usuario(usuario),
            lambda: user_service.cambiar_estado_usuario(
                usuario_id=usuario["id"],
                activo=False,
            ),
        )
    )

    assert resultado_estado["ok"]

    assert obtener_usuario(
        usuario["id"]
    )["activo"] is False

    if resultado_login["ok"]:

        verificar_tokens_invalidos(
            resultado_login["resultado"]
        )

    else:

        verificar_error(
            resultado_login,
            UsuarioInactivoError,
        )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0


# ==========================================
# 9. REFRESH + DESACTIVACIÓN
# ==========================================

def test_concurrent_refresh_and_deactivation(
    sesion_temporal,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    resultado_refresh, resultado_estado = (
        ejecutar_operaciones_simultaneas(
            lambda: auth_service.refresh(
                tokens["refresh_token"]
            ),
            lambda: user_service.cambiar_estado_usuario(
                usuario_id=usuario["id"],
                activo=False,
            ),
        )
    )

    assert resultado_estado["ok"]

    if resultado_refresh["ok"]:

        verificar_tokens_invalidos(
            resultado_refresh["resultado"]
        )

    else:

        verificar_error(
            resultado_refresh,
            RefreshTokenInvalidoError,
        )

    verificar_tokens_invalidos(
        tokens
    )

    assert obtener_usuario(
        usuario["id"]
    )["activo"] is False

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0


# ==========================================
# 10. REFRESH + CAMBIO DE ROL
# ==========================================

@pytest.mark.parametrize(
    "operacion",
    ["put", "patch"],
)
def test_concurrent_refresh_and_role_change(
    sesion_temporal,
    operacion,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    def modificar_rol():

        if operacion == "put":

            return user_service.actualizar_usuario(
                usuario_id=usuario["id"],
                username=usuario["username"],
                nombre=usuario["nombre"],
                email=usuario["email"],
                rol="consulta",
            )

        return user_service.editar_usuario_parcial(
            usuario_id=usuario["id"],
            rol="consulta",
        )

    resultado_refresh, resultado_rol = (
        ejecutar_operaciones_simultaneas(
            lambda: auth_service.refresh(
                tokens["refresh_token"]
            ),
            modificar_rol,
        )
    )

    assert resultado_rol["ok"]

    if resultado_refresh["ok"]:

        verificar_tokens_invalidos(
            resultado_refresh["resultado"]
        )

    else:

        verificar_error(
            resultado_refresh,
            RefreshTokenInvalidoError,
        )

    verificar_tokens_invalidos(
        tokens
    )

    assert obtener_usuario(
        usuario["id"]
    )["rol"] == "consulta"

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0

    nuevos_tokens = login_usuario(
        usuario
    )

    payload = decode_access_token(
        nuevos_tokens["access_token"]
    )

    assert payload["rol"] == "consulta"


# ==========================================
# 11. REFRESH + ELIMINACIÓN
# ==========================================

def test_concurrent_refresh_and_user_deletion(
    sesion_temporal,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    session_id = sesion_temporal["session_id"]

    resultado_refresh, resultado_delete = (
        ejecutar_operaciones_simultaneas(
            lambda: auth_service.refresh(
                tokens["refresh_token"]
            ),
            lambda: user_service.eliminar_usuario(
                usuario_id=usuario["id"]
            ),
        )
    )

    assert resultado_delete["ok"]

    if resultado_refresh["ok"]:

        verificar_tokens_invalidos(
            resultado_refresh["resultado"]
        )

    else:

        verificar_error(
            resultado_refresh,
            RefreshTokenInvalidoError,
        )

    assert obtener_usuario(
        usuario["id"]
    ) is None

    assert obtener_sesiones(
        usuario["id"]
    ) == []

    assert contar_refresh_tokens(
        session_id
    ) == 0

    verificar_tokens_invalidos(
        tokens
    )


# ==========================================
# 12. LOGOUT SIMULTÁNEO
# ==========================================

@pytest.mark.parametrize(
    "cantidad",
    [2, 3, 5],
)
def test_concurrent_logout_is_idempotent(
    sesion_temporal,
    cantidad,
):

    usuario = sesion_temporal["usuario"]

    tokens = sesion_temporal["tokens"]

    refresh_token = tokens["refresh_token"]

    resultados = (
        ejecutar_operaciones_simultaneas(
            *[
                lambda: auth_service.logout(
                    refresh_token
                )
                for _ in range(cantidad)
            ]
        )
    )

    assert all(
        resultado["ok"]
        for resultado in resultados
    )

    verificar_sesion_revocada(
        sesion_temporal["session_id"]
    )

    verificar_tokens_invalidos(
        tokens
    )

    assert contar_sesiones_activas(
        usuario["id"]
    ) == 0


# ==========================================
# 13. LOGIN + ELIMINACIÓN
# ==========================================

def test_concurrent_login_and_user_deletion(
    usuario_temporal,
):

    usuario = usuario_temporal

    resultado_login, resultado_delete = (
        ejecutar_operaciones_simultaneas(
            lambda: login_usuario(usuario),
            lambda: user_service.eliminar_usuario(
                usuario_id=usuario["id"]
            ),
        )
    )

    assert resultado_delete["ok"]

    if resultado_login["ok"]:

        tokens = resultado_login["resultado"]

        verificar_tokens_invalidos(
            tokens
        )

        assert contar_refresh_tokens(
            obtener_session_id(tokens)
        ) == 0

    else:

        verificar_error(
            resultado_login,
            CredencialesInvalidasError,
        )

    assert obtener_usuario(
        usuario["id"]
    ) is None

    assert obtener_sesiones(
        usuario["id"]
    ) == []
