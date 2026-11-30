import pytest

from pydantic import SecretStr, ValidationError

from app.schemas.auth_schema import (
    ChangePasswordRequest,
    LoginRequest,
)


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def verificar_error(modelo, datos, codigo):

    with pytest.raises(ValidationError) as exc:
        modelo.model_validate(datos)

    assert any(
        error["type"] == codigo
        for error in exc.value.errors()
    )


# =========================================================
# LOGIN
# =========================================================

@pytest.mark.parametrize(
    "usuario",
    [
        "operador",
        "operador@example.com",
    ],
)
def test_login_valid_credentials(usuario):

    data = LoginRequest(
        usuario=usuario,
        password="Password123",
    )

    assert data.usuario == usuario
    assert isinstance(data.password, SecretStr)

    assert (
        data.password.get_secret_value()
        == "Password123"
    )


def test_login_normalizes_username():

    data = LoginRequest(
        usuario="  operador  ",
        password="Password123",
    )

    assert data.usuario == "operador"


@pytest.mark.parametrize(
    "usuario,codigo",
    [
        ("", "string_too_short"),
        ("   ", "string_too_short"),
        ("ab", "string_too_short"),
        ("a" * 151, "string_too_long"),
    ],
)
def test_login_invalid_username(usuario, codigo):

    verificar_error(
        LoginRequest,
        {
            "usuario": usuario,
            "password": "Password123",
        },
        codigo,
    )


@pytest.mark.parametrize(
    "password",
    ["1234567", "a" * 129],
)
def test_login_invalid_password_length(password):

    with pytest.raises(ValidationError):

        LoginRequest(
            usuario="operador",
            password=password,
        )


@pytest.mark.parametrize(
    "password",
    ["a" * 8, "a" * 128],
)
def test_login_password_boundaries(password):

    data = LoginRequest(
        usuario="operador",
        password=password,
    )

    assert data.password.get_secret_value() == password


@pytest.mark.parametrize(
    "campo",
    ["usuario", "password"],
)
def test_login_required_fields(campo):

    datos = {
        "usuario": "operador",
        "password": "Password123",
    }

    datos.pop(campo)

    verificar_error(
        LoginRequest,
        datos,
        "missing",
    )


@pytest.mark.parametrize(
    "campo",
    ["rol", "activo", "usuario_id", "access_token"],
)
def test_login_rejects_extra_fields(campo):

    verificar_error(
        LoginRequest,
        {
            "usuario": "operador",
            "password": "Password123",
            campo: "valor_no_permitido",
        },
        "extra_forbidden",
    )


def test_login_password_is_masked():

    password = "Password123"

    data = LoginRequest(
        usuario="operador",
        password=password,
    )

    assert password not in repr(data)
    assert password not in data.model_dump_json()


def test_login_preserves_password_whitespace():

    password = "  Password123  "

    data = LoginRequest(
        usuario="operador",
        password=password,
    )

    assert data.password.get_secret_value() == password


# =========================================================
# CAMBIO PERSONAL DE CONTRASEÑA
# =========================================================

def test_change_password_valid():

    data = ChangePasswordRequest(
        current_password="PasswordActual123",
        new_password="PasswordNueva456",
    )

    assert isinstance(
        data.current_password,
        SecretStr,
    )

    assert isinstance(
        data.new_password,
        SecretStr,
    )


def test_change_password_rejects_same_password():

    verificar_error(
        ChangePasswordRequest,
        {
            "current_password": "Password123",
            "new_password": "Password123",
        },
        "passwords_must_be_different",
    )


@pytest.mark.parametrize(
    "campo",
    ["current_password", "new_password"],
)
@pytest.mark.parametrize(
    "password",
    ["1234567", "a" * 129],
)
def test_change_password_invalid_length(
    campo,
    password,
):

    datos = {
        "current_password": "PasswordActual123",
        "new_password": "PasswordNueva456",
    }

    datos[campo] = password

    with pytest.raises(ValidationError):

        ChangePasswordRequest(**datos)


@pytest.mark.parametrize(
    "campo",
    ["current_password", "new_password"],
)
def test_change_password_required_fields(campo):

    datos = {
        "current_password": "PasswordActual123",
        "new_password": "PasswordNueva456",
    }

    datos.pop(campo)

    verificar_error(
        ChangePasswordRequest,
        datos,
        "missing",
    )


@pytest.mark.parametrize(
    "campo",
    ["usuario_id", "rol", "activo"],
)
def test_change_password_rejects_extra_fields(campo):

    verificar_error(
        ChangePasswordRequest,
        {
            "current_password": "PasswordActual123",
            "new_password": "PasswordNueva456",
            campo: "valor_no_permitido",
        },
        "extra_forbidden",
    )


def test_change_password_masks_passwords():

    current_password = "PasswordActual123"
    new_password = "PasswordNueva456"

    data = ChangePasswordRequest(
        current_password=current_password,
        new_password=new_password,
    )

    representacion = repr(data)
    serializacion = data.model_dump_json()

    assert current_password not in representacion
    assert new_password not in representacion

    assert current_password not in serializacion
    assert new_password not in serializacion