from datetime import datetime
from typing import Annotated, Literal, Self
from app.security.password_policy import (
    MIN_PASSWORD_LENGTH,
    MAX_PASSWORD_LENGTH,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)

from pydantic_core import PydanticCustomError


# ==========================================
# TIPOS PERSONALIZADOS
# ==========================================

UsuarioLogin = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=3,
        max_length=150,
    ),
]

PasswordAuth = Annotated[
    SecretStr,
    Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    ),
]


# ==========================================
# MODELO BASE PARA REQUESTS
# ==========================================

class AuthRequestBase(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )


# ==========================================
# REQUEST - LOGIN
# ==========================================

class LoginRequest(AuthRequestBase):

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "usuario": "operador1",
                "password": "Password123",
            }
        }
    )

    usuario: UsuarioLogin = Field(
        description=(
            "Nombre de usuario o email registrado "
            "en el sistema."
        ),
        examples=["operador1"],
    )

    password: PasswordAuth = Field(
        description="Contraseña del usuario.",
    )


# ==========================================
# REQUEST - CAMBIO DE CONTRASEÑA
# ==========================================

class ChangePasswordRequest(AuthRequestBase):

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "current_password": "PasswordActual123",
                "new_password": "PasswordNueva456",
            }
        }
    )

    current_password: PasswordAuth = Field(
        description="Contraseña actual del usuario.",
    )

    new_password: PasswordAuth = Field(
        description="Nueva contraseña del usuario.",
    )

    @model_validator(mode="after")
    def validar_passwords(self) -> Self:

        current_password = (
            self.current_password.get_secret_value()
        )

        new_password = (
            self.new_password.get_secret_value()
        )

        if current_password == new_password:

            raise PydanticCustomError(
                "passwords_must_be_different",
                "La nueva contraseña debe ser diferente "
                "de la contraseña actual.",
            )

        return self


# ==========================================
# RESPONSE - USUARIO AUTENTICADO
# ==========================================

class UsuarioAuthResponse(BaseModel):

    id: int = Field(
        description="Identificador del usuario.",
        examples=[1],
    )

    username: str = Field(
        description="Nombre de usuario.",
        examples=["operador1"],
    )

    nombre: str | None = Field(
        description="Nombre completo del usuario.",
        examples=["Operador de Auditoría"],
    )

    email: str = Field(
        description="Correo electrónico del usuario.",
        examples=["operador@ejemplo.com"],
    )

    rol: str = Field(
        description="Rol asignado al usuario.",
        examples=["operador"],
    )


# ==========================================
# RESPONSE - LOGIN Y REFRESH
# ==========================================

class TokenResponse(BaseModel):

    access_token: str = Field(
        description=(
            "Token JWT utilizado para autenticar "
            "las solicitudes al sistema."
        ),
    )

    token_type: Literal["bearer"] = Field(
        default="bearer",
        description="Tipo de autenticación.",
    )

    session_expires_at: datetime = Field(
        description=(
            "Fecha y hora de expiración absoluta "
            "de la sesión."
        ),
        examples=["2026-11-26T03:00:00Z"],
    )

    usuario: UsuarioAuthResponse = Field(
        description="Datos públicos del usuario autenticado.",
    )


# ==========================================
# RESPONSE - LOGOUT
# ==========================================

class LogoutResponse(BaseModel):

    message: str = Field(
        description="Resultado del cierre de sesión.",
        examples=["Sesión cerrada correctamente"],
    )


# ==========================================
# RESPONSE - CAMBIO DE CONTRASEÑA
# ==========================================

class ChangePasswordResponse(BaseModel):

    message: str = Field(
        description="Resultado del cambio de contraseña.",
        examples=[
            "Contraseña actualizada correctamente."
        ],
    )

    requires_login: Literal[True] = Field(
        default=True,
        description=(
            "Indica que el usuario debe iniciar sesión "
            "nuevamente debido a la revocación de sus sesiones."
        ),
    )