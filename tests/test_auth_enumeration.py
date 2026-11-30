
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from argon2 import Type, extract_parameters

from app.services import auth_service

from app.security.password import (
    hash_password,
    verify_password,
)

from app.exceptions.user_exceptions import (
    CredencialesInvalidasError,
    UsuarioInactivoError,
)


# ==========================================
# CONSTANTES
# ==========================================

PASSWORD = "PytestSecurity123!"

WRONG_PASSWORD = "PytestSecurity456!"

USERNAME = "pytest_enumeration"

EMAIL = "pytest_enumeration@example.com"


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture(scope="module")
def hash_real():

    return hash_password(PASSWORD)


@pytest.fixture
def usuario_activo(hash_real):

    return {
        "id": 999999,
        "username": USERNAME,
        "nombre": "Usuario temporal",
        "email": EMAIL,
        "rol": "operador",
        "activo": True,
        "password_hash": hash_real,
    }


@pytest.fixture
def usuario_inactivo(usuario_activo):

    return {
        **usuario_activo,
        "activo": False,
    }


@pytest.fixture
def contexto_mock(monkeypatch):

    conn = Mock()

    eventos = []

    @contextmanager
    def transaction_mock():

        eventos.append("begin")

        try:

            yield conn

        except BaseException:

            eventos.append("rollback")

            raise

        else:

            eventos.append("commit")

        finally:

            eventos.append("close")

    buscar_usuario = Mock()

    verificar_password = Mock(
        return_value=False
    )

    crear_sesion = Mock(
        return_value={
            "expires_at": (
                datetime.now(timezone.utc)
                + timedelta(hours=14)
            ),
        }
    )

    generar_tokens = Mock(
        return_value={
            "access_token": "access-token-test",
            "refresh_token": "refresh-token-test",
            "token_type": "bearer",
        }
    )

    logger_mock = Mock()

    monkeypatch.setattr(
        auth_service,
        "transaction",
        transaction_mock,
    )

    monkeypatch.setattr(
        auth_service.user_repository,
        "find_by_username_or_email_for_update",
        buscar_usuario,
    )

    monkeypatch.setattr(
        auth_service,
        "verify_password",
        verificar_password,
    )

    monkeypatch.setattr(
        auth_service.session_repository,
        "create_session",
        crear_sesion,
    )

    monkeypatch.setattr(
        auth_service,
        "_generar_tokens",
        generar_tokens,
    )

    monkeypatch.setattr(
        auth_service,
        "logger",
        logger_mock,
    )

    return {
        "conn": conn,
        "eventos": eventos,
        "buscar": buscar_usuario,
        "verificar": verificar_password,
        "crear_sesion": crear_sesion,
        "generar_tokens": generar_tokens,
        "logger": logger_mock,
    }


def verificar_login_rechazado(contexto):

    contexto["crear_sesion"].assert_not_called()

    contexto["generar_tokens"].assert_not_called()

    contexto["logger"].info.assert_not_called()

    assert contexto["eventos"] == [
        "begin",
        "rollback",
        "close",
    ]


# ==========================================
# 1. CONFIGURACIÓN DEL DUMMY HASH
# ==========================================

def test_dummy_hash_exists():

    assert isinstance(
        auth_service.DUMMY_PASSWORD_HASH,
        str,
    )

    assert auth_service.DUMMY_PASSWORD_HASH


def test_dummy_hash_uses_argon2id():

    parametros = extract_parameters(
        auth_service.DUMMY_PASSWORD_HASH
    )

    assert parametros.type == Type.ID


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("version", 19),
        ("memory_cost", 65536),
        ("time_cost", 3),
        ("parallelism", 4),
        ("salt_len", 16),
        ("hash_len", 32),
    ],
)
def test_dummy_hash_parameters(
    campo,
    valor,
):

    parametros = extract_parameters(
        auth_service.DUMMY_PASSWORD_HASH
    )

    assert getattr(
        parametros,
        campo,
    ) == valor


def test_dummy_hash_matches_real_hash_configuration(
    hash_real,
):

    parametros_dummy = extract_parameters(
        auth_service.DUMMY_PASSWORD_HASH
    )

    parametros_reales = extract_parameters(
        hash_real
    )

    assert parametros_dummy == parametros_reales


def test_dummy_hash_is_not_real_user_hash(
    hash_real,
):

    assert (
        auth_service.DUMMY_PASSWORD_HASH
        != hash_real
    )


# ==========================================
# 2. USUARIOS INEXISTENTES
# ==========================================

