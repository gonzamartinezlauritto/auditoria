from uuid import uuid4

import httpx
import pytest

from app.core.transaction import transaction


BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 30.0


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def verificar_status(response, status_esperado):

    assert response.status_code == status_esperado, (
        f"HTTP esperado: {status_esperado}. "
        f"HTTP recibido: {response.status_code}."
    )


def generar_usuario():

    identificador = uuid4().hex[:16]

    return {
        "username": f"pytest_{identificador}",
        "nombre": "Usuario Temporal Pytest",
        "email": f"pytest_{identificador}@example.com",
        "password": "PytestPassword123!",
        "rol": "operador",
    }


def iniciar_sesion(client, datos):

    response = client.post(
        "/auth/login",
        json={
            "usuario": datos["username"],
            "password": datos["password"],
        },
    )

    verificar_status(response, 200)

    resultado = response.json()

    assert resultado.get("access_token")

    client.headers["Authorization"] = (
        f"Bearer {resultado['access_token']}"
    )

    return resultado


def verificar_usuario_publico(usuario):

    campos_prohibidos = {
        "password",
        "password_hash",
        "refresh_token",
        "nueva_password",
    }

    assert not (
        campos_prohibidos & usuario.keys()
    )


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

        verificar_usuario_publico(usuario)

        yield {
            "id": usuario_id,
            "datos": datos,
            "usuario": usuario,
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
# FIXTURE - SESIÓN DE USUARIO TEMPORAL
# =========================================================

@pytest.fixture
def usuario_temporal_client(usuario_temporal):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        iniciar_sesion(
            client,
            usuario_temporal["datos"],
        )

        try:

            yield client

        finally:

            client.post("/auth/logout")


# =========================================================
# CREACIÓN DE USUARIO
# =========================================================

def test_create_user(usuario_temporal):

    usuario = usuario_temporal["usuario"]
    datos = usuario_temporal["datos"]

    assert usuario["id"] > 0
    assert usuario["username"] == datos["username"]
    assert usuario["nombre"] == datos["nombre"]
    assert usuario["email"] == datos["email"]
    assert usuario["rol"] == "operador"
    assert usuario["activo"] is True

    verificar_usuario_publico(usuario)


# =========================================================
# CONSULTA DE USUARIOS
# =========================================================

def test_get_user(admin_client, usuario_temporal):

    usuario_id = usuario_temporal["id"]

    response = admin_client.get(
        f"/users/{usuario_id}"
    )

    verificar_status(response, 200)

    usuario = response.json()

    assert usuario["id"] == usuario_id

    verificar_usuario_publico(usuario)


def test_list_users(admin_client, usuario_temporal):

    response = admin_client.get("/users")

    verificar_status(response, 200)

    usuarios = response.json()

    assert isinstance(usuarios, list)

    assert any(
        usuario["id"] == usuario_temporal["id"]
        for usuario in usuarios
    )

    for usuario in usuarios:

        verificar_usuario_publico(usuario)


def test_user_can_login(
    usuario_temporal,
    usuario_temporal_client,
):

    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 200)

    usuario = response.json()

    assert usuario["id"] == usuario_temporal["id"]
    assert usuario["rol"] == "operador"

    verificar_usuario_publico(usuario)


# =========================================================
# USUARIOS DUPLICADOS
# =========================================================

def test_duplicate_username(
    admin_client,
    usuario_temporal,
):

    datos = generar_usuario()

    datos["username"] = (
        usuario_temporal["datos"]["username"]
    )

    response = admin_client.post(
        "/users",
        json=datos,
    )

    verificar_status(response, 409)


def test_duplicate_email(
    admin_client,
    usuario_temporal,
):

    datos = generar_usuario()

    datos["email"] = (
        usuario_temporal["datos"]["email"]
    )

    response = admin_client.post(
        "/users",
        json=datos,
    )

    verificar_status(response, 409)


# =========================================================
# ACTUALIZACIÓN COMPLETA
# =========================================================

