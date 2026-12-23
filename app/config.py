import os
import re

from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# ==========================================
# ENTORNO
# ==========================================

APP_ENV = os.getenv(
    "APP_ENV", "development"
).strip().lower()

if APP_ENV not in (
    "development",
    "testing",
    "production",
):
    raise RuntimeError("APP_ENV inválido")

IS_PRODUCTION = APP_ENV == "production"


# ==========================================
# DIRECTORIOS
# ==========================================

UPLOADS_DIR = BASE_DIR / os.getenv(
    "UPLOADS_DIR", "uploads"
)

REPORTS_DIR = BASE_DIR / os.getenv(
    "REPORTS_DIR", "reports"
)

DATA_DIR = BASE_DIR / os.getenv(
    "DATA_DIR", "data"
)

for directory in (
    UPLOADS_DIR,
    REPORTS_DIR,
    DATA_DIR,
):
    directory.mkdir(
        parents=True,
        exist_ok=True,
    )


# ==========================================
# DATABASE
# ==========================================

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "sslmode": os.getenv("DB_SSLMODE", "prefer"),
    "connect_timeout": 10,
}

if not 1 <= DB_CONFIG["port"] <= 65535:
    raise RuntimeError("DB_PORT inválido")

if DB_CONFIG["sslmode"] not in (
    "disable",
    "allow",
    "prefer",
    "require",
    "verify-ca",
    "verify-full",
):
    raise RuntimeError("DB_SSLMODE inválido")

if IS_PRODUCTION:

    for variable in (
        "host",
        "dbname",
        "user",
        "password",
    ):
        if not DB_CONFIG[variable]:
            raise RuntimeError(
                f"Falta configuración de base de datos: {variable}"
            )

    if DB_CONFIG["sslmode"] != "verify-full":
        raise RuntimeError(
            "Producción requiere DB_SSLMODE=verify-full"
        )


# ==========================================
# JWT - ACCESS TOKEN
# ==========================================

JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY", ""
)

JWT_ALGORITHM = os.getenv(
    "JWT_ALGORITHM", "HS256"
).strip()

JWT_EXPIRE_MINUTES = int(
    os.getenv("JWT_EXPIRE_MINUTES", "15")
)

if len(JWT_SECRET_KEY.encode("utf-8")) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY debe contener al menos 32 bytes"
    )

if JWT_SECRET_KEY.strip().lower() in (
    "changeme",
    "secret",
    "password",
    "your-secret-key",
):
    raise RuntimeError(
        "JWT_SECRET_KEY contiene un valor inseguro"
    )

if JWT_ALGORITHM != "HS256":
    raise RuntimeError(
        "JWT_ALGORITHM debe ser HS256"
    )

if not 1 <= JWT_EXPIRE_MINUTES <= 1440:
    raise RuntimeError(
        "JWT_EXPIRE_MINUTES inválido"
    )

if IS_PRODUCTION and JWT_EXPIRE_MINUTES > 30:
    raise RuntimeError(
        "En producción el access token no debe "
        "superar los 30 minutos"
    )


# ==========================================
# REFRESH TOKEN
# ==========================================

REFRESH_TOKEN_EXPIRE_HOURS = int(
    os.getenv("REFRESH_TOKEN_EXPIRE_HOURS", "14")
)

REFRESH_TOKEN_BYTES = int(
    os.getenv("REFRESH_TOKEN_BYTES", "32")
)

if not 1 <= REFRESH_TOKEN_EXPIRE_HOURS <= 168:
    raise RuntimeError(
        "REFRESH_TOKEN_EXPIRE_HOURS inválido"
    )

if not 32 <= REFRESH_TOKEN_BYTES <= 128:
    raise RuntimeError(
        "REFRESH_TOKEN_BYTES inválido"
    )

if JWT_EXPIRE_MINUTES > (
    REFRESH_TOKEN_EXPIRE_HOURS * 60
):
    raise RuntimeError(
        "El access token no puede durar más "
        "que la sesión"
    )


# ==========================================
# AUTH COOKIES
# ==========================================

AUTH_COOKIE_NAME = os.getenv(
    "AUTH_COOKIE_NAME", "refresh_token"
).strip()

AUTH_COOKIE_SECURE_VALUE = os.getenv(
    "AUTH_COOKIE_SECURE",
    "true" if IS_PRODUCTION else "false",
).strip().lower()

AUTH_COOKIE_SECURE = (
    AUTH_COOKIE_SECURE_VALUE == "true"
)

AUTH_COOKIE_SAMESITE = os.getenv(
    "AUTH_COOKIE_SAMESITE", "lax"
).strip().lower()

if not re.fullmatch(
    r"[A-Za-z0-9_-]{1,64}",
    AUTH_COOKIE_NAME,
):
    raise RuntimeError(
        "AUTH_COOKIE_NAME inválido"
    )

if AUTH_COOKIE_SECURE_VALUE not in (
    "true",
    "false",
):
    raise RuntimeError(
        "AUTH_COOKIE_SECURE debe ser true o false"
    )

