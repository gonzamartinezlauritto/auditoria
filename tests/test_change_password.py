
from http.cookies import SimpleCookie
from uuid import uuid4

import httpx
import pytest

from app.config import (
    AUTH_COOKIE_NAME,
    AUTH_COOKIE_SECURE,
    AUTH_COOKIE_SAMESITE,
)

from app.core.transaction import transaction
from app.security.password import verify_password


BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 30.0

ENDPOINT = "/auth/change-password"

CURRENT_PASSWORD = "PytestPassword123!"
NEW_PASSWORD = "PytestNewPassword456!"
WRONG_PASSWORD = "PytestWrongPassword789!"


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


def verificar_sin_credenciales(response):

    for password in (
        CURRENT_PASSWORD,
        NEW_PASSWORD,
        WRONG_PASSWORD,
    ):

        assert password not in response.text


def verificar_error_validacion(response, codigo):

    verificar_status(response, 422)

    errores = response.json()["detail"]

    assert any(
        error["type"] == codigo
        for error in errores
    )

    for error in errores:

        assert "input" not in error
        assert "ctx" not in error

    verificar_sin_credenciales(response)
    verificar_headers_seguridad(response)


def generar_usuario():

    identificador = uuid4().hex[:16]

    return {
        "username": f"pytest_{identificador}",
        "nombre": "Usuario Temporal Password",
        "email": f"pytest_{identificador}@example.com",
        "password": CURRENT_PASSWORD,
        "rol": "operador",
    }


def iniciar_sesion(
    client,
    username,
    password=CURRENT_PASSWORD,
):

    response = client.post(
        "/auth/login",
        json={
            "usuario": username,
            "password": password,
        },
    )

    verificar_status(response, 200)

    resultado = response.json()

    assert resultado.get("access_token")

    client.headers["Authorization"] = (
        f"Bearer {resultado['access_token']}"
    )

    return resultado


def cambiar_password(
    client,
    current_password=CURRENT_PASSWORD,
    new_password=NEW_PASSWORD,
):

    return client.patch(
        ENDPOINT,
        json={
            "current_password": current_password,
            "new_password": new_password,
        },
    )


def verificar_cambio_exitoso(response):

    verificar_status(response, 200)

    assert response.json() == {
        "message": "Contraseña actualizada correctamente.",
        "requires_login": True,
    }

    verificar_headers_seguridad(response)
    verificar_sin_credenciales(response)


