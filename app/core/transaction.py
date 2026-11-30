
from contextlib import contextmanager
from typing import Generator

from psycopg2.extensions import connection

from app.core.logger import logger
from app.database import get_connection


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def _rollback_seguro(
    conn: connection,
) -> None:
    """
    Intenta revertir la transacción sin ocultar
    la excepción que originó el fallo.
    """

    try:

        conn.rollback()

    except Exception as error:

        logger.error(
            "Error durante rollback: tipo=%s",
            type(error).__name__,
        )


def _cerrar_conexion_segura(
    conn: connection,
) -> None:
    """
    Intenta cerrar la conexión sin modificar
    el resultado original de la transacción.
    """

    try:

        conn.close()

    except Exception as error:

        logger.error(
            "Error al cerrar conexión: tipo=%s",
            type(error).__name__,
        )


# ==========================================
# ADMINISTRADOR DE TRANSACCIONES
# ==========================================

@contextmanager
def transaction() -> Generator[
    connection,
    None,
    None,
]:
    """
    Administra una transacción de PostgreSQL.

    Garantiza:

    - Conexión con autocommit desactivado.
    - Commit de operaciones exitosas.
    - Intento de rollback ante excepciones.
    - Preservación de la excepción original.
    - Intento de cierre de la conexión.
    - Registro seguro de errores de limpieza.
    """

    conn = get_connection()

    try:

        if conn.autocommit:

            raise RuntimeError(
                "La conexión debe tener "
                "autocommit desactivado"
            )

        yield conn

        conn.commit()

    except BaseException:

        _rollback_seguro(conn)

        raise

    finally:

        _cerrar_conexion_segura(conn)
