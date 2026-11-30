from psycopg2.extensions import connection


REGISTER_ATTEMPT = """
    INSERT INTO public.auth_rate_limits AS limits (
        scope,
        identifier,
        attempts,
        expires_at
    )
    VALUES (
        %s,
        %s,
        1,
        statement_timestamp()
            + (%s * INTERVAL '1 second')
    )
    ON CONFLICT (scope, identifier)
    DO UPDATE SET
        attempts = CASE
            WHEN limits.expires_at <= statement_timestamp()
                THEN 1
            ELSE LEAST(limits.attempts + 1, %s)
        END,
        expires_at = CASE
            WHEN limits.expires_at <= statement_timestamp()
                THEN statement_timestamp()
                    + (%s * INTERVAL '1 second')
            ELSE limits.expires_at
        END
    RETURNING
        attempts,
        GREATEST(
            1,
            CEIL(
                EXTRACT(
                    EPOCH FROM (
                        expires_at - statement_timestamp()
                    )
                )
            )
        )::integer;
"""


DELETE_EXPIRED_LIMITS = """
    DELETE FROM public.auth_rate_limits
    WHERE expires_at <= statement_timestamp();
"""


def register_attempt(
    conn: connection,
    scope: str,
    identifier: str,
    window_seconds: int,
    max_attempts: int,
) -> tuple[int, int]:

    with conn.cursor() as cursor:

        cursor.execute(
            REGISTER_ATTEMPT,
            (
                scope,
                identifier,
                window_seconds,
                max_attempts + 1,
                window_seconds,
            ),
        )

        attempts, retry_after = cursor.fetchone()

        return attempts, retry_after


def delete_expired_limits(
    conn: connection,
) -> int:

    with conn.cursor() as cursor:

        cursor.execute(DELETE_EXPIRED_LIMITS)

        return cursor.rowcount