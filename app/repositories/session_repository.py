from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg2.extensions import connection

from app.repositories.base_repository import get_dict_cursor


# ==========================================
# SQL - SESIONES
# ==========================================

INSERT_SESSION_SQL = """
    INSERT INTO public.sesiones_usuario (
        id,
        usuario_id,
        expires_at
    )
    VALUES (%s, %s, %s)
    RETURNING
        id,
        usuario_id,
        created_at,
        expires_at,
        revoked_at,
        updated_at;
"""


FIND_SESSION_BY_ID_SQL = """
    SELECT
        id,
        usuario_id,
        created_at,
        expires_at,
        revoked_at,
        updated_at
    FROM public.sesiones_usuario
    WHERE id = %s;
"""


LOCK_SESSION_SQL = """
    SELECT
        id,
        usuario_id,
        created_at,
        expires_at,
        revoked_at,
        updated_at
    FROM public.sesiones_usuario
    WHERE id = %s
    FOR UPDATE;
"""


FIND_ACTIVE_SESSION_SQL = """
    SELECT
        id,
        usuario_id,
        created_at,
        expires_at,
        revoked_at,
        updated_at
    FROM public.sesiones_usuario
    WHERE id = %s
      AND usuario_id = %s
      AND revoked_at IS NULL
      AND expires_at > clock_timestamp();
"""


TOUCH_SESSION_SQL = """
    UPDATE public.sesiones_usuario
    SET updated_at = clock_timestamp()
    WHERE id = %s
      AND revoked_at IS NULL
      AND expires_at > clock_timestamp()
    RETURNING id;
"""


REVOKE_SESSION_SQL = """
    UPDATE public.sesiones_usuario
    SET
        revoked_at = clock_timestamp(),
        updated_at = clock_timestamp()
    WHERE id = %s
      AND revoked_at IS NULL
    RETURNING id;
"""


REVOKE_USER_SESSIONS_SQL = """
    UPDATE public.sesiones_usuario
    SET
        revoked_at = clock_timestamp(),
        updated_at = clock_timestamp()
    WHERE usuario_id = %s
      AND revoked_at IS NULL;
"""


# ==========================================
# SQL - REFRESH TOKENS
# ==========================================

INSERT_REFRESH_TOKEN_SQL = """
    INSERT INTO public.refresh_tokens (
        id,
        sesion_id,
        token_hash
    )
    VALUES (%s, %s, %s)
    RETURNING
        id,
        sesion_id,
        created_at,
        used_at;
"""


FIND_REFRESH_TOKEN_BY_HASH_SQL = """
    SELECT
        id,
        sesion_id,
        created_at,
        used_at
    FROM public.refresh_tokens
    WHERE token_hash = %s;
"""


CONSUME_REFRESH_TOKEN_SQL = """
    UPDATE public.refresh_tokens
    SET used_at = clock_timestamp()
    WHERE id = %s
      AND sesion_id = %s
      AND used_at IS NULL
    RETURNING id;
"""


# ==========================================
# SQL - LIMPIEZA DE SESIONES
# ==========================================

DELETE_EXPIRED_SESSIONS_SQL = """
    DELETE FROM public.sesiones_usuario
    WHERE expires_at <= %s;
"""


# ==========================================
# REPOSITORY - SESIONES
# ==========================================

def create_session(
    conn: connection,
    session_id: UUID,
    usuario_id: int,
    expires_at: datetime,
) -> dict[str, Any]:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            INSERT_SESSION_SQL,
            (
                str(session_id),
                usuario_id,
                expires_at,
            ),
        )

        return cur.fetchone()


def find_session_by_id(
    conn: connection,
    session_id: UUID,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_SESSION_BY_ID_SQL,
            (str(session_id),),
        )

        return cur.fetchone()


def lock_session(
    conn: connection,
    session_id: UUID,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            LOCK_SESSION_SQL,
            (str(session_id),),
        )

        return cur.fetchone()


def find_active_session(
    conn: connection,
    session_id: UUID,
    usuario_id: int,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_ACTIVE_SESSION_SQL,
            (
                str(session_id),
                usuario_id,
            ),
        )

        return cur.fetchone()


def touch_session(
    conn: connection,
    session_id: UUID,
) -> bool:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            TOUCH_SESSION_SQL,
            (str(session_id),),
        )

        return cur.fetchone() is not None


def revoke_session(
    conn: connection,
    session_id: UUID,
) -> bool:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            REVOKE_SESSION_SQL,
            (str(session_id),),
        )

        return cur.fetchone() is not None


def revoke_user_sessions(
    conn: connection,
    usuario_id: int,
) -> int:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            REVOKE_USER_SESSIONS_SQL,
            (usuario_id,),
        )

        return cur.rowcount


# ==========================================
# REPOSITORY - REFRESH TOKENS
# ==========================================

def create_refresh_token(
    conn: connection,
    token_id: UUID,
    session_id: UUID,
    token_hash: str,
) -> dict[str, Any]:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            INSERT_REFRESH_TOKEN_SQL,
            (
                str(token_id),
                str(session_id),
                token_hash,
            ),
        )

        return cur.fetchone()


def find_refresh_token_by_hash(
    conn: connection,
    token_hash: str,
) -> dict[str, Any] | None:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            FIND_REFRESH_TOKEN_BY_HASH_SQL,
            (token_hash,),
        )

        return cur.fetchone()


def consume_refresh_token(
    conn: connection,
    token_id: UUID,
    session_id: UUID,
) -> bool:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            CONSUME_REFRESH_TOKEN_SQL,
            (
                str(token_id),
                str(session_id),
            ),
        )

        return cur.fetchone() is not None


# ==========================================
# REPOSITORY - LIMPIEZA
# ==========================================

def delete_expired_sessions(
    conn: connection,
    cutoff: datetime,
) -> int:

    with get_dict_cursor(conn) as cur:
        cur.execute(
            DELETE_EXPIRED_SESSIONS_SQL,
            (cutoff,),
        )

        return cur.rowcount