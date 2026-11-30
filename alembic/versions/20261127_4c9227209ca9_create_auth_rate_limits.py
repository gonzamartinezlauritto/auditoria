"""create_auth_rate_limits

Revision ID: 4c9227209ca9
Revises: 7bd9641c02c4
Create Date: 2026-11-27 11:57:44.645734

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4c9227209ca9'
down_revision: Union[str, Sequence[str], None] = '7bd9641c02c4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        "auth_rate_limits",

        sa.Column(
            "scope",
            sa.String(length=20),
            nullable=False,
        ),

        sa.Column(
            "identifier",
            sa.String(length=64),
            nullable=False,
        ),

        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.PrimaryKeyConstraint(
            "scope",
            "identifier",
            name="pk_auth_rate_limits",
        ),

        sa.CheckConstraint(
            "attempts > 0",
            name="ck_auth_rate_limits_attempts",
        ),

        sa.CheckConstraint(
            "scope IN ('ip', 'ip_user')",
            name="ck_auth_rate_limits_scope",
        ),

        schema="public",
    )

    op.create_index(
        "ix_auth_rate_limits_expires_at",
        "auth_rate_limits",
        ["expires_at"],
        unique=False,
        schema="public",
    )


def downgrade() -> None:

    op.drop_index(
        "ix_auth_rate_limits_expires_at",
        table_name="auth_rate_limits",
        schema="public",
    )

    op.drop_table(
        "auth_rate_limits",
        schema="public",
    )