from unittest.mock import Mock

import pytest

from psycopg2.errors import UniqueViolation

from app.services import user_service

from app.exceptions.base import InternalServerError

from app.exceptions.user_exceptions import (
    UsernameDuplicadoError,
    EmailDuplicadoError,
)


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def crear_error_unique(restriccion):

    error = Mock(spec=UniqueViolation)

    error.diag = Mock()
    error.diag.constraint_name = restriccion

    return error


# ==========================================
# RESTRICCIONES DE POSTGRESQL
# ==========================================

@pytest.mark.parametrize(
    "restriccion, excepcion",
    [
        (
            "usuarios_username_key",
            UsernameDuplicadoError,
        ),
        (
            "usuarios_email_key",
            EmailDuplicadoError,
        ),
        (
            "usuarios_pkey",
            InternalServerError,
        ),
        (
            "restriccion_desconocida",
            InternalServerError,
        ),
        (
            None,
            InternalServerError,
        ),
    ],
)
def test_unique_violation_mapping(
    restriccion,
    excepcion,
):

    error = crear_error_unique(restriccion)

    # Se utiliza una excepción real con diagnóstico
    # simulado para permitir el encadenamiento.
    class SimulatedUniqueViolation(UniqueViolation):

        @property
        def diag(self):
            return error.diag

    with pytest.raises(excepcion):

        user_service._manejar_error_usuario_duplicado(
            SimulatedUniqueViolation()
        )


# ==========================================
# VALIDACIÓN PREVIA DE DUPLICADOS
# ==========================================

@pytest.fixture
def repository_mock(monkeypatch):

    username_mock = Mock(return_value=None)
    email_mock = Mock(return_value=None)

    monkeypatch.setattr(
        user_service.user_repository,
        "find_by_username",
        username_mock,
    )

    monkeypatch.setattr(
        user_service.user_repository,
        "find_by_email",
        email_mock,
    )

    return username_mock, email_mock


def test_duplicate_username(repository_mock):

    username_mock, email_mock = repository_mock

    username_mock.return_value = {"id": 100}

    with pytest.raises(UsernameDuplicadoError):

        user_service._validar_usuario_duplicado(
            conn=Mock(),
            username="usuario_prueba",
            email="prueba@example.com",
        )

    email_mock.assert_not_called()


def test_duplicate_email(repository_mock):

    username_mock, email_mock = repository_mock

    email_mock.return_value = {"id": 100}

    with pytest.raises(EmailDuplicadoError):

        user_service._validar_usuario_duplicado(
            conn=Mock(),
            username="usuario_prueba",
            email="prueba@example.com",
        )


def test_unique_username_and_email(repository_mock):

    user_service._validar_usuario_duplicado(
        conn=Mock(),
        username="usuario_prueba",
        email="prueba@example.com",
    )


def test_update_preserves_own_username_and_email(
    repository_mock,
):

    username_mock, email_mock = repository_mock

    username_mock.return_value = {"id": 100}
    email_mock.return_value = {"id": 100}

    user_service._validar_usuario_duplicado(
        conn=Mock(),
        username="usuario_prueba",
        email="prueba@example.com",
        usuario_id=100,
    )


def test_update_rejects_another_username(
    repository_mock,
):

    username_mock, email_mock = repository_mock

    username_mock.return_value = {"id": 200}

    with pytest.raises(UsernameDuplicadoError):

        user_service._validar_usuario_duplicado(
            conn=Mock(),
            username="usuario_prueba",
            email="prueba@example.com",
            usuario_id=100,
        )


def test_update_rejects_another_email(
    repository_mock,
):

    username_mock, email_mock = repository_mock

    email_mock.return_value = {"id": 200}

    with pytest.raises(EmailDuplicadoError):

        user_service._validar_usuario_duplicado(
            conn=Mock(),
            username="usuario_prueba",
            email="prueba@example.com",
            usuario_id=100,
        )