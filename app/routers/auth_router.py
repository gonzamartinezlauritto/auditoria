from datetime import datetime, timezone
from typing import Annotated, Any
from app.services.rate_limit_service import (
    verificar_limite_login,
)

from fastapi import (
    APIRouter,
    Depends,
    Request,
    Response,
)

from app.config import (
    AUTH_COOKIE_NAME,
    AUTH_COOKIE_SECURE,
    AUTH_COOKIE_SAMESITE,
    CORS_ORIGINS,
)

from app.docs.auth_docs import (
    LOGIN_DOCS,
    REFRESH_DOCS,
    LOGOUT_DOCS,
    CHANGE_PASSWORD_DOCS,
)

from app.exceptions.security_exceptions import (
    PermisoDenegadoError,
    RefreshTokenInvalidoError,
)

from app.schemas.auth_schema import (
    LoginRequest,
    TokenResponse,
    LogoutResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
)

from app.security.dependencies import (
    AuthContext,
    get_auth_context,
)

from app.services.auth_service import (
    login,
    refresh,
    logout,
    change_password,
)


# ==========================================
# CONFIGURACIÓN DEL ROUTER
# ==========================================

router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)

AUTH_COOKIE_PATH = "/auth"


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def _validar_origen(
    request: Request,
) -> None:

    origin = request.headers.get("origin")

    if origin is not None and origin not in CORS_ORIGINS:
        raise PermisoDenegadoError(
            "Origen de la solicitud no autorizado"
        )

    if request.headers.get("sec-fetch-site") == "cross-site":
        if origin is None or origin not in CORS_ORIGINS:
            raise PermisoDenegadoError(
                "Origen de la solicitud no autorizado"
            )


def _configurar_cookie_refresh(
    response: Response,
    refresh_token: str,
    session_expires_at: datetime,
) -> None:

    ahora = datetime.now(timezone.utc)

    max_age = max(
        0,
        int(
            (
                session_expires_at - ahora
            ).total_seconds()
        ),
    )

    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age,
        expires=session_expires_at.astimezone(
            timezone.utc
        ),
        path=AUTH_COOKIE_PATH,
        secure=AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=AUTH_COOKIE_SAMESITE,
    )


def _eliminar_cookie_refresh(
    response: Response,
) -> None:

    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path=AUTH_COOKIE_PATH,
        secure=AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=AUTH_COOKIE_SAMESITE,
    )


def _configurar_headers_seguridad(
    response: Response,
) -> None:

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _construir_respuesta_tokens(
    response: Response,
    tokens: dict[str, Any],
) -> TokenResponse:

    _configurar_cookie_refresh(
        response=response,
        refresh_token=tokens["refresh_token"],
        session_expires_at=tokens["session_expires_at"],
    )

    _configurar_headers_seguridad(response)

    return TokenResponse(
        access_token=tokens["access_token"],
        token_type=tokens["token_type"],
        session_expires_at=tokens["session_expires_at"],
        usuario=tokens["usuario"],
    )


# ==========================================
# LOGIN
# ==========================================

@router.post(
    "/login",
    **LOGIN_DOCS,
)
def login_usuario(
    data: LoginRequest,
    request: Request,
    response: Response,
) -> TokenResponse:

    _validar_origen(request)

    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    verificar_limite_login(
        client_ip=client_ip,
        usuario=data.usuario,
    )

    tokens = login(
        usuario=data.usuario,
        password=data.password.get_secret_value(),
    )

    return _construir_respuesta_tokens(
        response=response,
        tokens=tokens,
    )

# ==========================================
# REFRESH
# ==========================================

@router.post(
    "/refresh",
    **REFRESH_DOCS,
)
def refresh_usuario(
    request: Request,
    response: Response,
) -> TokenResponse:

    _validar_origen(request)

    refresh_token = request.cookies.get(
        AUTH_COOKIE_NAME
    )

    if not refresh_token:
        raise RefreshTokenInvalidoError()

    tokens = refresh(
        refresh_token=refresh_token,
    )

    return _construir_respuesta_tokens(
        response=response,
        tokens=tokens,
    )


# ==========================================
# LOGOUT
# ==========================================

@router.post(
    "/logout",
    **LOGOUT_DOCS,
)
def logout_usuario(
    request: Request,
    response: Response,
) -> LogoutResponse:

    _validar_origen(request)

    refresh_token = request.cookies.get(
        AUTH_COOKIE_NAME
    )

    resultado = logout(
        refresh_token=refresh_token,
    )

    _eliminar_cookie_refresh(response)

    _configurar_headers_seguridad(response)

    return LogoutResponse(
        **resultado
    )


# ==========================================
# CHANGE PASSWORD
# ==========================================

@router.patch(
    "/change-password",
    **CHANGE_PASSWORD_DOCS,
)
def cambiar_password_usuario(
    data: ChangePasswordRequest,
    request: Request,
    response: Response,
    contexto: Annotated[
        AuthContext,
        Depends(get_auth_context),
    ],
) -> ChangePasswordResponse:

    _validar_origen(request)

    resultado = change_password(
        usuario_id=contexto.usuario.id,
        session_id=contexto.session_id,
        current_password=(
            data.current_password.get_secret_value()
        ),
        new_password=(
            data.new_password.get_secret_value()
        ),
    )

    _eliminar_cookie_refresh(response)

    _configurar_headers_seguridad(response)

    return ChangePasswordResponse(
        **resultado
    )