
import pytest

from pydantic import TypeAdapter, ValidationError

from app.security.password_policy import (
    MIN_PASSWORD_LENGTH,
    MAX_PASSWORD_LENGTH,
    is_valid_password,
)

from app.schemas.auth_schema import (
    PasswordAuth,
    LoginRequest,
    ChangePasswordRequest,
)

from app.schemas.user_schema import (
    PasswordUsuario,
    CrearUsuarioRequest,
)


# ==========================================
# CONSTANTES Y ADAPTADORES
# ==========================================

PASSWORD = "PytestSecurity123!"

AUTH_ADAPTER = TypeAdapter(PasswordAuth)

USER_ADAPTER = TypeAdapter(PasswordUsuario)


# ==========================================
# 1. CONFIGURACIÓN DE LA POLÍTICA
# ==========================================

def test_minimum_password_length():

    assert MIN_PASSWORD_LENGTH == 8


def test_maximum_password_length():

    assert MAX_PASSWORD_LENGTH == 128


def test_password_length_configuration_is_consistent():

    assert (
        0
        < MIN_PASSWORD_LENGTH
        <= MAX_PASSWORD_LENGTH
    )


# ==========================================
# 2. LONGITUDES VÁLIDAS
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        8,
        9,
        15,
        32,
        64,
        127,
        128,
    ],
)
def test_valid_password_lengths(
    longitud,
):

    password = "A" * longitud

    assert is_valid_password(
        password
    ) is True


# ==========================================
# 3. LONGITUDES INVÁLIDAS
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        0,
        1,
        7,
        129,
        256,
        1024,
        10000,
    ],
)
def test_invalid_password_lengths(
    longitud,
):

    password = "A" * longitud

    assert is_valid_password(
        password
    ) is False


# ==========================================
# 4. TIPOS DE DATOS INVÁLIDOS
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        None,
        12345678,
        12.345678,
        True,
        False,
        b"Password123!",
        [],
        {},
        (),
    ],
)
def test_invalid_password_types(
    password,
):

    assert is_valid_password(
        password
    ) is False


# ==========================================
# 5. UNICODE Y CARACTERES ESPECIALES
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        "Contraseña123!",
        "ContraseñaÁÉÍÓÚ",
        "日本語のパスワード123",
        "Password🔐123!",
        "🔐" * 128,
        "ñ" * 128,
        " Password123! ",
        "Password con espacios",
        "Password\t123!",
        "Password\n123!",
        "Password\x00123!",
        " " * 8,
    ],
)
def test_valid_unicode_and_special_characters(
    password,
):

    assert is_valid_password(
        password
    ) is True


@pytest.mark.parametrize(
    "password",
    [
        "Password123\ud800",
        "Password123\udfff",
        "\ud800" * 8,
    ],
)
def test_invalid_unicode(
    password,
):

    assert is_valid_password(
        password
    ) is False


# ==========================================
# 6. CONSISTENCIA ENTRE POLÍTICA Y SCHEMAS
# ==========================================

@pytest.mark.parametrize(
    "adapter",
    [
        AUTH_ADAPTER,
        USER_ADAPTER,
    ],
    ids=[
        "auth",
        "user",
    ],
)
@pytest.mark.parametrize(
    "longitud",
    [
        8,
        9,
        64,
        127,
        128,
    ],
)
def test_schemas_accept_valid_password_lengths(
    adapter,
    longitud,
):

    password = "A" * longitud

    assert is_valid_password(
        password
    ) is True

    resultado = adapter.validate_python(
        password
    )

    assert (
        resultado.get_secret_value()
        == password
    )


@pytest.mark.parametrize(
    "adapter",
    [
        AUTH_ADAPTER,
        USER_ADAPTER,
    ],
    ids=[
        "auth",
        "user",
    ],
)
@pytest.mark.parametrize(
    "longitud",
    [
        0,
        1,
        7,
        129,
        256,
    ],
)
def test_schemas_reject_invalid_password_lengths(
    adapter,
    longitud,
):

    password = "A" * longitud

    assert is_valid_password(
        password
    ) is False

    with pytest.raises(
        ValidationError
    ):

        adapter.validate_python(
            password
        )


# ==========================================
# 7. CONTRATO JSON SCHEMA
# ==========================================

