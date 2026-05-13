"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-05-13

Creates all application tables + indexes (including pgvector HNSW).
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Extensions (must exist before table creation) ──
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # ── resumes ──
    op.create_table(
        "resumes",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("source_hash", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("structured_data", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="candidate", index=True),
        sa.Column("parse_confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Check constraints
    op.create_check_constraint(
        "ck_resumes_status", "resumes", "status IN ('candidate', 'hired', 'rejected')"
    )

    # ── resume_pii ──
    op.create_table(
        "resume_pii",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("resume_id", sa.UUID(), sa.ForeignKey("resumes.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("encrypted_name", sa.Text(), nullable=True),
        sa.Column("encrypted_email", sa.Text(), nullable=True),
        sa.Column("encrypted_phone", sa.Text(), nullable=True),
        sa.Column("encrypted_address", sa.Text(), nullable=True),
    )

    # ── resume_chunks ──
    op.create_table(
        "resume_chunks",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("resume_id", sa.UUID(), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("chunk_type", sa.String(50), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=True),
    )
    # HNSW index on resume_chunks embedding
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_resume_chunks_embedding_hnsw "
        "ON resume_chunks USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 200)"
    )
    # GIN index for fulltext search
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_resume_chunks_fulltext "
        "ON resume_chunks USING gin (to_tsvector('simple', chunk_text))"
    )

    # ── jds ──
    op.create_table(
        "jds",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("structured_data", sa.JSON(), nullable=True),
        sa.Column("department", sa.String(200), nullable=True),
        sa.Column("location", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open", index=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Check constraints
    op.create_check_constraint(
        "ck_jds_status", "jds", "status IN ('open', 'closed')"
    )

    # ── jd_chunks ──
    op.create_table(
        "jd_chunks",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("jd_id", sa.UUID(), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("chunk_type", sa.String(50), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=True),
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_jd_chunks_embedding_hnsw "
        "ON jd_chunks USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 200)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_jd_chunks_fulltext "
        "ON jd_chunks USING gin (to_tsvector('simple', chunk_text))"
    )

    # ── historical_hires ──
    op.create_table(
        "historical_hires",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("jd_id", sa.UUID(), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("resume_id", sa.UUID(), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hire_date", sa.Date(), nullable=True),
        sa.Column("performance_rating", sa.String(50), nullable=True),
        sa.Column("source", sa.String(100), nullable=False, server_default="manual"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # Unique constraint
    op.create_unique_constraint(
        "uq_historical_hires_jd_resume", "historical_hires", ["jd_id", "resume_id"]
    )

    # ── match_results ──
    op.create_table(
        "match_results",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("jd_id", sa.UUID(), sa.ForeignKey("jds.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("benchmark_jd_ids", sa.JSON(), nullable=True),
        sa.Column("benchmark_resume_ids", sa.JSON(), nullable=True),
        sa.Column("ranked_results", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("match_results")
    op.drop_table("jd_chunks")
    op.drop_table("historical_hires")
    op.drop_table("jds")
    op.drop_table("resume_chunks")
    op.drop_table("resume_pii")
    op.drop_table("resumes")