if AUTH_COOKIE_SAMESITE not in (
    "lax",
    "strict",
    "none",
):
    raise RuntimeError(
        "AUTH_COOKIE_SAMESITE inválido"
    )

if (
    AUTH_COOKIE_SAMESITE == "none"
    and not AUTH_COOKIE_SECURE
):
    raise RuntimeError(
        "SameSite=None requiere cookies seguras"
    )

if IS_PRODUCTION and not AUTH_COOKIE_SECURE:
    raise RuntimeError(
        "Producción requiere AUTH_COOKIE_SECURE=true"
    )


# ==========================================
# CORS
# ==========================================

CORS_ORIGINS = list(
    dict.fromkeys(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "" if IS_PRODUCTION else (
                "http://localhost:3000,"
                "http://localhost:4200,"
                "http://localhost:5173"
            ),
        ).split(",")
        if origin.strip()
    )
)

if not CORS_ORIGINS:
    raise RuntimeError(
        "CORS_ORIGINS no puede estar vacío"
    )

for origin in CORS_ORIGINS:

    try:
        parsed = urlsplit(origin)

        # Fuerza la validación del puerto.
        parsed.port

        if (
            origin == "*"
            or any(c.isspace() for c in origin)
            or parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path
            or parsed.query
            or parsed.fragment
            or origin != f"{parsed.scheme}://{parsed.netloc}"
        ):
            raise ValueError()

        if IS_PRODUCTION:

            if parsed.scheme != "https":
                raise ValueError()

            if parsed.hostname.lower() in (
                "localhost",
                "127.0.0.1",
                "::1",
            ):
                raise ValueError()

    except ValueError:
        raise RuntimeError(
            "CORS_ORIGINS contiene un origen inválido"
        ) from None


# ==========================================
# RATE LIMITING
# ==========================================

AUTH_RATE_LIMIT_WINDOW_SECONDS = int(
    os.getenv(
        "AUTH_RATE_LIMIT_WINDOW_SECONDS", "900"
    )
)

AUTH_RATE_LIMIT_IP_ATTEMPTS = int(
    os.getenv(
        "AUTH_RATE_LIMIT_IP_ATTEMPTS", "30"
    )
)

AUTH_RATE_LIMIT_USER_ATTEMPTS = int(
    os.getenv(
        "AUTH_RATE_LIMIT_USER_ATTEMPTS", "5"
    )
)

if not 1 <= AUTH_RATE_LIMIT_WINDOW_SECONDS <= 86400:
    raise RuntimeError(
        "AUTH_RATE_LIMIT_WINDOW_SECONDS inválido"
    )

if not 1 <= AUTH_RATE_LIMIT_IP_ATTEMPTS <= 100000:
    raise RuntimeError(
        "AUTH_RATE_LIMIT_IP_ATTEMPTS inválido"
    )

if not (
    1 <= AUTH_RATE_LIMIT_USER_ATTEMPTS
    <= AUTH_RATE_LIMIT_IP_ATTEMPTS
):
    raise RuntimeError(
        "AUTH_RATE_LIMIT_USER_ATTEMPTS inválido"
    )


# ==========================================
# CONCURRENCIA CRIPTOGRÁFICA
# ==========================================

AUTH_CRYPTO_MAX_CONCURRENT = int(
    os.getenv("AUTH_CRYPTO_MAX_CONCURRENT", "2")
)

AUTH_CRYPTO_WAIT_SECONDS = int(
    os.getenv("AUTH_CRYPTO_WAIT_SECONDS", "3")
)

if not 1 <= AUTH_CRYPTO_MAX_CONCURRENT <= 16:
    raise RuntimeError(
        "AUTH_CRYPTO_MAX_CONCURRENT inválido"
    )

if not 1 <= AUTH_CRYPTO_WAIT_SECONDS <= 30:
    raise RuntimeError(
        "AUTH_CRYPTO_WAIT_SECONDS inválido"
    )


# ==========================================
# BOOTSTRAP
# ==========================================

INITIAL_ADMIN_ENABLED_VALUE = os.getenv(
    "INITIAL_ADMIN_ENABLED", "false"
).strip().lower()

if INITIAL_ADMIN_ENABLED_VALUE not in (
    "true",
    "false",
):
    raise RuntimeError(
        "INITIAL_ADMIN_ENABLED debe ser true o false"
    )

INITIAL_ADMIN_ENABLED = (
    INITIAL_ADMIN_ENABLED_VALUE == "true"
)

# ==========================================
# CONSULTA DE CUPONES
# ==========================================

try:
    MAX_CUPONES_SIN_PAGINACION = int(
        os.getenv(
            "MAX_CUPONES_SIN_PAGINACION", "10000"
        )
    )

except ValueError:
    raise RuntimeError(
        "MAX_CUPONES_SIN_PAGINACION debe ser un entero"
    ) from None

if MAX_CUPONES_SIN_PAGINACION <= 0:
    raise RuntimeError(
        "MAX_CUPONES_SIN_PAGINACION debe ser mayor a cero"
    )