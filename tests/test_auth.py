# ==========================================
# LOGIN
# ==========================================

def test_login_admin(admin_client):

    response = admin_client.get("/users/me")

    assert response.status_code == 200
    assert response.json()["rol"] == "admin"


def test_login_operator(operator_client):

    response = operator_client.get("/users/me")

    assert response.status_code == 200

    data = response.json()

    assert data["username"] == "test_auth"
    assert data["rol"] == "operador"


def test_login_invalid_password(client):

    response = client.post(
        "/auth/login",
        json={
            "usuario": "test_auth",
            "password": "PasswordIncorrecta123!",
        },
    )

    assert response.status_code == 401

    assert (
        response.json()["error"]["code"]
        == "invalid_credentials"
    )


def test_login_invalid_body(client):

    response = client.post(
        "/auth/login",
        json={},
    )

    assert response.status_code == 422


# ==========================================
# ACCESS TOKEN
# ==========================================

def test_missing_token(client):

    response = client.get("/users/me")

    assert response.status_code == 401

    assert (
        response.json()["error"]["code"]
        == "authentication_required"
    )


def test_invalid_token(client):

    response = client.get(
        "/users/me",
        headers={
            "Authorization": "Bearer token_invalido"
        },
    )

    assert response.status_code == 401

    assert (
        response.json()["error"]["code"]
        == "invalid_token"
    )


# ==========================================
# PERMISOS
# ==========================================

def test_admin_permissions(admin_client):

    response = admin_client.get("/users")

    assert response.status_code == 200


def test_operator_permissions(operator_client):

    response = operator_client.get("/users")

    assert response.status_code == 403

    assert (
        response.json()["error"]["code"]
        == "permission_denied"
    )


# ==========================================
# REFRESH TOKEN
# ==========================================

def test_refresh_without_cookie(client):

    response = client.post("/auth/refresh")

    assert response.status_code == 401

    assert (
        response.json()["error"]["code"]
        == "invalid_refresh_token"
    )


def test_refresh_success(operator_client):

    response = operator_client.post(
        "/auth/refresh"
    )

    assert response.status_code == 200

    data = response.json()

    assert data.get("access_token")
    assert data["usuario"]["username"] == "test_auth"

    new_token = data["access_token"]

    operator_client.headers["Authorization"] = (
        f"Bearer {new_token}"
    )

    profile = operator_client.get("/users/me")

    assert profile.status_code == 200


# ==========================================
# LOGOUT
# ==========================================

def test_logout_revokes_access_token(
    operator_client,
):

    response = operator_client.post(
        "/auth/logout"
    )

    assert response.status_code == 200

    profile = operator_client.get("/users/me")

    assert profile.status_code == 401

    assert (
        profile.json()["error"]["code"]
        == "invalid_session"
    )

def test_logout_revokes_refresh_token(
    operator_client,
):

    cookies = list(
        operator_client.cookies.jar
    )

    assert cookies, "No se recibió cookie de sesión"

    response = operator_client.post(
        "/auth/logout"
    )

    assert response.status_code == 200

    for cookie in cookies:
        operator_client.cookies.jar.set_cookie(
            cookie
        )

    refresh = operator_client.post(
        "/auth/refresh"
    )

    assert refresh.status_code == 401

    assert (
        refresh.json()["error"]["code"]
        == "invalid_refresh_token"
    )