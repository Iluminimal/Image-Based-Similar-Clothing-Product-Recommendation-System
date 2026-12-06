"""хайлтын бүртгэл (зураг, хайсан үг, хэрэглэгчгүй)

Revision ID: f1c8a5d2b7e9
Revises: e4b8f2a6c173
Create Date: 2026-12-04 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Alembic ашигладаг revision-ий таних утгууд.
revision: str = "f1c8a5d2b7e9"
down_revision: str | Sequence[str] | None = "e4b8f2a6c173"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """`search_logs` хүснэгт үүсгэнэ."""
    op.create_table(
        "search_logs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("results", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("cached", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "kind IN ('image', 'garments', 'text', 'hybrid', 'similar')",
            name=op.f("ck_search_logs_kind_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_search_logs")),
    )
    op.create_index("ix_search_logs_created_at", "search_logs", ["created_at"])


def downgrade() -> None:
    """`search_logs` хүснэгтийг устгана."""
    op.drop_index("ix_search_logs_created_at", table_name="search_logs")
    op.drop_table("search_logs")