def test_put_user(admin_client, usuario_temporal):

    usuario_id = usuario_temporal["id"]

    datos = usuario_temporal["datos"].copy()

    datos.pop("password")

    datos["nombre"] = "Nombre Actualizado PUT"

    response = admin_client.put(
        f"/users/{usuario_id}",
        json=datos,
    )

    verificar_status(response, 200)

    usuario = response.json()

    assert usuario["nombre"] == (
        "Nombre Actualizado PUT"
    )

    assert usuario["username"] == datos["username"]
    assert usuario["email"] == datos["email"]
    assert usuario["rol"] == datos["rol"]

    verificar_usuario_publico(usuario)


# =========================================================
# ACTUALIZACIÓN PARCIAL
# =========================================================

def test_patch_user(admin_client, usuario_temporal):

    usuario_id = usuario_temporal["id"]

    response = admin_client.patch(
        f"/users/{usuario_id}",
        json={
            "nombre": "Nombre Actualizado PATCH",
        },
    )

    verificar_status(response, 200)

    usuario = response.json()

    assert usuario["nombre"] == (
        "Nombre Actualizado PATCH"
    )

    assert usuario["username"] == (
        usuario_temporal["datos"]["username"]
    )

    assert usuario["email"] == (
        usuario_temporal["datos"]["email"]
    )

    assert usuario["rol"] == "operador"

    verificar_usuario_publico(usuario)


# =========================================================
# DESACTIVACIÓN DE USUARIO
# =========================================================

def test_deactivate_user(
    admin_client,
    usuario_temporal,
):

    usuario_id = usuario_temporal["id"]

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    assert response.json()["activo"] is False

    response = admin_client.get(
        f"/users/{usuario_id}"
    )

    verificar_status(response, 200)

    assert response.json()["activo"] is False