@pytest.mark.parametrize(
    "adapter",
    [
        AUTH_ADAPTER,
        USER_ADAPTER,
    ],
    ids=[
        "auth",
        "user",
    ],
)
def test_json_schema_uses_password_policy(
    adapter,
):

    schema = adapter.json_schema()

    assert (
        schema["minLength"]
        == MIN_PASSWORD_LENGTH
    )

    assert (
        schema["maxLength"]
        == MAX_PASSWORD_LENGTH
    )


# ==========================================
# 8. PRESERVACIÓN DE CONTRASEÑAS
# ==========================================

@pytest.mark.parametrize(
    "adapter",
    [
        AUTH_ADAPTER,
        USER_ADAPTER,
    ],
    ids=[
        "auth",
        "user",
    ],
)
@pytest.mark.parametrize(
    "password",
    [
        " Password123!",
        "Password123! ",
        " Password123! ",
        "Contrase\u00f1a123!",
        "Contrasen\u0303a123!",
        "🔐" * 128,
    ],
)
def test_schemas_do_not_modify_password(
    adapter,
    password,
):

    resultado = adapter.validate_python(
        password
    )

    assert (
        resultado.get_secret_value()
        == password
    )


# ==========================================
# 9. INTEGRACIÓN CON LOGIN
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        8,
        128,
    ],
)
def test_login_accepts_password_boundaries(
    longitud,
):

    password = "A" * longitud

    request = LoginRequest(
        usuario="operador1",
        password=password,
    )

    assert (
        request.password.get_secret_value()
        == password
    )


@pytest.mark.parametrize(
    "longitud",
    [
        7,
        129,
    ],
)
def test_login_rejects_invalid_password_boundaries(
    longitud,
):

    with pytest.raises(
        ValidationError
    ):

        LoginRequest(
            usuario="operador1",
            password="A" * longitud,
        )


# ==========================================
# 10. INTEGRACIÓN CON CREACIÓN DE USUARIOS
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        8,
        128,
    ],
)
def test_create_user_accepts_password_boundaries(
    longitud,
):

    password = "A" * longitud

    request = CrearUsuarioRequest(
        username="operador1",
        nombre="Operador Prueba",
        email="operador@example.com",
        password=password,
        rol="operador",
    )

    assert (
        request.password.get_secret_value()
        == password
    )


@pytest.mark.parametrize(
    "longitud",
    [
        7,
        129,
    ],
)
def test_create_user_rejects_invalid_password_boundaries(
    longitud,
):

    with pytest.raises(
        ValidationError
    ):

        CrearUsuarioRequest(
            username="operador1",
            nombre="Operador Prueba",
            email="operador@example.com",
            password="A" * longitud,
            rol="operador",
        )


# ==========================================
# 11. INTEGRACIÓN CON CAMBIO DE CONTRASEÑA
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        8,
        128,
    ],
)
def test_change_password_accepts_password_boundaries(
    longitud,
):

    current_password = "A" * longitud

    new_password = "B" * longitud

    request = ChangePasswordRequest(
        current_password=current_password,
        new_password=new_password,
    )

    assert (
        request.current_password.get_secret_value()
        == current_password
    )

    assert (
        request.new_password.get_secret_value()
        == new_password
    )


@pytest.mark.parametrize(
    "campo",
    [
        "current_password",
        "new_password",
    ],
)
@pytest.mark.parametrize(
    "longitud",
    [
        7,
        129,
    ],
)
def test_change_password_rejects_invalid_boundaries(
    campo,
    longitud,
):

    datos = {
        "current_password": PASSWORD,
        "new_password": "PytestNewPassword123!",
    }

    datos[campo] = "A" * longitud

    with pytest.raises(
        ValidationError
    ):

        ChangePasswordRequest(
            **datos
        )


def test_change_password_rejects_equal_passwords():

    with pytest.raises(
        ValidationError
    ):

        ChangePasswordRequest(
            current_password=PASSWORD,
            new_password=PASSWORD,
        )


# ==========================================
# 12. PROTECCIÓN DE INFORMACIÓN SENSIBLE
# ==========================================

@pytest.mark.parametrize(
    "adapter",
    [
        AUTH_ADAPTER,
        USER_ADAPTER,
    ],
    ids=[
        "auth",
        "user",
    ],
)
def test_password_representation_is_masked(
    adapter,
):

    resultado = adapter.validate_python(
        PASSWORD
    )

    assert PASSWORD not in str(
        resultado
    )

    assert PASSWORD not in repr(
        resultado
    )

    assert (
        resultado.get_secret_value()
        == PASSWORD
    )
