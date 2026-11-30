from typing import Any

from psycopg2.extensions import connection

from app.repositories.base_repository import get_dict_cursor


# ==========================================
# CONSTANTES
# ==========================================

# Identificador reservado para las operaciones
# que afectan a los administradores activos.
ADMIN_USERS_LOCK_KEY = 810001


# ==========================================
# COLUMNAS
# ==========================================

USER_PUBLIC_COLUMNS = """
    id,
    username,
    nombre,
    email,
    rol,
    activo,
    created_at,
    updated_at
"""


USER_AUTH_COLUMNS = f"""
    {USER_PUBLIC_COLUMNS},
    password_hash
"""


# ==========================================
# SQL - CREACIÓN
# ==========================================

INSERT_USUARIO_SQL = f"""
    INSERT INTO usuarios (
        username,
        nombre,
        email,
        password_hash,
        rol,
        activo
    )
    VALUES (%s, %s, %s, %s, %s, TRUE)
    RETURNING {USER_PUBLIC_COLUMNS}
"""


# ==========================================
# SQL - CONSULTAS
# ==========================================

FIND_BY_ID_SQL = f"""
    SELECT {USER_PUBLIC_COLUMNS}
    FROM usuarios
    WHERE id = %s
"""


FIND_BY_USERNAME_SQL = f"""
    SELECT {USER_AUTH_COLUMNS}
    FROM usuarios
    WHERE username = %s
"""


FIND_BY_EMAIL_SQL = f"""
    SELECT {USER_AUTH_COLUMNS}
    FROM usuarios
    WHERE email = %s
"""


FIND_BY_USERNAME_OR_EMAIL_SQL = f"""
    SELECT {USER_AUTH_COLUMNS}
    FROM usuarios
    WHERE username = %s
       OR email = %s
"""


FIND_ALL_SQL = f"""
    SELECT {USER_PUBLIC_COLUMNS}
    FROM usuarios
    ORDER BY id
"""


COUNT_ACTIVE_ADMINS_SQL = """
    SELECT COUNT(*) AS total
    FROM usuarios
    WHERE rol = %s
      AND activo IS TRUE
"""


# ==========================================
# SQL - BLOQUEOS
# ==========================================

LOCK_ADMIN_USERS_SQL = """
    SELECT pg_advisory_xact_lock(%s::bigint)
"""


FIND_BY_ID_FOR_UPDATE_SQL = f"""
    SELECT {USER_PUBLIC_COLUMNS}
    FROM usuarios
    WHERE id = %s
    FOR UPDATE
"""


FIND_AUTH_BY_ID_FOR_UPDATE_SQL = f"""
    SELECT {USER_AUTH_COLUMNS}
    FROM usuarios
    WHERE id = %s
    FOR UPDATE
"""


FIND_BY_USERNAME_OR_EMAIL_FOR_UPDATE_SQL = f"""
    SELECT {USER_AUTH_COLUMNS}
    FROM usuarios
    WHERE username = %s
       OR email = %s
    ORDER BY id
    FOR UPDATE
"""


# ==========================================
# SQL - ACTUALIZACIONES
# ==========================================

UPDATE_USUARIO_SQL = f"""
    UPDATE usuarios
    SET
        username = %s,
        nombre = %s,
        email = %s,
        rol = %s,
        updated_at = clock_timestamp()
    WHERE id = %s
    RETURNING {USER_PUBLIC_COLUMNS}
"""


UPDATE_PASSWORD_SQL = """
    UPDATE usuarios
    SET
        password_hash = %s,
        updated_at = clock_timestamp()
    WHERE id = %s
    RETURNING id
"""


UPDATE_ESTADO_SQL = f"""
    UPDATE usuarios
    SET
        activo = %s,
        updated_at = clock_timestamp()
    WHERE id = %s
    RETURNING {USER_PUBLIC_COLUMNS}
"""


# ==========================================
# SQL - ELIMINACIÓN
# ==========================================

DELETE_USUARIO_SQL = """
    DELETE FROM usuarios
    WHERE id = %s
    RETURNING id
"""


# ==========================================
# REPOSITORY - CREACIÓN
# ==========================================

def insert_usuario(
    conn: connection,
    username: str,
    nombre: str,
    email: str,
    password_hash: str,
    rol: str,
) -> dict[str, Any]:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            INSERT_USUARIO_SQL,
            (
                username,
                nombre,
                email,
                password_hash,
                rol,
            ),
        )

        return cur.fetchone()


