import hashlib
import hmac

from ipaddress import IPv6Address, ip_address

from fastapi import HTTPException

from app.config import (
    AUTH_RATE_LIMIT_WINDOW_SECONDS,
    AUTH_RATE_LIMIT_IP_ATTEMPTS,
    AUTH_RATE_LIMIT_USER_ATTEMPTS,
    JWT_SECRET_KEY,
)

from app.core.transaction import transaction
from app.repositories import rate_limit_repository


def _normalizar_ip(client_ip: str) -> str:

    try:
        address = ip_address(client_ip)

        if isinstance(address, IPv6Address):
            if address.ipv4_mapped is not None:
                return str(address.ipv4_mapped)

        return str(address)

    except ValueError:
        return "unknown"


def _generar_identificador(
    scope: str,
    value: str,
) -> str:

    message = f"auth-rate-limit:{scope}:{value}"

    return hmac.new(
        JWT_SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verificar_limite_login(
    client_ip: str,
    usuario: str,
) -> None:

    ip_normalizada = _normalizar_ip(client_ip)

    usuario_normalizado = usuario.strip().casefold()

    ip_identifier = _generar_identificador(
        scope="ip",
        value=ip_normalizada,
    )

    user_identifier = _generar_identificador(
        scope="ip_user",
        value=f"{ip_normalizada}|{usuario_normalizado}",
    )

    retry_after = None

    with transaction() as conn:

        ip_attempts, ip_retry_after = (
            rate_limit_repository.register_attempt(
                conn=conn,
                scope="ip",
                identifier=ip_identifier,
                window_seconds=AUTH_RATE_LIMIT_WINDOW_SECONDS,
                max_attempts=AUTH_RATE_LIMIT_IP_ATTEMPTS,
            )
        )

        if ip_attempts > AUTH_RATE_LIMIT_IP_ATTEMPTS:

            retry_after = ip_retry_after

        else:

            user_attempts, user_retry_after = (
                rate_limit_repository.register_attempt(
                    conn=conn,
                    scope="ip_user",
                    identifier=user_identifier,
                    window_seconds=AUTH_RATE_LIMIT_WINDOW_SECONDS,
                    max_attempts=AUTH_RATE_LIMIT_USER_ATTEMPTS,
                )
            )

            if user_attempts > AUTH_RATE_LIMIT_USER_ATTEMPTS:

                retry_after = user_retry_after

    if retry_after is not None:

        raise HTTPException(
            status_code=429,
            detail="Demasiados intentos de autenticación",
            headers={
                "Retry-After": str(retry_after),
            },
        )


def limpiar_limites_expirados() -> int:

    with transaction() as conn:

        return rate_limit_repository.delete_expired_limits(
            conn=conn,
        )