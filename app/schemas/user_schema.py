from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StrictBool,
    StringConstraints,
    model_validator,
)

from pydantic_core import PydanticCustomError

from app.constants.roles import OPERADOR, ROLES_VALIDOS
from app.security.password_policy import (
    MIN_PASSWORD_LENGTH,
    MAX_PASSWORD_LENGTH,
)

# =========================================================
# VALIDADORES
# =========================================================

def validar_email(email: str) -> str:

    email = email.strip().lower()

    if len(email) > 150:
        raise PydanticCustomError(
            "email_too_long",
            "El correo electrónico no puede superar "
            "los 150 caracteres.",
        )

    return email


def normalizar_rol(valor):

    if isinstance(valor, str):
        return valor.strip().lower()

    return valor


def validar_rol(rol: str) -> str:

    if rol not in ROLES_VALIDOS:
        raise PydanticCustomError(
            "invalid_role",
            "Rol inválido. Valores permitidos: "
            f"{', '.join(sorted(ROLES_VALIDOS))}.",
        )

    return rol


# =========================================================
# TIPOS PERSONALIZADOS
# =========================================================

Username = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=3,
        max_length=100,
    ),
]


NombreUsuario = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=150,
    ),
]


EmailUsuario = Annotated[
    EmailStr,
    AfterValidator(validar_email),
]


RolUsuario = Annotated[
    str,
    BeforeValidator(normalizar_rol),
    AfterValidator(validar_rol),
]


PasswordUsuario = Annotated[
    SecretStr,
    Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    ),
]

# =========================================================
# MODELO BASE PARA REQUESTS
# =========================================================

class UsuarioRequestBase(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )


# =========================================================
# CREAR USUARIO
# =========================================================

class CrearUsuarioRequest(UsuarioRequestBase):

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "username": "operador1",
                "nombre": "Operador Prueba",
                "email": "operador1@ejemplo.com",
                "password": "Password123",
                "rol": "operador",
            }
        }
    )

    username: Username = Field(
        description="Nombre de usuario único.",
        examples=["operador1"],
    )

    nombre: NombreUsuario = Field(
        description="Nombre completo del usuario.",
        examples=["Operador Prueba"],
    )

    email: EmailUsuario = Field(
        description=(
            "Correo electrónico del usuario. "
            "Máximo 150 caracteres."
        ),
        examples=["operador1@ejemplo.com"],
    )

    password: PasswordUsuario = Field(
        description="Contraseña inicial del usuario.",
    )

    rol: RolUsuario = Field(
        default=OPERADOR,
        description=(
            "Rol asignado al usuario. "
            "Valores permitidos: admin, operador o consulta."
        ),
        examples=["operador"],
    )


# =========================================================
# ACTUALIZAR USUARIO
# =========================================================

class ActualizarUsuarioRequest(UsuarioRequestBase):

    username: Username = Field(
        description="Nombre de usuario.",
        examples=["operador1"],
    )

    nombre: NombreUsuario = Field(
        description="Nombre completo.",
        examples=["Operador Actualizado"],
    )

    email: EmailUsuario = Field(
        description="Correo electrónico.",
        examples=["operador1@ejemplo.com"],
    )

    rol: RolUsuario = Field(
        description=(
            "Rol asignado. "
            "Valores permitidos: admin, operador o consulta."
        ),
        examples=["operador"],
    )


# =========================================================
# EDITAR USUARIO PARCIALMENTE
# =========================================================

class EditarUsuarioRequest(UsuarioRequestBase):

    username: Username | None = Field(
        default=None,
        description=(
            "Nuevo nombre de usuario. "
            "Si no se envía, se conserva el actual."
        ),
        examples=["operador_editado"],
    )

    nombre: NombreUsuario | None = Field(
        default=None,
        description=(
            "Nuevo nombre completo. "
            "Si no se envía, se conserva el actual."
        ),
        examples=["Operador Editado"],
    )

    email: EmailUsuario | None = Field(
        default=None,
        description=(
            "Nuevo correo electrónico. "
            "Si no se envía, se conserva el actual."
        ),
        examples=["operador_editado@ejemplo.com"],
    )

    rol: RolUsuario | None = Field(
        default=None,
        description=(
            "Nuevo rol del usuario. "
            "Valores permitidos: admin, operador o consulta. "
            "Si no se envía, se conserva el actual."
        ),
        examples=["admin"],
    )

    @model_validator(mode="after")
    def validar_campos_enviados(self) -> Self:

        if not self.model_fields_set:
            raise PydanticCustomError(
                "empty_update",
                "Debe enviar al menos un campo "
                "para actualizar el usuario.",
            )

        for campo in self.model_fields_set:

            if getattr(self, campo) is None:
                raise PydanticCustomError(
                    "null_field_not_allowed",
                    "Los campos enviados no pueden "
                    "contener valores nulos.",
                )

        return self


# =========================================================
# CAMBIO DE ESTADO
# =========================================================

class CambiarEstadoRequest(UsuarioRequestBase):

    activo: StrictBool = Field(
        description=(
            "Estado del usuario. "
            "true = activo, false = inactivo."
        ),
        examples=[True],
    )


# =========================================================
# RESPONSE - USUARIO
# =========================================================

class UsuarioResponse(BaseModel):

    id: int
    username: str
    nombre: str | None
    email: str
    rol: str
    activo: bool

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 5,
                "username": "operador1",
                "nombre": "Operador Prueba",
                "email": "operador1@ejemplo.com",
                "rol": "operador",
                "activo": True,
            }
        }
    )


# =========================================================
# RESPONSE - MENSAJE
# =========================================================

class MensajeResponse(BaseModel):

    message: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "Operación realizada correctamente"
            }
        }
    )


# =========================================================
# USUARIO AUTENTICADO
# =========================================================

class CurrentUser(BaseModel):

    id: int
    username: str
    nombre: str | None
    email: str
    rol: str
    activo: bool