from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from app.exceptions.security_exceptions import (
    PermisoDenegadoError,
    TokenInvalidoError,
    TokenRequeridoError,
)

from app.schemas.user_schema import CurrentUser
from app.security.jwt import decode_access_token
from app.services.auth_service import obtener_usuario_autenticado


# ==========================================
# ESQUEMA DE AUTENTICACIÓN
# ==========================================

bearer_scheme = HTTPBearer(
    auto_error=False,
)


# ==========================================
# CONTEXTO DE AUTENTICACIÓN
# ==========================================

@dataclass(frozen=True, slots=True)
class AuthContext:
    """
    Contexto interno de autenticación.

    Contiene los datos del usuario autenticado
    y el identificador de su sesión.
    """

    usuario: CurrentUser
    session_id: UUID


# ==========================================
# VALIDACIÓN DE USUARIO Y SESIÓN
# ==========================================

def get_auth_context(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> AuthContext:

    if credentials is None:
        raise TokenRequeridoError()

    if credentials.scheme.lower() != "bearer":
        raise TokenInvalidoError(
            "El esquema de autenticación debe ser Bearer"
        )

    # Validar y decodificar el Access Token.
    payload = decode_access_token(
        credentials.credentials,
    )

    usuario_id = payload["user_id"]
    session_id = UUID(payload["sid"])

    # Verificar usuario y sesión en PostgreSQL.
    usuario = obtener_usuario_autenticado(
        usuario_id=usuario_id,
        session_id=session_id,
    )

    return AuthContext(
        usuario=CurrentUser(**usuario),
        session_id=session_id,
    )


# ==========================================
# USUARIO AUTENTICADO
# ==========================================

def get_current_user(
    contexto: Annotated[
        AuthContext,
        Depends(get_auth_context),
    ],
) -> CurrentUser:
    """
    Devuelve los datos del usuario autenticado.

    Mantiene la compatibilidad con los endpoints
    protegidos existentes.
    """

    return contexto.usuario


# ==========================================
# VALIDACIÓN DE ROLES
# ==========================================

def require_role(
    *roles: str,
) -> Callable[..., CurrentUser]:

    def dependency(
        usuario_actual: Annotated[
            CurrentUser,
            Depends(get_current_user),
        ],
    ) -> CurrentUser:

        if usuario_actual.rol not in roles:
            raise PermisoDenegadoError()

        return usuario_actual

    return dependency