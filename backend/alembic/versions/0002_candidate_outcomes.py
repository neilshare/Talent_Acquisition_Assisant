"""add candidate outcomes

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "candidate_outcomes",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("jd_id", sa.UUID(), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resume_id", sa.UUID(), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("outcome", sa.String(30), nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("decision_notes", sa.Text(), nullable=True),
        sa.Column("decision_date", sa.Date(), nullable=True),
        sa.Column("source", sa.String(100), nullable=False, server_default="manual"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_check_constraint(
        "ck_candidate_outcomes_outcome",
        "candidate_outcomes",
        "outcome IN ('hired', 'rejected', 'shortlisted', 'interviewed', 'withdrawn')",
    )
    op.create_unique_constraint(
        "uq_candidate_outcomes_jd_resume",
        "candidate_outcomes",
        ["jd_id", "resume_id"],
    )
    op.create_index("ix_candidate_outcomes_jd_id", "candidate_outcomes", ["jd_id"])
    op.create_index("ix_candidate_outcomes_resume_id", "candidate_outcomes", ["resume_id"])
    op.create_index("ix_candidate_outcomes_outcome", "candidate_outcomes", ["outcome"])

    op.execute(
        """
        INSERT INTO candidate_outcomes (
            id, jd_id, resume_id, outcome, reason, decision_notes,
            decision_date, source, created_at, updated_at
        )
        SELECT
            id, jd_id, resume_id, 'hired', performance_rating,
            NULL, hire_date, source, created_at, created_at
        FROM historical_hires
        ON CONFLICT (jd_id, resume_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_index("ix_candidate_outcomes_outcome", table_name="candidate_outcomes")
    op.drop_index("ix_candidate_outcomes_resume_id", table_name="candidate_outcomes")
    op.drop_index("ix_candidate_outcomes_jd_id", table_name="candidate_outcomes")
    op.drop_table("candidate_outcomes")