def test_deactivation_revokes_access_token(
    admin_client,
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    # Confirmar que la sesión funciona antes
    # de desactivar al usuario.
    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 200)

    # Desactivar al usuario.
    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    assert response.json()["activo"] is False

    # Intentar utilizar el Access Token anterior.
    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 401)

    assert response.json()["ok"] is False

    assert response.json()["error"]["code"] == (
        "invalid_session"
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == 'Bearer error="invalid_token"'

    assert response.headers.get(
        "Cache-Control"
    ) == "no-store"

def test_deactivation_revokes_refresh_token(
    admin_client,
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    request = usuario_temporal_client.build_request(
        "POST",
        "/auth/refresh",
    )

    assert request.headers.get("cookie"), (
        "No se encontró la cookie de refresh."
    )

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    response = usuario_temporal_client.send(
        request
    )

    verificar_status(response, 401)

    assert response.json()["error"]["code"] == (
        "invalid_refresh_token"
    )


def test_inactive_user_cannot_login(
    admin_client,
    usuario_temporal,
    client,
):

    usuario_id = usuario_temporal["id"]
    datos = usuario_temporal["datos"]

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    response = client.post(
        "/auth/login",
        json={
            "usuario": datos["username"],
            "password": datos["password"],
        },
    )

    assert response.status_code in (401, 403)

    assert "access_token" not in response.json()


# =========================================================
# REACTIVACIÓN DE USUARIO
# =========================================================

def test_reactivate_user(
    admin_client,
    usuario_temporal,
    client,
):

    usuario_id = usuario_temporal["id"]

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": True},
    )

    verificar_status(response, 200)

    assert response.json()["activo"] is True

    try:

        resultado = iniciar_sesion(
            client,
            usuario_temporal["datos"],
        )

        assert resultado["usuario"]["id"] == usuario_id

    finally:

        client.post("/auth/logout")


def test_reactivation_does_not_restore_old_session(
    admin_client,
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    old_refresh_request = (
        usuario_temporal_client.build_request(
            "POST",
            "/auth/refresh",
        )
    )

    assert old_refresh_request.headers.get("cookie")

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": True},
    )

    verificar_status(response, 200)

    response = usuario_temporal_client.get(
        "/users/me"
    )

    verificar_status(response, 401)

    response = usuario_temporal_client.send(
        old_refresh_request
    )

    verificar_status(response, 401)

    assert response.json()["error"]["code"] == (
        "invalid_refresh_token"
    )


# =========================================================
# REVOCACIÓN DE SESIONES EN POSTGRESQL
# =========================================================

def test_deactivation_revokes_database_sessions(
    admin_client,
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    sql = """
        SELECT
            COUNT(*),
            COUNT(*) FILTER (
                WHERE revoked_at IS NULL
                  AND expires_at > NOW()
            )
        FROM sesiones_usuario
        WHERE usuario_id = %s
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(sql, (usuario_id,))

            total, activas = cur.fetchone()

            assert total >= 1
            assert activas >= 1

    response = admin_client.patch(
        f"/users/{usuario_id}/estado",
        json={"activo": False},
    )

    verificar_status(response, 200)

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(sql, (usuario_id,))

            total, activas = cur.fetchone()

            assert total >= 1
            assert activas == 0

            cur.execute(
                """
                SELECT COUNT(*)
                FROM sesiones_usuario
                WHERE usuario_id = %s
                  AND revoked_at IS NULL
                """,
                (usuario_id,),
            )

            assert cur.fetchone()[0] == 0


# =========================================================
# ELIMINACIÓN DE USUARIO
# =========================================================

def test_delete_user(
    admin_client,
    usuario_temporal,
):

    usuario_id = usuario_temporal["id"]

    response = admin_client.delete(
        f"/users/{usuario_id}"
    )

    verificar_status(response, 200)

    response = admin_client.get(
        f"/users/{usuario_id}"
    )

    verificar_status(response, 404)


def test_delete_user_cascades_sessions(
    admin_client,
    usuario_temporal,
    usuario_temporal_client,
):

    usuario_id = usuario_temporal["id"]

    sql = """
        SELECT COUNT(*)
        FROM sesiones_usuario
        WHERE usuario_id = %s
    """

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(sql, (usuario_id,))

            assert cur.fetchone()[0] >= 1

    response = admin_client.delete(
        f"/users/{usuario_id}"
    )

    verificar_status(response, 200)

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(sql, (usuario_id,))

            assert cur.fetchone()[0] == 0

            cur.execute(
                """
                SELECT COUNT(*)
                FROM usuarios
                WHERE id = %s
                """,
                (usuario_id,),
            )

            assert cur.fetchone()[0] == 0


# =========================================================
# CONTROL DE PERMISOS
# =========================================================

@pytest.mark.parametrize(
    "metodo,ruta",
    [
        ("POST", "/users"),
        ("GET", "/users"),
        ("GET", "/users/{id}"),
        ("PUT", "/users/{id}"),
        ("PATCH", "/users/{id}"),
        ("PATCH", "/users/{id}/estado"),
        ("DELETE", "/users/{id}"),
    ],
)
def test_operator_cannot_manage_users(
    operator_client,
    usuario_temporal,
    metodo,
    ruta,
):

    usuario_id = usuario_temporal["id"]

    ruta = ruta.replace(
        "{id}",
        str(usuario_id),
    )

    kwargs = {}

    if metodo == "POST":

        kwargs["json"] = generar_usuario()

    elif metodo == "PUT":

        datos = usuario_temporal["datos"].copy()

        datos.pop("password")

        datos["rol"] = "admin"

        kwargs["json"] = datos

    elif metodo == "PATCH":

        if ruta.endswith("/estado"):

            kwargs["json"] = {
                "activo": False,
            }

        else:

            kwargs["json"] = {
                "rol": "admin",
            }

    response = operator_client.request(
        metodo,
        ruta,
        **kwargs,
    )

    verificar_status(response, 403)

    assert response.json()["error"]["code"] == (
        "permission_denied"
    )