@pytest.mark.parametrize(
    "identificador",
    [
        "usuario_inexistente",
        "inexistente@example.com",
        "USUARIO_INEXISTENTE",
        "  usuario_inexistente  ",
        "usuario_123456789",
    ],
)
def test_unknown_user_executes_dummy_verification(
    contexto_mock,
    identificador,
):

    contexto_mock["buscar"].return_value = None

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario=identificador,
            password=PASSWORD,
        )

    contexto_mock["buscar"].assert_called_once_with(
        conn=contexto_mock["conn"],
        usuario=identificador.strip(),
    )

    contexto_mock["verificar"].assert_called_once_with(
        plain_password=PASSWORD,
        hashed_password=auth_service.DUMMY_PASSWORD_HASH,
    )

    verificar_login_rechazado(
        contexto_mock
    )


@pytest.mark.parametrize(
    "resultado_verificacion",
    [
        True,
        False,
    ],
)
def test_unknown_user_can_never_authenticate(
    contexto_mock,
    resultado_verificacion,
):

    contexto_mock["buscar"].return_value = None

    contexto_mock["verificar"].return_value = (
        resultado_verificacion
    )

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario="usuario_inexistente",
            password=PASSWORD,
        )

    contexto_mock["verificar"].assert_called_once()

    verificar_login_rechazado(
        contexto_mock
    )


# ==========================================
# 3. USUARIOS EXISTENTES
# ==========================================

@pytest.mark.parametrize(
    "identificador",
    [
        USERNAME,
        EMAIL,
        f"  {USERNAME}  ",
        f"  {EMAIL}  ",
    ],
)
def test_existing_user_uses_real_hash(
    contexto_mock,
    usuario_activo,
    identificador,
):

    contexto_mock["buscar"].return_value = (
        usuario_activo
    )

    contexto_mock["verificar"].return_value = False

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario=identificador,
            password=WRONG_PASSWORD,
        )

    contexto_mock["buscar"].assert_called_once_with(
        conn=contexto_mock["conn"],
        usuario=identificador.strip(),
    )

    contexto_mock["verificar"].assert_called_once_with(
        plain_password=WRONG_PASSWORD,
        hashed_password=usuario_activo["password_hash"],
    )

    verificar_login_rechazado(
        contexto_mock
    )


# ==========================================
# 4. USUARIOS INACTIVOS
# ==========================================

@pytest.mark.parametrize(
    "identificador",
    [
        USERNAME,
        EMAIL,
    ],
)
def test_inactive_user_with_wrong_password(
    contexto_mock,
    usuario_inactivo,
    identificador,
):

    contexto_mock["buscar"].return_value = (
        usuario_inactivo
    )

    contexto_mock["verificar"].return_value = False

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario=identificador,
            password=WRONG_PASSWORD,
        )

    contexto_mock["verificar"].assert_called_once_with(
        plain_password=WRONG_PASSWORD,
        hashed_password=usuario_inactivo["password_hash"],
    )

    verificar_login_rechazado(
        contexto_mock
    )


@pytest.mark.parametrize(
    "identificador",
    [
        USERNAME,
        EMAIL,
    ],
)
def test_inactive_user_with_correct_password(
    contexto_mock,
    usuario_inactivo,
    identificador,
):

    contexto_mock["buscar"].return_value = (
        usuario_inactivo
    )

    contexto_mock["verificar"].return_value = True

    with pytest.raises(
        UsuarioInactivoError
    ):

        auth_service.login(
            usuario=identificador,
            password=PASSWORD,
        )

    contexto_mock["verificar"].assert_called_once_with(
        plain_password=PASSWORD,
        hashed_password=usuario_inactivo["password_hash"],
    )

    verificar_login_rechazado(
        contexto_mock
    )


# ==========================================
# 5. LOGIN EXITOSO
# ==========================================

@pytest.mark.parametrize(
    "identificador",
    [
        USERNAME,
        EMAIL,
    ],
)
def test_active_user_with_correct_password(
    contexto_mock,
    usuario_activo,
    identificador,
):

    contexto_mock["buscar"].return_value = (
        usuario_activo
    )

    contexto_mock["verificar"].return_value = True

    resultado = auth_service.login(
        usuario=identificador,
        password=PASSWORD,
    )

    contexto_mock["verificar"].assert_called_once_with(
        plain_password=PASSWORD,
        hashed_password=usuario_activo["password_hash"],
    )

    contexto_mock["crear_sesion"].assert_called_once()

    contexto_mock["generar_tokens"].assert_called_once()

    assert resultado == (
        contexto_mock["generar_tokens"].return_value
    )

    assert contexto_mock["eventos"] == [
        "begin",
        "commit",
        "close",
    ]

    contexto_mock["logger"].info.assert_called_once()


# ==========================================
# 6. EQUIVALENCIA DE ERRORES
# ==========================================

