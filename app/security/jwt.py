
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from jose import JWTError, jwt

from app.config import (
    JWT_ALGORITHM,
    JWT_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
)

from app.exceptions.security_exceptions import (
    TokenInvalidoError,
)


# ==========================================
# CONFIGURACIÓN
# ==========================================

if not JWT_SECRET_KEY:

    raise RuntimeError(
        "Falta configurar JWT_SECRET_KEY en el archivo .env"
    )


ACCESS_TOKEN_TYPE = "access"

MAX_ACCESS_TOKEN_LENGTH = 4096

VALID_TOKEN_ROLES = frozenset({
    "admin",
    "operador",
    "consulta",
})


# ==========================================
# GENERACIÓN DE ACCESS TOKEN
# ==========================================

def create_access_token(
    data: dict[str, Any],
    session_id: UUID,
    session_expires_at: datetime,
) -> str:
    """
    Genera un access token asociado a una sesión.

    La expiración del token nunca supera
    la fecha de expiración de la sesión.
    """

    now = datetime.now(timezone.utc)

    # ======================================
    # VALIDACIÓN DE LA SESIÓN
    # ======================================

    if not isinstance(session_id, UUID):

        raise ValueError(
            "El identificador de sesión debe ser un UUID"
        )

    if session_expires_at.utcoffset() is None:

        raise ValueError(
            "La expiración de la sesión debe incluir zona horaria"
        )

    # ======================================
    # EXPIRACIÓN DEL TOKEN
    # ======================================

    expiration = min(
        now + timedelta(
            minutes=JWT_EXPIRE_MINUTES
        ),
        session_expires_at,
    )

    issued_at = int(now.timestamp())

    expires_at = int(
        expiration.timestamp()
    )

    if expires_at <= issued_at:

        raise TokenInvalidoError(
            "La sesión ha expirado"
        )

    # ======================================
    # CONSTRUCCIÓN DE CLAIMS
    # ======================================

    payload = {
        "sub": data.get("sub"),
        "user_id": data.get("user_id"),
        "rol": data.get("rol"),
        "sid": str(session_id),
        "jti": str(uuid4()),
        "iat": issued_at,
        "exp": expires_at,
        "type": ACCESS_TOKEN_TYPE,
    }

    # Validar antes de firmar el token.

    validate_access_token_claims(
        payload
    )

    # ======================================
    # FIRMA CRIPTOGRÁFICA
    # ======================================

    token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    if len(token) > MAX_ACCESS_TOKEN_LENGTH:

        raise ValueError(
            "El access token supera la longitud permitida"
        )

    return token


# ==========================================
# DECODIFICACIÓN DE ACCESS TOKEN
# ==========================================

def decode_access_token(
    token: str,
) -> dict[str, Any]:
    """
    Decodifica y valida un access token.

    Verifica la firma, expiración y estructura
    de los claims obligatorios.
    """

    # ======================================
    # VALIDACIÓN INICIAL
    # ======================================

    if not isinstance(token, str):

        raise TokenInvalidoError()

    if not token or not token.strip():

        raise TokenInvalidoError()

    if len(token) > MAX_ACCESS_TOKEN_LENGTH:

        raise TokenInvalidoError()

    # Un JWT firmado mediante JWS compacto
    # debe contener tres segmentos.

    segmentos = token.split(".")

    if (
        len(segmentos) != 3
        or not all(segmentos)
    ):

        raise TokenInvalidoError()

    # ======================================
    # DECODIFICACIÓN Y VALIDACIÓN
    # ======================================

    try:

        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={
                "require_exp": True,
                "require_iat": True,
                "require_sub": True,
                "require_jti": True,
            },
        )

        validate_access_token_claims(
            payload
        )

        return payload

    except (
        JWTError,
        TypeError,
        ValueError,
        OverflowError,
    ) as error:

        raise TokenInvalidoError() from error


# ==========================================
# VALIDACIÓN DE CLAIMS
# ==========================================

def validate_access_token_claims(
    payload: dict[str, Any],
) -> None:
    """
    Valida los claims específicos del sistema
    de autenticación.
    """

    if not isinstance(payload, dict):

        raise TokenInvalidoError()

    # ======================================
    # TIPO DE TOKEN
    # ======================================

    if payload.get("type") != ACCESS_TOKEN_TYPE:

        raise TokenInvalidoError()

    # ======================================
    # IDENTIFICADOR DEL USUARIO
    # ======================================

    subject = payload.get("sub")

    if (
        not isinstance(subject, str)
        or not subject.strip()
        or len(subject) > 100
    ):

        raise TokenInvalidoError()

    usuario_id = payload.get("user_id")

    if (
        type(usuario_id) is not int
        or usuario_id <= 0
    ):

        raise TokenInvalidoError()

    # ======================================
    # ROL DEL USUARIO
    # ======================================

    rol = payload.get("rol")

    if (
        not isinstance(rol, str)
        or rol not in VALID_TOKEN_ROLES
    ):

        raise TokenInvalidoError()

    # ======================================
    # IDENTIFICADORES UUID
    # ======================================

    session_id = payload.get("sid")

    token_id = payload.get("jti")

    if (
        not isinstance(session_id, str)
        or not isinstance(token_id, str)
    ):

        raise TokenInvalidoError()

    try:

        UUID(session_id)

        UUID(token_id)

    except ValueError as error:

        raise TokenInvalidoError() from error

    # ======================================
    # VALIDACIÓN TEMPORAL
    # ======================================

    issued_at = payload.get("iat")

    expires_at = payload.get("exp")

    if (
        type(issued_at) is not int
        or type(expires_at) is not int
    ):

        raise TokenInvalidoError()

    now = int(
        datetime.now(
            timezone.utc
        ).timestamp()
    )

    if (
        issued_at <= 0
        or issued_at > now
        or expires_at <= issued_at
        or expires_at <= now
    ):

        raise TokenInvalidoError()
