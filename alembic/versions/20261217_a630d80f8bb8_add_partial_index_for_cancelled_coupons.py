"""add partial index for cancelled coupons

Revision ID: a630d80f8bb8
Revises: 4c9227209ca9
Create Date: 2026-12-17 12:55:18.070725

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a630d80f8bb8"
down_revision: Union[str, Sequence[str], None] = "4c9227209ca9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


INDEX_NAME = "idx_quiniela_exp_anulados_fecha"
SCHEMA_NAME = "public"
TABLE_NAME = "quiniela_exp"


def _obtener_indice():
    """Consulta la definición y el estado del índice."""

    conn = op.get_bind()

    consulta = sa.text("""
        SELECT
            t.relname AS tabla,
            tn.nspname AS esquema_tabla,
            i.indisvalid AS valido,
            i.indisready AS disponible,
            i.indisunique AS unico,
            am.amname AS metodo,
            i.indnatts AS cantidad_columnas,
            pg_get_indexdef(
                i.indexrelid, 1, false
            ) AS columna,
            pg_get_expr(
                i.indpred,
                i.indrelid
            ) AS predicado
        FROM pg_index i
        INNER JOIN pg_class c
            ON c.oid = i.indexrelid
        INNER JOIN pg_namespace n
            ON n.oid = c.relnamespace
        INNER JOIN pg_class t
            ON t.oid = i.indrelid
        INNER JOIN pg_namespace tn
            ON tn.oid = t.relnamespace
        INNER JOIN pg_am am
            ON am.oid = c.relam
        WHERE c.relname = :nombre
          AND n.nspname = :esquema
    """)

    return conn.execute(
        consulta,
        {
            "nombre": INDEX_NAME,
            "esquema": SCHEMA_NAME,
        },
    ).mappings().one_or_none()


def _normalizar_predicado(predicado: str) -> str:
    """Normaliza el formato del predicado de PostgreSQL."""

    resultado = predicado.lower()

    for fragmento in (
        "::character varying",
        "::text",
        "(",
        ")",
    ):
        resultado = resultado.replace(fragmento, "")

    return "".join(resultado.split())


def _validar_indice(indice) -> None:
    """Verifica que el índice existente sea el esperado."""

    if not indice["valido"] or not indice["disponible"]:
        raise RuntimeError(
            f"El índice {INDEX_NAME} existe, "
            "pero no se encuentra válido o disponible."
        )

    if (
        indice["tabla"] != TABLE_NAME
        or indice["esquema_tabla"] != SCHEMA_NAME
        or indice["metodo"] != "btree"
        or indice["unico"]
        or indice["cantidad_columnas"] != 1
        or indice["columna"] != "n_fsorteo"
    ):
        raise RuntimeError(
            f"El índice {INDEX_NAME} existe, "
            "pero su estructura no coincide con la esperada."
        )

    predicado = indice["predicado"]

    if predicado is None:
        raise RuntimeError(
            f"El índice {INDEX_NAME} no es parcial."
        )

    predicado_esperado = (
        "c_ecupon = 'A' "
        "AND COALESCE(n_nodef, 0) <> 1"
    )

    if (
        _normalizar_predicado(predicado)
        != _normalizar_predicado(predicado_esperado)
    ):
        raise RuntimeError(
            f"El índice {INDEX_NAME} existe, "
            "pero su predicado no coincide con el esperado."
        )


def upgrade() -> None:
    """Crea el índice parcial para cupones anulados."""

    indice = _obtener_indice()

    if indice is not None:
        _validar_indice(indice)
        return

    with op.get_context().autocommit_block():
        op.execute("""
            CREATE INDEX CONCURRENTLY
                idx_quiniela_exp_anulados_fecha
            ON public.quiniela_exp (n_fsorteo)
            WHERE c_ecupon = 'A'
              AND COALESCE(n_nodef, 0) <> 1
        """)

    indice = _obtener_indice()

    if indice is None:
        raise RuntimeError(
            f"No se pudo crear el índice {INDEX_NAME}."
        )

    _validar_indice(indice)


def downgrade() -> None:
    """Elimina el índice parcial para cupones anulados."""

    indice = _obtener_indice()

    if indice is None:
        return

    _validar_indice(indice)

    with op.get_context().autocommit_block():
        op.execute("""
            DROP INDEX CONCURRENTLY
                public.idx_quiniela_exp_anulados_fecha
        """)