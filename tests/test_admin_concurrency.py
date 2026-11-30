from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from app.core.transaction import transaction
from app.repositories import user_repository


# ==========================================
# CONFIGURACIÓN TRANSACCIONAL
# ==========================================

def test_transaction_configuration():

    with transaction() as conn:

        assert conn.autocommit is False

        with conn.cursor() as cur:
            cur.execute("SHOW transaction_isolation")

            assert cur.fetchone()[0] == "read committed"


# ==========================================
# LIBERACIÓN DEL BLOQUEO POR COMMIT
# ==========================================

def test_admin_lock_released_after_commit():

    with transaction() as conn:
        user_repository.lock_admin_users(conn)

    with transaction() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SELECT pg_try_advisory_xact_lock(%s::bigint)",
                (user_repository.ADMIN_USERS_LOCK_KEY,),
            )

            assert cur.fetchone()[0] is True


# ==========================================
# LIBERACIÓN DEL BLOQUEO POR ROLLBACK
# ==========================================

def test_admin_lock_released_after_rollback():

    with pytest.raises(RuntimeError, match="Rollback de prueba"):

        with transaction() as conn:

            user_repository.lock_admin_users(conn)

            raise RuntimeError("Rollback de prueba")

    with transaction() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SELECT pg_try_advisory_xact_lock(%s::bigint)",
                (user_repository.ADMIN_USERS_LOCK_KEY,),
            )

            assert cur.fetchone()[0] is True


# ==========================================
# EXCLUSIÓN MUTUA ENTRE CONEXIONES
# ==========================================

def test_admin_lock_prevents_concurrent_access():

    with transaction() as conn_1:

        user_repository.lock_admin_users(conn_1)

        with transaction() as conn_2:
            with conn_2.cursor() as cur:

                cur.execute(
                    "SELECT pg_try_advisory_xact_lock(%s::bigint)",
                    (user_repository.ADMIN_USERS_LOCK_KEY,),
                )

                assert cur.fetchone()[0] is False


# ==========================================
# BLOQUEO ENTRE OPERACIONES CONCURRENTES
# ==========================================

def test_concurrent_admin_operations_are_serialized():

    segundo_iniciado = Event()
    segundo_bloqueado = Event()
    segundo_finalizado = Event()

    def segunda_operacion():

        with transaction() as conn:
            with conn.cursor() as cur:

                cur.execute(
                    "SET LOCAL lock_timeout = '5s'"
                )

                segundo_iniciado.set()

                cur.execute(
                    "SELECT pg_try_advisory_xact_lock(%s::bigint)",
                    (user_repository.ADMIN_USERS_LOCK_KEY,),
                )

                adquirido = cur.fetchone()[0]

                assert adquirido is False

                segundo_bloqueado.set()

            user_repository.lock_admin_users(conn)

            segundo_finalizado.set()

    with ThreadPoolExecutor(max_workers=1) as executor:

        with transaction() as conn:

            user_repository.lock_admin_users(conn)

            future = executor.submit(segunda_operacion)

            assert segundo_iniciado.wait(timeout=5)

            assert segundo_bloqueado.wait(timeout=5)

            assert not segundo_finalizado.is_set()

        # La primera transacción terminó.
        # La segunda debe poder adquirir el bloqueo.

        future.result(timeout=10)

        assert segundo_finalizado.is_set()


# ==========================================
# VALIDACIÓN DEL CONTEO REAL
# ==========================================

def test_count_active_admins_matches_database():

    with transaction() as conn:

        user_repository.lock_admin_users(conn)

        total_repository = (
            user_repository.count_active_admins(conn)
        )

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM usuarios
                WHERE rol = 'admin'
                  AND activo IS TRUE
                """
            )

            total_database = cur.fetchone()[0]

        assert total_repository == total_database

        assert total_repository >= 1