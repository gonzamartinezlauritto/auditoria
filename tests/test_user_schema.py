import pytest

from pydantic import SecretStr, ValidationError

from app.schemas.user_schema import (
    ActualizarUsuarioRequest,
    CambiarEstadoRequest,
    CrearUsuarioRequest,
    EditarUsuarioRequest,
)


# =========================================================
# DATOS DE PRUEBA
# =========================================================

@pytest.fixture
def datos_usuario():
    return {
        "username": "operador_prueba",
        "nombre": "Operador Prueba",
        "email": "operador@example.com",
        "password": "Password123",
        "rol": "operador",
    }


def verificar_error(modelo, datos, codigo):

    with pytest.raises(ValidationError) as exc:
        modelo.model_validate(datos)

    errores = exc.value.errors()

    assert any(
        error["type"] == codigo
        for error in errores
    )


# =========================================================
# CREACIÓN DE USUARIOS
# =========================================================

def test_create_valid_user(datos_usuario):

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert usuario.username == "operador_prueba"
    assert usuario.rol == "operador"
    assert isinstance(usuario.password, SecretStr)


def test_create_default_role(datos_usuario):

    datos_usuario.pop("rol")

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert usuario.rol == "operador"


@pytest.mark.parametrize(
    "rol",
    ["admin", "operador", "consulta"],
)
def test_create_valid_roles(datos_usuario, rol):

    datos_usuario["rol"] = rol

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert usuario.rol == rol


def test_create_normalizes_fields(datos_usuario):

    datos_usuario.update({
        "username": "  operador_prueba  ",
        "nombre": "  Operador Prueba  ",
        "email": "OPERADOR@EXAMPLE.COM",
        "rol": "  OPERADOR  ",
    })

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert usuario.username == "operador_prueba"
    assert usuario.nombre == "Operador Prueba"
    assert usuario.email == "operador@example.com"
    assert usuario.rol == "operador"


@pytest.mark.parametrize(
    "campo,valor,codigo",
    [
        ("username", "   ", "string_too_short"),
        ("username", "ab", "string_too_short"),
        ("username", "a" * 101, "string_too_long"),
        ("nombre", "   ", "string_too_short"),
        ("nombre", "a", "string_too_short"),
        ("nombre", "a" * 151, "string_too_long"),
        ("email", "email-invalido", "value_error"),
        ("rol", "superadmin", "invalid_role"),
    ],
)
def test_create_invalid_fields(
    datos_usuario,
    campo,
    valor,
    codigo,
):

    datos_usuario[campo] = valor

    verificar_error(
        CrearUsuarioRequest,
        datos_usuario,
        codigo,
    )


def test_create_email_too_long(datos_usuario):

    datos_usuario["email"] = (
        "a" * 60
        + "@"
        + "b" * 60
        + "."
        + "c" * 40
        + ".com"
    )

    verificar_error(
        CrearUsuarioRequest,
        datos_usuario,
        "email_too_long",
    )


@pytest.mark.parametrize(
    "campo",
    [
        "id",
        "activo",
        "password_hash",
        "created_at",
        "updated_at",
    ],
)
def test_create_rejects_extra_fields(
    datos_usuario,
    campo,
):

    datos_usuario[campo] = "valor_no_permitido"

    verificar_error(
        CrearUsuarioRequest,
        datos_usuario,
        "extra_forbidden",
    )


@pytest.mark.parametrize(
    "campo",
    ["username", "nombre", "email", "password"],
)
def test_create_required_fields(
    datos_usuario,
    campo,
):

    datos_usuario.pop(campo)

    verificar_error(
        CrearUsuarioRequest,
        datos_usuario,
        "missing",
    )


@pytest.mark.parametrize(
    "password",
    ["1234567", "a" * 129],
)
def test_create_invalid_password(
    datos_usuario,
    password,
):

    datos_usuario["password"] = password

    with pytest.raises(ValidationError):
        CrearUsuarioRequest(**datos_usuario)


@pytest.mark.parametrize(
    "password",
    ["a" * 8, "a" * 128],
)
def test_create_password_boundaries(
    datos_usuario,
    password,
):

    datos_usuario["password"] = password

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert usuario.password.get_secret_value() == password


def test_create_password_is_masked(datos_usuario):

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert datos_usuario["password"] not in repr(usuario)

    assert (
        datos_usuario["password"]
        not in usuario.model_dump_json()
    )