def obtener_hash_password(usuario_id):

    sql = """
        SELECT password_hash
        FROM usuarios
        WHERE id = %s
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(sql, (usuario_id,))

            resultado = cur.fetchone()

            assert resultado is not None

            return resultado[0]


def obtener_estado_sesiones(usuario_id):

    sql = """
        SELECT
            COUNT(*),
            COUNT(*) FILTER (
                WHERE revoked_at IS NULL
                  AND expires_at > NOW()
            ),
            COUNT(*) FILTER (
                WHERE revoked_at IS NOT NULL
            )
        FROM sesiones_usuario
        WHERE usuario_id = %s
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(sql, (usuario_id,))

            total, activas, revocadas = cur.fetchone()

    return {
        "total": total,
        "activas": activas,
        "revocadas": revocadas,
    }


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

    usuario = response.json()

    usuario_id = usuario["id"]

    try:

        yield {
            "id": usuario_id,
            "username": datos["username"],
            "datos": datos,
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
# FIXTURE - USUARIO AUTENTICADO
# =========================================================

@pytest.fixture
def usuario_temporal_client(usuario_temporal):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        iniciar_sesion(
            client,
            usuario_temporal["username"],
        )

        try:

            yield client

        finally:

            client.post("/auth/logout")


# =========================================================
# AUTENTICACIÓN
# =========================================================

def test_change_password_requires_token(client):

    response = cambiar_password(client)

    verificar_error(
        response,
        401,
        "authentication_required",
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == "Bearer"

    verificar_headers_seguridad(response)
    verificar_sin_credenciales(response)


def test_change_password_rejects_invalid_token(client):

    response = client.patch(
        ENDPOINT,
        headers={
            "Authorization": "Bearer invalid-token",
        },
        json={
            "current_password": CURRENT_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )

    verificar_error(
        response,
        401,
        "invalid_token",
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == 'Bearer error="invalid_token"'

    verificar_headers_seguridad(response)
    verificar_sin_credenciales(response)


# =========================================================
# CONTRASEÑA ACTUAL INCORRECTA
# =========================================================

def test_change_password_rejects_wrong_password(
    usuario_temporal_client,
):

    response = cambiar_password(
        usuario_temporal_client,
        current_password=WRONG_PASSWORD,
    )

    verificar_error(
        response,
        400,
        "invalid_current_password",
    )

    verificar_headers_seguridad(response)
    verificar_sin_credenciales(response)


def test_wrong_password_preserves_hash(
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    hash_anterior = obtener_hash_password(
        usuario_id
    )

    response = cambiar_password(
        usuario_temporal_client,
        current_password=WRONG_PASSWORD,
    )

    verificar_error(
        response,
        400,
        "invalid_current_password",
    )

    hash_actual = obtener_hash_password(
        usuario_id
    )

    assert hash_actual == hash_anterior


def test_wrong_password_preserves_session(
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    sesiones_antes = obtener_estado_sesiones(
        usuario_id
    )

    assert sesiones_antes["activas"] >= 1

    response = cambiar_password(
        usuario_temporal_client,
        current_password=WRONG_PASSWORD,
    )

    verificar_error(
        response,
        400,
        "invalid_current_password",
    )

    sesiones_despues = obtener_estado_sesiones(
        usuario_id
    )

    assert sesiones_despues == sesiones_antes

    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 200)


# =========================================================
# VALIDACIONES DEL SCHEMA
# =========================================================

def test_change_password_rejects_same_password(
    usuario_temporal_client,
):

    response = cambiar_password(
        usuario_temporal_client,
        new_password=CURRENT_PASSWORD,
    )

    verificar_error_validacion(
        response,
        "passwords_must_be_different",
    )


@pytest.mark.parametrize(
    "campo",
    [
        "current_password",
        "new_password",
    ],
)
@pytest.mark.parametrize(
    "password,codigo",
    [
        ("1234567", "too_short"),
        ("a" * 129, "too_long"),
    ],
)
def test_change_password_rejects_invalid_length(
    usuario_temporal_client,
    campo,
    password,
    codigo,
):

    datos = {
        "current_password": CURRENT_PASSWORD,
        "new_password": NEW_PASSWORD,
    }

    datos[campo] = password

    response = usuario_temporal_client.patch(
        ENDPOINT,
        json=datos,
    )

    verificar_error_validacion(
        response,
        codigo,
    )

    assert password not in response.text


@pytest.mark.parametrize(
    "campo",
    [
        "current_password",
        "new_password",
    ],
)
def test_change_password_requires_fields(
    usuario_temporal_client,
    campo,
):

    datos = {
        "current_password": CURRENT_PASSWORD,
        "new_password": NEW_PASSWORD,
    }

    datos.pop(campo)

    response = usuario_temporal_client.patch(
        ENDPOINT,
        json=datos,
    )

    verificar_error_validacion(
        response,
        "missing",
    )


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("usuario_id", 999999),
        ("rol", "admin"),
        ("activo", False),
    ],
)
def test_change_password_rejects_extra_fields(
    usuario_temporal_client,
    campo,
    valor,
):

    datos = {
        "current_password": CURRENT_PASSWORD,
        "new_password": NEW_PASSWORD,
        campo: valor,
    }

    response = usuario_temporal_client.patch(
        ENDPOINT,
        json=datos,
    )

    verificar_error_validacion(
        response,
        "extra_forbidden",
    )


def test_change_password_rejects_empty_body(
    usuario_temporal_client,
):

    response = usuario_temporal_client.patch(
        ENDPOINT,
        json={},
    )

    verificar_error_validacion(
        response,
        "missing",
    )


def test_change_password_does_not_expose_passwords(
    usuario_temporal_client,
):

    campo_sensible = "PytestSensitiveField123!"

    response = usuario_temporal_client.patch(
        ENDPOINT,
        json={
            "current_password": CURRENT_PASSWORD,
            "new_password": "123",
            campo_sensible: NEW_PASSWORD,
        },
    )

    verificar_error_validacion(
        response,
        "extra_forbidden",
    )

    errores = response.json()["detail"]

    assert len(errores) >= 2

    assert campo_sensible not in response.text
    assert "123" not in [
        error.get("input")
        for error in errores
    ]

    assert any(
        error["loc"] == ["body", "campo"]
        for error in errores
        if error["type"] == "extra_forbidden"
    )


# =========================================================
# CAMBIO DE CONTRASEÑA EXITOSO
# =========================================================

def test_change_password_success(
    usuario_temporal_client,
):

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)


def test_change_password_updates_database_hash(
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    hash_anterior = obtener_hash_password(
        usuario_id
    )

    assert verify_password(
        plain_password=CURRENT_PASSWORD,
        hashed_password=hash_anterior,
    )

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    hash_nuevo = obtener_hash_password(
        usuario_id
    )

    assert hash_nuevo != hash_anterior
    assert hash_nuevo != NEW_PASSWORD

    assert verify_password(
        plain_password=NEW_PASSWORD,
        hashed_password=hash_nuevo,
    )

    assert not verify_password(
        plain_password=CURRENT_PASSWORD,
        hashed_password=hash_nuevo,
    )


# =========================================================
# LOGIN DESPUÉS DEL CAMBIO
# =========================================================

def test_old_password_cannot_login(
    usuario_temporal,
    usuario_temporal_client,
    client,
):

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    response = client.post(
        "/auth/login",
        json={
            "usuario": usuario_temporal["username"],
            "password": CURRENT_PASSWORD,
        },
    )

    verificar_error(
        response,
        401,
        "invalid_credentials",
    )

    assert "access_token" not in response.json()


def test_new_password_can_login(
    usuario_temporal,
    usuario_temporal_client,
    client,
):

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    try:

        resultado = iniciar_sesion(
            client,
            usuario_temporal["username"],
            NEW_PASSWORD,
        )

        assert resultado["usuario"]["id"] == (
            usuario_temporal["id"]
        )

        response = client.get("/users/me")

        verificar_status(response, 200)

    finally:

        client.post("/auth/logout")


# =========================================================
# REVOCACIÓN DEL ACCESS TOKEN
# =========================================================

def test_change_password_revokes_access_token(
    usuario_temporal_client,
):

    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 200)

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_error(
        response,
        401,
        "invalid_session",
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == 'Bearer error="invalid_token"'

    verificar_headers_seguridad(response)


# =========================================================
# REVOCACIÓN DEL REFRESH TOKEN
# =========================================================

def test_change_password_revokes_refresh_token(
    usuario_temporal_client,
):

    old_refresh_request = (
        usuario_temporal_client.build_request(
            "POST",
            "/auth/refresh",
        )
    )

    cookie_header = old_refresh_request.headers.get(
        "cookie",
        "",
    )

    cookies = SimpleCookie()
    cookies.load(cookie_header)

    assert AUTH_COOKIE_NAME in cookies

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    response = usuario_temporal_client.send(
        old_refresh_request
    )

    verificar_error(
        response,
        401,
        "invalid_refresh_token",
    )


# =========================================================
# REVOCACIÓN DE MÚLTIPLES SESIONES
# =========================================================

def test_change_password_revokes_multiple_sessions(
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as segundo_client:

        iniciar_sesion(
            segundo_client,
            usuario_temporal["username"],
        )

        try:

            clients = [
                usuario_temporal_client,
                segundo_client,
            ]

            old_refresh_requests = []

            for client in clients:

                response = client.get("/users/me")

                verificar_status(response, 200)

                request = client.build_request(
                    "POST",
                    "/auth/refresh",
                )

                cookies = SimpleCookie()

                cookies.load(
                    request.headers.get("cookie", "")
                )

                assert AUTH_COOKIE_NAME in cookies

                old_refresh_requests.append(
                    request
                )

            sesiones_antes = obtener_estado_sesiones(
                usuario_id
            )

            assert sesiones_antes["activas"] == 2

            response = cambiar_password(
                usuario_temporal_client
            )

            verificar_cambio_exitoso(response)

            for client, request in zip(
                clients,
                old_refresh_requests,
                strict=True,
            ):

                response = client.get(
                    "/users/me"
                )

                verificar_error(
                    response,
                    401,
                    "invalid_session",
                )

                response = client.send(request)

                verificar_error(
                    response,
                    401,
                    "invalid_refresh_token",
                )

            sesiones_despues = obtener_estado_sesiones(
                usuario_id
            )

            assert sesiones_despues["activas"] == 0

            assert sesiones_despues["total"] == (
                sesiones_antes["total"]
            )

            assert sesiones_despues["revocadas"] == (
                sesiones_despues["total"]
            )

        finally:

            segundo_client.post("/auth/logout")


# =========================================================
# VERIFICACIÓN DE SESIONES EN POSTGRESQL
# =========================================================

def test_change_password_revokes_database_sessions(
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    sesiones_antes = obtener_estado_sesiones(
        usuario_id
    )

    assert sesiones_antes["activas"] >= 1

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    sesiones_despues = obtener_estado_sesiones(
        usuario_id
    )

    assert sesiones_despues["total"] == (
        sesiones_antes["total"]
    )

    assert sesiones_despues["activas"] == 0

    assert sesiones_despues["revocadas"] == (
        sesiones_despues["total"]
    )


# =========================================================
# ELIMINACIÓN DE COOKIE
# =========================================================

def test_change_password_deletes_refresh_cookie(
    usuario_temporal_client,
):

    request = usuario_temporal_client.build_request(
        "POST",
        "/auth/refresh",
    )

    cookies_antes = SimpleCookie()

    cookies_antes.load(
        request.headers.get("cookie", "")
    )

    assert AUTH_COOKIE_NAME in cookies_antes

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    cookies = SimpleCookie()

    for header in response.headers.get_list(
        "set-cookie"
    ):

        cookies.load(header)

    assert AUTH_COOKIE_NAME in cookies

    cookie = cookies[AUTH_COOKIE_NAME]

    assert cookie.value == ""
    assert cookie["max-age"] == "0"
    assert cookie["path"] == "/auth"
    assert bool(cookie["httponly"]) is True

    assert bool(cookie["secure"]) == (
        AUTH_COOKIE_SECURE
    )

    assert cookie["samesite"].lower() == (
        AUTH_COOKIE_SAMESITE.lower()
    )

    request = usuario_temporal_client.build_request(
        "POST",
        "/auth/refresh",
    )

    cookies_despues = SimpleCookie()

    cookies_despues.load(
        request.headers.get("cookie", "")
    )

    assert AUTH_COOKIE_NAME not in cookies_despues


# =========================================================
# AISLAMIENTO ENTRE USUARIOS
# =========================================================

def test_change_password_preserves_admin_session(
    admin_client,
    usuario_temporal_client,
):

    response = admin_client.get("/users/me")

    verificar_status(response, 200)

    admin_id = response.json()["id"]

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_cambio_exitoso(response)

    response = admin_client.get("/users/me")

    verificar_status(response, 200)

    assert response.json()["id"] == admin_id
    assert response.json()["rol"] == "admin"


# =========================================================
# SESIÓN REVOCADA
# =========================================================

def test_revoked_session_cannot_change_password(
    usuario_temporal_client,
):

    response = usuario_temporal_client.post(
        "/auth/logout"
    )

    verificar_status(response, 200)

    response = cambiar_password(
        usuario_temporal_client
    )

    verificar_error(
        response,
        401,
        "invalid_session",
    )


# =========================================================
# PROTECCIÓN DE ORIGEN
# =========================================================

def test_change_password_rejects_untrusted_origin(
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    hash_anterior = obtener_hash_password(
        usuario_id
    )

    response = usuario_temporal_client.patch(
        ENDPOINT,
        headers={
            "Origin": "https://untrusted.invalid",
            "Sec-Fetch-Site": "cross-site",
        },
        json={
            "current_password": CURRENT_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )

    verificar_error(
        response,
        403,
        "permission_denied",
    )

    assert obtener_hash_password(
        usuario_id
    ) == hash_anterior

    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 200)
