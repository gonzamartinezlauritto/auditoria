import base64
import binascii
import re

from contextlib import contextmanager
from threading import BoundedSemaphore
from typing import Iterator

from argon2 import Type, extract_parameters
from argon2.exceptions import InvalidHashError

from fastapi import HTTPException

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher

from app.config import (
    AUTH_CRYPTO_MAX_CONCURRENT,
    AUTH_CRYPTO_WAIT_SECONDS,
)

from app.core.logger import logger

from app.security.password_policy import (
    is_valid_password,
)


# ==========================================
# CONFIGURACIÓN ARGON2ID
# ==========================================

ARGON2_MEMORY_COST = 65536
ARGON2_TIME_COST = 3
ARGON2_PARALLELISM = 4
ARGON2_SALT_LENGTH = 16
ARGON2_HASH_LENGTH = 32
ARGON2_VERSION = 19


# ==========================================
# LÍMITES DE VERIFICACIÓN
# ==========================================

MAX_ENCODED_HASH_LENGTH = 512

MIN_ARGON2_MEMORY_COST = 19456
MAX_ARGON2_MEMORY_COST = 131072

MIN_ARGON2_TIME_COST = 2
MAX_ARGON2_TIME_COST = 5

MIN_ARGON2_PARALLELISM = 1
MAX_ARGON2_PARALLELISM = 8

MIN_ARGON2_SALT_LENGTH = 16
MAX_ARGON2_SALT_LENGTH = 32

MIN_ARGON2_HASH_LENGTH = 32
MAX_ARGON2_HASH_LENGTH = 64


# ==========================================
# FORMATO PHC ARGON2ID
# ==========================================

ARGON2_PATTERN = re.compile(
    r"\$argon2id"
    r"\$v=[0-9]+"
    r"\$m=[0-9]+,t=[0-9]+,p=[0-9]+"
    r"\$([A-Za-z0-9+/]+)"
    r"\$([A-Za-z0-9+/]+)",
    flags=re.ASCII,
)


# ==========================================
# CONTROL DE CONCURRENCIA
# ==========================================

_crypto_semaphore = BoundedSemaphore(
    AUTH_CRYPTO_MAX_CONCURRENT
)


@contextmanager
def _crypto_slot() -> Iterator[None]:

    acquired = _crypto_semaphore.acquire(
        timeout=AUTH_CRYPTO_WAIT_SECONDS
    )

    if not acquired:

        logger.warning(
            "Capacidad criptográfica temporalmente agotada"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Servicio de autenticación "
                "temporalmente ocupado"
            ),
            headers={
                "Retry-After": str(
                    AUTH_CRYPTO_WAIT_SECONDS
                ),
            },
        )

    try:

        yield

    finally:

        _crypto_semaphore.release()


# ==========================================
# INSTANCIA DE HASHING
# ==========================================

password_hash = PasswordHash(
    (
        Argon2Hasher(
            memory_cost=ARGON2_MEMORY_COST,
            time_cost=ARGON2_TIME_COST,
            parallelism=ARGON2_PARALLELISM,
            salt_len=ARGON2_SALT_LENGTH,
            hash_len=ARGON2_HASH_LENGTH,
            type=Type.ID,
        ),
    )
)


# ==========================================
# VALIDACIÓN BASE64
# ==========================================

def _validar_base64(value: str) -> bool:

    try:

        padding = "=" * (-len(value) % 4)

        decoded = base64.b64decode(
            value + padding,
            validate=True,
        )

        encoded = (
            base64.b64encode(decoded)
            .decode("ascii")
            .rstrip("=")
        )

        return encoded == value

    except (ValueError, binascii.Error):

        return False


# ==========================================
# VALIDACIÓN FORMATO PHC
# ==========================================

def _validar_formato_argon2(
    hashed_password: str,
) -> bool:

    match = ARGON2_PATTERN.fullmatch(
        hashed_password
    )

    if match is None:

        return False

    salt, digest = match.groups()

    return (
        _validar_base64(salt)
        and _validar_base64(digest)
    )


# ==========================================
# VALIDACIÓN DE PARÁMETROS ARGON2
# ==========================================

def _validar_parametros_argon2(
    hashed_password: str,
) -> bool:

    if not _validar_formato_argon2(
        hashed_password
    ):

        return False

    try:

        parametros = extract_parameters(
            hashed_password
        )

    except (
        InvalidHashError,
        ValueError,
        TypeError,
        KeyError,
        OverflowError,
    ) as error:

        logger.warning(
            "Parámetros Argon2 inválidos: tipo=%s",
            type(error).__name__,
        )

        return False

    if parametros.type != Type.ID:

        return False

    if parametros.version != ARGON2_VERSION:

        return False

    if not (
        MIN_ARGON2_MEMORY_COST
        <= parametros.memory_cost
        <= MAX_ARGON2_MEMORY_COST
    ):

        return False

    if not (
        MIN_ARGON2_TIME_COST
        <= parametros.time_cost
        <= MAX_ARGON2_TIME_COST
    ):

        return False

    if not (
        MIN_ARGON2_PARALLELISM
        <= parametros.parallelism
        <= MAX_ARGON2_PARALLELISM
    ):

        return False

    if not (
        MIN_ARGON2_SALT_LENGTH
        <= parametros.salt_len
        <= MAX_ARGON2_SALT_LENGTH
    ):

        return False

    if not (
        MIN_ARGON2_HASH_LENGTH
        <= parametros.hash_len
        <= MAX_ARGON2_HASH_LENGTH
    ):

        return False

    if (
        parametros.memory_cost
        < 8 * parametros.parallelism
    ):

        return False

    return True


# ==========================================
# GENERACIÓN DE HASH
# ==========================================

def hash_password(password: str) -> str:

    if not is_valid_password(password):

        raise ValueError(
            "La contraseña no cumple los "
            "requisitos de longitud o formato"
        )

    with _crypto_slot():

        return password_hash.hash(password)


# ==========================================
# VERIFICACIÓN DE CONTRASEÑAS
# ==========================================

def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:

    if not is_valid_password(plain_password):

        return False

    if not isinstance(hashed_password, str):

        return False

    if not hashed_password:

        return False

    if len(hashed_password) > MAX_ENCODED_HASH_LENGTH:

        logger.warning(
            "Hash de contraseña supera "
            "la longitud permitida"
        )

        return False

    if not hashed_password.isascii():

        logger.warning(
            "Formato de hash de contraseña inválido"
        )

        return False

    if not hashed_password.startswith(
        "$argon2id$"
    ):

        logger.warning(
            "Algoritmo de contraseña no admitido"
        )

        return False

    if not _validar_parametros_argon2(
        hashed_password
    ):

        logger.warning(
            "Hash Argon2 fuera de los "
            "parámetros admitidos"
        )

        return False

    try:

        with _crypto_slot():

            return password_hash.verify(
                plain_password,
                hashed_password,
            )

    except (UnknownHashError, ValueError) as error:

        logger.warning(
            "Hash de contraseña inválido: tipo=%s",
            type(error).__name__,
        )

        return False