def test_create_preserves_password_whitespace(
    datos_usuario,
):

    password = "  Password123  "

    datos_usuario["password"] = password

    usuario = CrearUsuarioRequest(**datos_usuario)

    assert usuario.password.get_secret_value() == password


# =========================================================
# ACTUALIZACIÓN COMPLETA - PUT
# =========================================================

@pytest.fixture
def datos_actualizacion(datos_usuario):

    datos_usuario.pop("password")

    return datos_usuario


def test_put_valid_user(datos_actualizacion):

    usuario = ActualizarUsuarioRequest(
        **datos_actualizacion
    )

    assert usuario.username == "operador_prueba"
    assert usuario.rol == "operador"


@pytest.mark.parametrize(
    "campo",
    ["username", "nombre", "email", "rol"],
)
def test_put_requires_all_fields(
    datos_actualizacion,
    campo,
):

    datos_actualizacion.pop(campo)

    verificar_error(
        ActualizarUsuarioRequest,
        datos_actualizacion,
        "missing",
    )


@pytest.mark.parametrize(
    "campo",
    ["password", "activo", "id"],
)
def test_put_rejects_extra_fields(
    datos_actualizacion,
    campo,
):

    datos_actualizacion[campo] = "valor_no_permitido"

    verificar_error(
        ActualizarUsuarioRequest,
        datos_actualizacion,
        "extra_forbidden",
    )


def test_put_rejects_invalid_role(datos_actualizacion):

    datos_actualizacion["rol"] = "superadmin"

    verificar_error(
        ActualizarUsuarioRequest,
        datos_actualizacion,
        "invalid_role",
    )


# =========================================================
# ACTUALIZACIÓN PARCIAL - PATCH
# =========================================================

@pytest.mark.parametrize(
    "campo,valor",
    [
        ("username", "nuevo_usuario"),
        ("nombre", "Nuevo Nombre"),
        ("email", "nuevo@example.com"),
        ("rol", "consulta"),
    ],
)
def test_patch_single_field(campo, valor):

    usuario = EditarUsuarioRequest(
        **{campo: valor}
    )

    assert getattr(usuario, campo) == valor

    assert usuario.model_fields_set == {campo}


def test_patch_multiple_fields():

    usuario = EditarUsuarioRequest(
        nombre="Nuevo Nombre",
        rol="consulta",
    )

    assert usuario.nombre == "Nuevo Nombre"
    assert usuario.rol == "consulta"
    assert usuario.username is None
    assert usuario.email is None


def test_patch_rejects_empty_body():

    verificar_error(
        EditarUsuarioRequest,
        {},
        "empty_update",
    )


@pytest.mark.parametrize(
    "campo",
    ["username", "nombre", "email", "rol"],
)
def test_patch_rejects_null_fields(campo):

    verificar_error(
        EditarUsuarioRequest,
        {campo: None},
        "null_field_not_allowed",
    )


def test_patch_rejects_null_with_valid_field():

    verificar_error(
        EditarUsuarioRequest,
        {
            "nombre": "Nuevo Nombre",
            "email": None,
        },
        "null_field_not_allowed",
    )


@pytest.mark.parametrize(
    "campo",
    ["password", "activo", "id", "password_hash"],
)
def test_patch_rejects_extra_fields(campo):

    verificar_error(
        EditarUsuarioRequest,
        {
            "nombre": "Nuevo Nombre",
            campo: "valor_no_permitido",
        },
        "extra_forbidden",
    )


def test_patch_rejects_invalid_role():

    verificar_error(
        EditarUsuarioRequest,
        {"rol": "superadmin"},
        "invalid_role",
    )


# =========================================================
# CAMBIO DE ESTADO
# =========================================================

@pytest.mark.parametrize(
    "activo",
    [True, False],
)
def test_state_valid_boolean(activo):

    data = CambiarEstadoRequest(
        activo=activo,
    )

    assert data.activo is activo


@pytest.mark.parametrize(
    "activo",
    [
        "true",
        "false",
        "1",
        "0",
        1,
        0,
        1.0,
        0.0,
        None,
        [],
        {},
    ],
)
def test_state_rejects_invalid_boolean(activo):

    verificar_error(
        CambiarEstadoRequest,
        {"activo": activo},
        "bool_type",
    )


def test_state_requires_activo():

    verificar_error(
        CambiarEstadoRequest,
        {},
        "missing",
    )


def test_state_rejects_extra_fields():

    verificar_error(
        CambiarEstadoRequest,
        {
            "activo": False,
            "rol": "admin",
        },
        "extra_forbidden",
    )