@pytest.mark.parametrize(
    "estado_usuario",
    [
        "inexistente",
        "activo",
        "inactivo",
    ],
)
def test_invalid_credentials_have_same_error(
    contexto_mock,
    usuario_activo,
    usuario_inactivo,
    estado_usuario,
):

    usuarios = {
        "inexistente": None,
        "activo": usuario_activo,
        "inactivo": usuario_inactivo,
    }

    contexto_mock["buscar"].return_value = (
        usuarios[estado_usuario]
    )

    contexto_mock["verificar"].return_value = False

    error_esperado = CredencialesInvalidasError()

    with pytest.raises(
        CredencialesInvalidasError
    ) as error:

        auth_service.login(
            usuario=USERNAME,
            password=WRONG_PASSWORD,
        )

    assert type(error.value) is type(
        error_esperado
    )

    assert str(error.value) == str(
        error_esperado
    )

    assert error.value.status_code == (
        error_esperado.status_code
    )

    assert error.value.code == (
        error_esperado.code
    )

    assert error.value.message == (
        error_esperado.message
    )

    contexto_mock["verificar"].assert_called_once()

    verificar_login_rechazado(
        contexto_mock
    )


# ==========================================
# 7. VERIFICACIÓN CRIPTOGRÁFICA REAL
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        PASSWORD,
        WRONG_PASSWORD,
        "12345678",
        "A" * 128,
    ],
)
def test_unknown_user_with_real_verification(
    monkeypatch,
    contexto_mock,
    password,
):

    contexto_mock["buscar"].return_value = None

    verificador_real = Mock(
        wraps=verify_password
    )

    monkeypatch.setattr(
        auth_service,
        "verify_password",
        verificador_real,
    )

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario="usuario_inexistente",
            password=password,
        )

    verificador_real.assert_called_once_with(
        plain_password=password,
        hashed_password=auth_service.DUMMY_PASSWORD_HASH,
    )

    verificar_login_rechazado(
        contexto_mock
    )


def test_existing_user_with_real_wrong_password(
    monkeypatch,
    contexto_mock,
    usuario_activo,
):

    contexto_mock["buscar"].return_value = (
        usuario_activo
    )

    verificador_real = Mock(
        wraps=verify_password
    )

    monkeypatch.setattr(
        auth_service,
        "verify_password",
        verificador_real,
    )

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario=USERNAME,
            password=WRONG_PASSWORD,
        )

    verificador_real.assert_called_once_with(
        plain_password=WRONG_PASSWORD,
        hashed_password=usuario_activo["password_hash"],
    )

    verificar_login_rechazado(
        contexto_mock
    )


def test_existing_user_with_real_correct_password(
    monkeypatch,
    contexto_mock,
    usuario_activo,
):

    contexto_mock["buscar"].return_value = (
        usuario_activo
    )

    monkeypatch.setattr(
        auth_service,
        "verify_password",
        verify_password,
    )

    resultado = auth_service.login(
        usuario=USERNAME,
        password=PASSWORD,
    )

    assert resultado == (
        contexto_mock["generar_tokens"].return_value
    )

    contexto_mock["crear_sesion"].assert_called_once()

    contexto_mock["generar_tokens"].assert_called_once()

    assert contexto_mock["eventos"] == [
        "begin",
        "commit",
        "close",
    ]


# ==========================================
# 8. REUTILIZACIÓN DEL DUMMY HASH
# ==========================================

def test_dummy_hash_is_reused_between_attempts(
    monkeypatch,
    contexto_mock,
):

    contexto_mock["buscar"].return_value = None

    generador_hash = Mock()

    monkeypatch.setattr(
        auth_service,
        "hash_password",
        generador_hash,
    )

    hash_inicial = (
        auth_service.DUMMY_PASSWORD_HASH
    )

    for numero in range(5):

        with pytest.raises(
            CredencialesInvalidasError
        ):

            auth_service.login(
                usuario=f"inexistente_{numero}",
                password=PASSWORD,
            )

    assert contexto_mock["verificar"].call_count == 5

    for llamada in (
        contexto_mock["verificar"].call_args_list
    ):

        assert llamada.kwargs[
            "hashed_password"
        ] == hash_inicial

    generador_hash.assert_not_called()

    contexto_mock["crear_sesion"].assert_not_called()

    contexto_mock["generar_tokens"].assert_not_called()

    assert (
        auth_service.DUMMY_PASSWORD_HASH
        == hash_inicial
    )


# ==========================================
# 9. ORDEN DE EJECUCIÓN
# ==========================================

