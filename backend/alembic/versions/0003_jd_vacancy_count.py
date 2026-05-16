"""add jd vacancy count

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    result = conn.execute(
        sa.text("PRAGMA table_info('jds')")
    ).fetchall()
    columns = [row[1] for row in result]

    if "vacancy_count" not in columns:
        op.add_column(
            "jds",
            sa.Column("vacancy_count", sa.Integer(), nullable=True),
        )


def downgrade() -> None:
    op.drop_column("jds", "vacancy_count")
