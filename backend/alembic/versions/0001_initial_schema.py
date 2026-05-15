"""initial sqlite schema

Revision ID: 0001
Revises:
Create Date: 2026-05-13

Creates the SQLite application tables used by SQLAlchemy async, sqlite-vec
BLOB embeddings, and FTS5 runtime tables.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("structured_data", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="candidate"),
        sa.Column("parse_confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('candidate', 'hired', 'rejected')", name="ck_resumes_status"),
        sa.UniqueConstraint("source_hash", name="uq_resumes_source_hash"),
        if_not_exists=True,
    )
    op.create_index("ix_resumes_source_hash", "resumes", ["source_hash"], if_not_exists=True)
    op.create_index("ix_resumes_status", "resumes", ["status"], if_not_exists=True)

    op.create_table(
        "resume_pii",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("resume_id", sa.String(36), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("encrypted_name", sa.Text(), nullable=True),
        sa.Column("encrypted_email", sa.Text(), nullable=True),
        sa.Column("encrypted_phone", sa.Text(), nullable=True),
        sa.Column("encrypted_address", sa.Text(), nullable=True),
        sa.UniqueConstraint("resume_id", name="uq_resume_pii_resume_id"),
        if_not_exists=True,
    )

    op.create_table(
        "resume_chunks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("resume_id", sa.String(36), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_type", sa.String(50), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=True),
        if_not_exists=True,
    )
    op.create_index("ix_resume_chunks_resume_id", "resume_chunks", ["resume_id"], if_not_exists=True)

    op.create_table(
        "jds",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("structured_data", sa.JSON(), nullable=True),
        sa.Column("department", sa.String(200), nullable=True),
        sa.Column("location", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('open', 'closed')", name="ck_jds_status"),
        if_not_exists=True,
    )
    op.create_index("ix_jds_status", "jds", ["status"], if_not_exists=True)

    op.create_table(
        "jd_chunks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("jd_id", sa.String(36), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_type", sa.String(50), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=True),
        if_not_exists=True,
    )
    op.create_index("ix_jd_chunks_jd_id", "jd_chunks", ["jd_id"], if_not_exists=True)

    op.create_table(
        "historical_hires",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("jd_id", sa.String(36), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resume_id", sa.String(36), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hire_date", sa.Date(), nullable=True),
        sa.Column("performance_rating", sa.String(50), nullable=True),
        sa.Column("source", sa.String(100), nullable=False, server_default="manual"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("jd_id", "resume_id", name="uq_historical_hires_jd_resume"),
        if_not_exists=True,
    )
    op.create_index("ix_historical_hires_jd_id", "historical_hires", ["jd_id"], if_not_exists=True)

    op.create_table(
        "match_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("jd_id", sa.String(36), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("benchmark_jd_ids", sa.JSON(), nullable=True),
        sa.Column("benchmark_resume_ids", sa.JSON(), nullable=True),
        sa.Column("ranked_results", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        if_not_exists=True,
    )
    op.create_index("ix_match_results_jd_id", "match_results", ["jd_id"], if_not_exists=True)


def downgrade() -> None:
    op.drop_index("ix_match_results_jd_id", table_name="match_results")
    op.drop_table("match_results")
    op.drop_index("ix_historical_hires_jd_id", table_name="historical_hires")
    op.drop_table("historical_hires")
    op.drop_index("ix_jd_chunks_jd_id", table_name="jd_chunks")
    op.drop_table("jd_chunks")
    op.drop_index("ix_jds_status", table_name="jds")
    op.drop_table("jds")
    op.drop_index("ix_resume_chunks_resume_id", table_name="resume_chunks")
    op.drop_table("resume_chunks")
    op.drop_table("resume_pii")
    op.drop_index("ix_resumes_status", table_name="resumes")
    op.drop_index("ix_resumes_source_hash", table_name="resumes")
    op.drop_table("resumes")