@pytest.mark.parametrize(
    "usuario_existe",
    [
        True,
        False,
    ],
)
def test_lookup_occurs_before_verification(
    contexto_mock,
    usuario_activo,
    usuario_existe,
):

    operaciones = []

    def buscar(**kwargs):

        operaciones.append("buscar")

        if usuario_existe:

            return usuario_activo

        return None

    def verificar(**kwargs):

        operaciones.append("verificar")

        return False

    contexto_mock["buscar"].side_effect = buscar

    contexto_mock["verificar"].side_effect = verificar

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario=USERNAME,
            password=WRONG_PASSWORD,
        )

    assert operaciones == [
        "buscar",
        "verificar",
    ]

    verificar_login_rechazado(
        contexto_mock
    )


def test_session_creation_occurs_after_verification(
    contexto_mock,
    usuario_activo,
):

    operaciones = []

    def verificar(**kwargs):

        operaciones.append("verificar")

        return True

    def crear_sesion(**kwargs):

        operaciones.append("crear_sesion")

        return {
            "expires_at": kwargs["expires_at"],
        }

    def generar_tokens(**kwargs):

        operaciones.append("generar_tokens")

        return {
            "access_token": "test",
            "refresh_token": "test",
        }

    contexto_mock["buscar"].return_value = (
        usuario_activo
    )

    contexto_mock["verificar"].side_effect = verificar

    contexto_mock["crear_sesion"].side_effect = (
        crear_sesion
    )

    contexto_mock["generar_tokens"].side_effect = (
        generar_tokens
    )

    auth_service.login(
        usuario=USERNAME,
        password=PASSWORD,
    )

    assert operaciones == [
        "verificar",
        "crear_sesion",
        "generar_tokens",
    ]


# ==========================================
# 10. ERRORES INTERNOS
# ==========================================

@pytest.mark.parametrize(
    "usuario_existe",
    [
        True,
        False,
    ],
)
def test_unexpected_verification_error_propagates(
    contexto_mock,
    usuario_activo,
    usuario_existe,
):

    contexto_mock["buscar"].return_value = (
        usuario_activo
        if usuario_existe
        else None
    )

    error_original = RuntimeError(
        "Error interno simulado"
    )

    contexto_mock["verificar"].side_effect = (
        error_original
    )

    with pytest.raises(RuntimeError) as error:

        auth_service.login(
            usuario=USERNAME,
            password=PASSWORD,
        )

    assert error.value is error_original

    verificar_login_rechazado(
        contexto_mock
    )


def test_repository_error_does_not_create_session(
    contexto_mock,
):

    error_original = RuntimeError(
        "Error de base de datos simulado"
    )

    contexto_mock["buscar"].side_effect = (
        error_original
    )

    with pytest.raises(RuntimeError) as error:

        auth_service.login(
            usuario=USERNAME,
            password=PASSWORD,
        )

    assert error.value is error_original

    contexto_mock["verificar"].assert_not_called()

    verificar_login_rechazado(
        contexto_mock
    )


# ==========================================
# 11. SEGURIDAD DE LOGS
# ==========================================

@pytest.mark.parametrize(
    "estado_usuario",
    [
        "inexistente",
        "activo",
        "inactivo",
    ],
)
def test_failed_login_does_not_log_sensitive_values(
    contexto_mock,
    usuario_activo,
    usuario_inactivo,
    estado_usuario,
):

    usuarios = {
        "inexistente": None,
        "activo": usuario_activo,
        "inactivo": usuario_inactivo,
    }

    contexto_mock["buscar"].return_value = (
        usuarios[estado_usuario]
    )

    contexto_mock["verificar"].return_value = False

    with pytest.raises(
        CredencialesInvalidasError
    ):

        auth_service.login(
            usuario=USERNAME,
            password=WRONG_PASSWORD,
        )

    registros = str(
        contexto_mock["logger"].mock_calls
    )

    assert USERNAME not in registros

    assert PASSWORD not in registros

    assert WRONG_PASSWORD not in registros

    assert usuario_activo[
        "password_hash"
    ] not in registros

    assert auth_service.DUMMY_PASSWORD_HASH not in registros


def test_successful_login_does_not_log_password_or_hash(
    contexto_mock,
    usuario_activo,
):

    contexto_mock["buscar"].return_value = (
        usuario_activo
    )

    contexto_mock["verificar"].return_value = True

    auth_service.login(
        usuario=USERNAME,
        password=PASSWORD,
    )

    registros = str(
        contexto_mock["logger"].mock_calls
    )

    assert PASSWORD not in registros

    assert usuario_activo[
        "password_hash"
    ] not in registros

    assert auth_service.DUMMY_PASSWORD_HASH not in registros

    assert "access-token-test" not in registros

    assert "refresh-token-test" not in registros

    contexto_mock["logger"].info.assert_called_once()
