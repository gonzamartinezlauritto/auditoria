import hashlib
import secrets

from app.config import REFRESH_TOKEN_BYTES


def generate_refresh_token() -> str:
    """
    Genera un refresh token aleatorio utilizando
    un generador criptográficamente seguro.
    """
    return secrets.token_urlsafe(REFRESH_TOKEN_BYTES)


def hash_refresh_token(token: str) -> str:
    """
    Calcula el hash SHA-256 de un refresh token.

    El resultado es una cadena hexadecimal de
    64 caracteres que se almacena en PostgreSQL.
    """
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()