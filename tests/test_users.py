import httpx
import pytest


# =========================================================
# CONFIGURACIÓN
# =========================================================

BASE_URL = "http://127.0.0.1:8000"

CAMPOS_USUARIO = (
    "username",
    "nombre",
    "email",
    "rol",
)


# =========================================================
# FIXTURE: USUARIO DE PRUEBA
# =========================================================

@pytest.fixture
def usuario_prueba(admin_client, operator_client):

    response = operator_client.get("/users/me")

    assert response.status_code == 200

    usuario = response.json()

    assert usuario["username"] == "test_auth"
    assert usuario["rol"] == "operador"

    datos_originales = {
        campo: usuario[campo]
        for campo in CAMPOS_USUARIO
    }

    try:
        yield usuario

    finally:

        response = admin_client.put(
            f"/users/{usuario['id']}",
            json=datos_originales,
        )

        assert response.status_code == 200, (
            "No se pudieron restaurar los datos "
            "originales del usuario de prueba"
        )


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def actualizar_usuario(
    admin_client,
    usuario,
    metodo,
    cambios,
):

    if metodo == "PUT":

        payload = {
            campo: usuario[campo]
            for campo in CAMPOS_USUARIO
        }

        payload.update(cambios)

    else:

        payload = cambios

    response = admin_client.request(
        metodo,
        f"/users/{usuario['id']}",
        json=payload,
    )

    assert response.status_code == 200, (
        f"Error en {metodo}: "
        f"HTTP {response.status_code}"
    )

    return response.json()


def verificar_sesion_revocada(operator_client):

    response = operator_client.get("/users/me")

    assert response.status_code == 401

    assert (
        response.json()["error"]["code"]
        == "invalid_session"
    )


# =========================================================
# PRUEBA 1: PUT SIN CAMBIO DE ROL
# =========================================================

def test_put_preserves_session(
    admin_client,
    operator_client,
    usuario_prueba,
):

    usuario = actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PUT",
        {"nombre": "Usuario Test PUT"},
    )

    assert usuario["nombre"] == "Usuario Test PUT"
    assert usuario["rol"] == "operador"

    response = operator_client.get("/users/me")

    assert response.status_code == 200
    assert response.json()["nombre"] == "Usuario Test PUT"


# =========================================================
# PRUEBA 2: PUT CON CAMBIO DE ROL
# =========================================================

def test_put_role_change_revokes_session(
    admin_client,
    operator_client,
    usuario_prueba,
):

    usuario = actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PUT",
        {"rol": "admin"},
    )

    assert usuario["rol"] == "admin"

    verificar_sesion_revocada(operator_client)


# =========================================================
# PRUEBA 3: PATCH SIN CAMBIO DE ROL
# =========================================================

def test_patch_preserves_session(
    admin_client,
    operator_client,
    usuario_prueba,
):

    usuario = actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PATCH",
        {"nombre": "Usuario Test PATCH"},
    )

    assert usuario["nombre"] == "Usuario Test PATCH"
    assert usuario["rol"] == "operador"

    response = operator_client.get("/users/me")

    assert response.status_code == 200
    assert response.json()["nombre"] == "Usuario Test PATCH"


# =========================================================
# PRUEBA 4: PATCH CON CAMBIO DE ROL
# =========================================================

def test_patch_role_change_revokes_session(
    admin_client,
    operator_client,
    usuario_prueba,
):

    usuario = actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PATCH",
        {"rol": "admin"},
    )

    assert usuario["rol"] == "admin"

    verificar_sesion_revocada(operator_client)


# =========================================================
# PRUEBA 5: REVOCACIÓN DE MÚLTIPLES SESIONES
# =========================================================

def test_role_change_revokes_multiple_sessions(
    admin_client,
    operator_client,
    usuario_prueba,
    credentials,
):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=30.0,
    ) as second_client:

        login = second_client.post(
            "/auth/login",
            json=credentials["operator"],
        )

        assert login.status_code == 200

        token = login.json()["access_token"]

        second_client.headers["Authorization"] = (
            f"Bearer {token}"
        )

        try:

            assert (
                operator_client.get("/users/me").status_code
                == 200
            )

            assert (
                second_client.get("/users/me").status_code
                == 200
            )

            actualizar_usuario(
                admin_client,
                usuario_prueba,
                "PATCH",
                {"rol": "admin"},
            )

            verificar_sesion_revocada(operator_client)
            verificar_sesion_revocada(second_client)

        finally:

            second_client.post("/auth/logout")


# =========================================================
# PRUEBA 6: RECHAZAR ACCESS TOKEN ANTERIOR
# =========================================================

def test_old_access_token_after_role_change(
    admin_client,
    operator_client,
    usuario_prueba,
):

    old_authorization = (
        operator_client.headers["Authorization"]
    )

    actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PATCH",
        {"rol": "admin"},
    )

    with httpx.Client(
        base_url=BASE_URL,
        timeout=30.0,
    ) as client:

        response = client.get(
            "/users/me",
            headers={
                "Authorization": old_authorization,
            },
        )

        assert response.status_code == 401

        assert (
            response.json()["error"]["code"]
            == "invalid_session"
        )


# =========================================================
# PRUEBA 7: RECHAZAR REFRESH TOKEN ANTERIOR
# =========================================================

def test_old_refresh_token_after_role_change(
    admin_client,
    operator_client,
    usuario_prueba,
):

    cookies = list(operator_client.cookies.jar)

    assert cookies, "No se recibió cookie de sesión"

    request = operator_client.build_request(
        "POST",
        "/auth/refresh",
    )

    assert request.headers.get("Cookie"), (
        "La cookie no se enviaría al endpoint refresh"
    )

    actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PATCH",
        {"rol": "admin"},
    )

    response = operator_client.post(
        "/auth/refresh"
    )

    assert response.status_code == 401

    assert (
        response.json()["error"]["code"]
        == "invalid_refresh_token"
    )


# =========================================================
# PRUEBA 8: LOGIN CON NUEVO ROL Y PERMISOS
# =========================================================

def test_login_with_new_role(
    admin_client,
    operator_client,
    usuario_prueba,
    credentials,
):

    actualizar_usuario(
        admin_client,
        usuario_prueba,
        "PATCH",
        {"rol": "admin"},
    )

    with httpx.Client(
        base_url=BASE_URL,
        timeout=30.0,
    ) as client:

        response = client.post(
            "/auth/login",
            json=credentials["operator"],
        )

        assert response.status_code == 200

        data = response.json()

        assert data["usuario"]["rol"] == "admin"

        client.headers["Authorization"] = (
            f"Bearer {data['access_token']}"
        )

        try:

            profile = client.get("/users/me")

            assert profile.status_code == 200
            assert profile.json()["rol"] == "admin"

            users = client.get("/users")

            assert users.status_code == 200

        finally:

            client.post("/auth/logout")