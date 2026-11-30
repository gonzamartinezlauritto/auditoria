from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.services import bootstrap_service
from app.services import user_service


# ==========================================
# HTTP 503 - SATURACIÓN CRIPTOGRÁFICA
# ==========================================

def test_crear_usuario_preserva_http_503(monkeypatch):

    def hash_saturado(password):
        raise HTTPException(
            status_code=503,
            detail="Servicio temporalmente ocupado",
            headers={"Retry-After": "3"},
        )

    monkeypatch.setattr(
        user_service,
        "hash_password",
        hash_saturado,
    )

    with pytest.raises(HTTPException) as error:

        user_service.crear_usuario(
            username="pytest_security",
            nombre="Usuario Prueba",
            email="pytest_security@example.com",
            password="Password123",
            rol="operador",
        )

    assert error.value.status_code == 503
    assert error.value.headers["Retry-After"] == "3"


# ==========================================
# BOOTSTRAP - CONFIGURACIÓN AISLADA
# ==========================================

@pytest.fixture
def bootstrap_config(monkeypatch):

    monkeypatch.setattr(
        bootstrap_service,
        "INITIAL_ADMIN_ENABLED",
        True,
    )

    monkeypatch.setenv(
        "INITIAL_ADMIN_USERNAME",
        "pytest_bootstrap",
    )

    monkeypatch.setenv(
        "INITIAL_ADMIN_NAME",
        "Administrador Prueba",
    )

    monkeypatch.setenv(
        "INITIAL_ADMIN_EMAIL",
        "pytest_bootstrap@example.com",
    )

    monkeypatch.setenv(
        "INITIAL_ADMIN_PASSWORD",
        "Password123",
    )

    conn = MagicMock()

    transaction = MagicMock()
    transaction.return_value.__enter__.return_value = conn

    repository = MagicMock()

    repository.count_active_admins.return_value = 0
    repository.find_by_username.return_value = None
    repository.find_by_email.return_value = None

    repository.insert_usuario.return_value = {
        "id": 999,
        "rol": "admin",
        "activo": True,
    }

    hash_password = MagicMock(
        return_value="hash_simulado"
    )

    monkeypatch.setattr(
        bootstrap_service,
        "transaction",
        transaction,
    )

    monkeypatch.setattr(
        bootstrap_service,
        "user_repository",
        repository,
    )

    monkeypatch.setattr(
        bootstrap_service,
        "hash_password",
        hash_password,
    )

    return conn, repository, hash_password


# ==========================================
# BOOTSTRAP - CREACIÓN INICIAL
# ==========================================

def test_bootstrap_crea_administrador(
    bootstrap_config,
):

    conn, repository, hash_password = bootstrap_config

    bootstrap_service.crear_admin_inicial()

    repository.lock_admin_users.assert_called_once_with(
        conn=conn,
    )

    repository.count_active_admins.assert_called_once_with(
        conn=conn,
    )

    hash_password.assert_called_once_with(
        "Password123"
    )

    repository.insert_usuario.assert_called_once_with(
        conn=conn,
        username="pytest_bootstrap",
        nombre="Administrador Prueba",
        email="pytest_bootstrap@example.com",
        password_hash="hash_simulado",
        rol="admin",
    )


# ==========================================
# BOOTSTRAP - ADMINISTRADOR EXISTENTE
# ==========================================

def test_bootstrap_omite_si_existe_admin(
    bootstrap_config,
):

    _, repository, hash_password = bootstrap_config

    repository.count_active_admins.return_value = 1

    bootstrap_service.crear_admin_inicial()

    repository.insert_usuario.assert_not_called()
    hash_password.assert_not_called()


# ==========================================
# BOOTSTRAP - IDENTIDAD DUPLICADA
# ==========================================

def test_bootstrap_rechaza_identidad_duplicada(
    bootstrap_config,
):

    _, repository, hash_password = bootstrap_config

    repository.find_by_username.return_value = {
        "id": 100,
    }

    with pytest.raises(
        RuntimeError,
        match="Conflicto de identidad",
    ):

        bootstrap_service.crear_admin_inicial()

    repository.insert_usuario.assert_not_called()
    hash_password.assert_not_called()


# ==========================================
# BOOTSTRAP - DESHABILITADO
# ==========================================

def test_bootstrap_deshabilitado(
    monkeypatch,
):

    monkeypatch.setattr(
        bootstrap_service,
        "INITIAL_ADMIN_ENABLED",
        False,
    )

    transaction = MagicMock()

    monkeypatch.setattr(
        bootstrap_service,
        "transaction",
        transaction,
    )

    bootstrap_service.crear_admin_inicial()

    transaction.assert_not_called()