# ==========================================
# REPOSITORY - CONSULTAS
# ==========================================

def find_by_id(
    conn: connection,
    usuario_id: int,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_BY_ID_SQL,
            (usuario_id,),
        )

        return cur.fetchone()


def find_by_username(
    conn: connection,
    username: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_BY_USERNAME_SQL,
            (username,),
        )

        return cur.fetchone()


def find_by_email(
    conn: connection,
    email: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_BY_EMAIL_SQL,
            (email,),
        )

        return cur.fetchone()


def find_by_username_or_email(
    conn: connection,
    usuario: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_BY_USERNAME_OR_EMAIL_SQL,
            (
                usuario,
                usuario,
            ),
        )

        usuarios = cur.fetchmany(2)

        if len(usuarios) != 1:
            return None

        return usuarios[0]


def find_all(
    conn: connection,
) -> list[dict[str, Any]]:

    with get_dict_cursor(conn) as cur:
        cur.execute(FIND_ALL_SQL)

        return cur.fetchall()


def count_active_admins(
    conn: connection,
) -> int:
    """
    Obtiene la cantidad de administradores activos.

    Para validar la protección del último administrador,
    debe ejecutarse después de adquirir el bloqueo
    transaccional mediante lock_admin_users().
    """

    with get_dict_cursor(conn) as cur:
        cur.execute(
            COUNT_ACTIVE_ADMINS_SQL,
            ("admin",),
        )

        resultado = cur.fetchone()

        return int(resultado["total"])


# ==========================================
# REPOSITORY - BLOQUEOS
# ==========================================

def lock_admin_users(
    conn: connection,
) -> None:
    """
    Adquiere un bloqueo transaccional de PostgreSQL
    para coordinar las operaciones que puedan afectar
    la cantidad de administradores activos.

    El bloqueo debe adquirirse antes de bloquear
    registros individuales de usuarios.

    Se libera automáticamente al ejecutar
    COMMIT o ROLLBACK.

    Debe utilizarse dentro de una transacción
    con autocommit desactivado.
    """

    if conn.autocommit:
        raise RuntimeError(
            "El bloqueo de administradores requiere "
            "una transacción activa."
        )

    with get_dict_cursor(conn) as cur:
        cur.execute(
            LOCK_ADMIN_USERS_SQL,
            (ADMIN_USERS_LOCK_KEY,),
        )


def find_by_id_for_update(
    conn: connection,
    usuario_id: int,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_BY_ID_FOR_UPDATE_SQL,
            (usuario_id,),
        )

        return cur.fetchone()


def find_auth_by_id_for_update(
    conn: connection,
    usuario_id: int,
) -> dict[str, Any] | None:
    """
    Obtiene los datos de autenticación del usuario,
    incluyendo el hash de su contraseña, y bloquea
    el registro durante la transacción.

    Uso exclusivo para operaciones de autenticación
    que requieren verificar las credenciales actuales.
    """

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_AUTH_BY_ID_FOR_UPDATE_SQL,
            (usuario_id,),
        )

        return cur.fetchone()


def find_by_username_or_email_for_update(
    conn: connection,
    usuario: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_BY_USERNAME_OR_EMAIL_FOR_UPDATE_SQL,
            (
                usuario,
                usuario,
            ),
        )

        usuarios = cur.fetchmany(2)

        if len(usuarios) != 1:
            return None

        return usuarios[0]


# ==========================================
# REPOSITORY - ACTUALIZACIONES
# ==========================================

def update_usuario(
    conn: connection,
    usuario_id: int,
    username: str,
    nombre: str,
    email: str,
    rol: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            UPDATE_USUARIO_SQL,
            (
                username,
                nombre,
                email,
                rol,
                usuario_id,
            ),
        )

        return cur.fetchone()


def update_password(
    conn: connection,
    usuario_id: int,
    password_hash: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            UPDATE_PASSWORD_SQL,
            (
                password_hash,
                usuario_id,
            ),
        )

        return cur.fetchone()


def update_estado(
    conn: connection,
    usuario_id: int,
    activo: bool,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            UPDATE_ESTADO_SQL,
            (
                activo,
                usuario_id,
            ),
        )

        return cur.fetchone()


# ==========================================
# REPOSITORY - ELIMINACIÓN
# ==========================================

def delete_usuario(
    conn: connection,
    usuario_id: int,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            DELETE_USUARIO_SQL,
            (usuario_id,),
        )

        return cur.fetchone()