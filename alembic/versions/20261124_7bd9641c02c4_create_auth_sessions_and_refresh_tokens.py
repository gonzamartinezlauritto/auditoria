"""create_auth_sessions_and_refresh_tokens

Revision ID: 7bd9641c02c4
Revises:
Create Date: 2026-11-24 12:59:36.129714

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# Identificadores de la migración.
revision: str = "7bd9641c02c4"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Crea las tablas de sesiones y refresh tokens."""

    # ==========================================
    # TABLA: sesiones_usuario
    # ==========================================

    op.create_table(
        "sesiones_usuario",

        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),

        sa.Column(
            "usuario_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.PrimaryKeyConstraint(
            "id",
            name="pk_sesiones_usuario",
        ),

        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["public.usuarios.id"],
            name="fk_sesiones_usuario_usuario_id",
            ondelete="CASCADE",
        ),

        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_sesiones_usuario_expires_at",
        ),

        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_sesiones_usuario_revoked_at",
        ),

        schema="public",
    )

    op.create_index(
        "ix_sesiones_usuario_usuario_id",
        "sesiones_usuario",
        ["usuario_id"],
        unique=False,
        schema="public",
    )

    op.create_index(
        "ix_sesiones_usuario_expires_at",
        "sesiones_usuario",
        ["expires_at"],
        unique=False,
        schema="public",
    )

    # ==========================================
    # TABLA: refresh_tokens
    # ==========================================

    op.create_table(
        "refresh_tokens",

        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),

        sa.Column(
            "sesion_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),

        sa.Column(
            "token_hash",
            sa.String(length=64),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "used_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.PrimaryKeyConstraint(
            "id",
            name="pk_refresh_tokens",
        ),

        sa.ForeignKeyConstraint(
            ["sesion_id"],
            ["public.sesiones_usuario.id"],
            name="fk_refresh_tokens_sesion_id",
            ondelete="CASCADE",
        ),

        sa.UniqueConstraint(
            "token_hash",
            name="uq_refresh_tokens_token_hash",
        ),

        sa.CheckConstraint(
            "token_hash ~ '^[0-9a-f]{64}$'",
            name="ck_refresh_tokens_token_hash",
        ),

        sa.CheckConstraint(
            "used_at IS NULL OR used_at >= created_at",
            name="ck_refresh_tokens_used_at",
        ),

        schema="public",
    )

    op.create_index(
        "ix_refresh_tokens_sesion_id",
        "refresh_tokens",
        ["sesion_id"],
        unique=False,
        schema="public",
    )

    # Garantiza como máximo un refresh token
    # sin consumir por cada sesión.
    op.create_index(
        "uq_refresh_tokens_sesion_unused",
        "refresh_tokens",
        ["sesion_id"],
        unique=True,
        postgresql_where=sa.text("used_at IS NULL"),
        schema="public",
    )


def downgrade() -> None:
    """Elimina las tablas de autenticación creadas."""

    # Primero eliminamos la tabla dependiente.
    op.drop_index(
        "uq_refresh_tokens_sesion_unused",
        table_name="refresh_tokens",
        schema="public",
    )

    op.drop_index(
        "ix_refresh_tokens_sesion_id",
        table_name="refresh_tokens",
        schema="public",
    )

    op.drop_table(
        "refresh_tokens",
        schema="public",
    )

    # Luego eliminamos la tabla de sesiones.
    op.drop_index(
        "ix_sesiones_usuario_expires_at",
        table_name="sesiones_usuario",
        schema="public",
    )

    op.drop_index(
        "ix_sesiones_usuario_usuario_id",
        table_name="sesiones_usuario",
        schema="public",
    )

    op.drop_table(
        "sesiones_usuario",
        schema="public",
    )