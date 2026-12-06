"""baseline: pgvector-ийг идэвхжүүлнэ

Revision ID: a6a98544cd4c
Revises:
Create Date: 2026-10-07 15:36:20.998618

"""

from collections.abc import Sequence

from alembic import op

# Alembic ашигладаг revision-ий таних утгууд.
revision: str = "a6a98544cd4c"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Schema-г шинэчилнэ."""
    # Шүүлттэй vector хайлтад (hnsw.iterative_scan) pgvector 0.8 буюу түүнээс шинэ хувилбар
    # хэрэгтэй. Суулгасан хувилбарыг tests/core/test_database.py шалгана.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    """Schema-г өмнөх төлөвт буцаана."""
    op.execute("DROP EXTENSION IF EXISTS vector")
