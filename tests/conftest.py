import os
from getpass import getpass

import httpx
import pytest


# ==========================================
# CONFIGURACIÓN
# ==========================================

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 30.0


# ==========================================
# CREDENCIALES
# ==========================================

@pytest.fixture(scope="session")
def credentials():

    return {
        "admin": {
            "usuario": (
                os.getenv("TEST_ADMIN_USER")
                or input("Usuario administrador: ")
            ),
            "password": (
                os.getenv("TEST_ADMIN_PASSWORD")
                or getpass("Password administrador: ")
            ),
        },
        "operator": {
            "usuario": "test_auth",
            "password": (
                os.getenv("TEST_OPERATOR_PASSWORD")
                or getpass("Password test_auth: ")
            ),
        },
    }


# ==========================================
# CLIENTE HTTP
# ==========================================

@pytest.fixture
def client():

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as http_client:

        yield http_client


# ==========================================
# LOGIN AUTOMÁTICO
# ==========================================

def login_user(client, credentials):

    response = client.post(
        "/auth/login",
        json=credentials,
    )

    assert response.status_code == 200, (
        f"Error de login: HTTP {response.status_code}"
    )

    data = response.json()

    assert data.get("access_token")
    assert data.get("usuario")

    return data


# ==========================================
# CLIENTE ADMINISTRADOR
# ==========================================

@pytest.fixture
def admin_client(credentials):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        data = login_user(
            client,
            credentials["admin"],
        )

        assert data["usuario"]["rol"] == "admin"

        client.headers["Authorization"] = (
            f"Bearer {data['access_token']}"
        )

        try:
            yield client
        finally:
            client.post("/auth/logout")


# ==========================================
# CLIENTE OPERADOR
# ==========================================

@pytest.fixture
def operator_client(credentials):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        data = login_user(
            client,
            credentials["operator"],
        )

        assert data["usuario"]["rol"] == "operador"

        client.headers["Authorization"] = (
            f"Bearer {data['access_token']}"
        )

        try:
            yield client
        finally:
            client.post("/auth/logout")