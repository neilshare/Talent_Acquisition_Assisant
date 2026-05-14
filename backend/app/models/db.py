"""数据库 ORM 模型"""

import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (JSON, CheckConstraint, Column, Date, DateTime, Float,
                        ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


def gen_uuid():
    return uuid.uuid4()


class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('candidate', 'hired', 'rejected')",
            name="ck_resumes_status",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    source_hash = Column(String(64), unique=True, nullable=False, index=True)
    original_filename = Column(String(500), nullable=False)
    raw_text = Column(Text, nullable=False)
    structured_data = Column(JSON, nullable=True)
    status = Column(String(20), default="candidate", index=True)
    parse_confidence = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    pii = relationship("ResumePII", back_populates="resume", uselist=False, cascade="all, delete-orphan")
    chunks = relationship("ResumeChunk", back_populates="resume", cascade="all, delete-orphan")


class ResumePII(Base):
    """PII 加密存储表 -- 与简历主表分离"""
    __tablename__ = "resume_pii"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), unique=True, nullable=False)
    encrypted_name = Column(Text, nullable=True)
    encrypted_email = Column(Text, nullable=True)
    encrypted_phone = Column(Text, nullable=True)
    encrypted_address = Column(Text, nullable=True)

    resume = relationship("Resume", back_populates="pii")


class ResumeChunk(Base):
    __tablename__ = "resume_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_type = Column(String(50), nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(1024), nullable=True)

    resume = relationship("Resume", back_populates="chunks")

    __table_args__ = (
        Index("hnsw_resume_chunks_embedding", "embedding", postgresql_using="hnsw",
              postgresql_with={"m": 16, "ef_construction": 200},
              postgresql_ops={"embedding": "vector_cosine_ops"}),
        Index("ix_resume_chunks_fulltext", text("to_tsvector('simple'::regconfig, chunk_text)"),
              postgresql_using="gin"),
    )


class JobDescription(Base):
    __tablename__ = "jds"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'closed')",
            name="ck_jds_status",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    title = Column(String(300), nullable=False)
    raw_text = Column(Text, nullable=False)
    structured_data = Column(JSON, nullable=True)
    department = Column(String(200), nullable=True)
    location = Column(String(200), nullable=True)
    status = Column(String(20), default="open", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    chunks = relationship("JDChunk", back_populates="jd", cascade="all, delete-orphan")
    historical_hires = relationship("HistoricalHire", back_populates="jd", cascade="all, delete-orphan")
    candidate_outcomes = relationship("CandidateOutcome", back_populates="jd", cascade="all, delete-orphan")


class JDChunk(Base):
    __tablename__ = "jd_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    jd_id = Column(UUID(as_uuid=True), ForeignKey("jds.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_type = Column(String(50), nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(1024), nullable=True)

    jd = relationship("JobDescription", back_populates="chunks")

    __table_args__ = (
        Index("hnsw_jd_chunks_embedding", "embedding", postgresql_using="hnsw",
              postgresql_ops={"embedding": "vector_cosine_ops"}),
        Index("ix_jd_chunks_fulltext", text("to_tsvector('simple'::regconfig, chunk_text)"),
              postgresql_using="gin"),
    )


class HistoricalHire(Base):
    __tablename__ = "historical_hires"
    __table_args__ = (
        UniqueConstraint("jd_id", "resume_id", name="uq_historical_hires_jd_resume"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    jd_id = Column(UUID(as_uuid=True), ForeignKey("jds.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    hire_date = Column(Date, nullable=True)
    performance_rating = Column(String(50), nullable=True)
    source = Column(String(100), default="manual")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    jd = relationship("JobDescription", back_populates="historical_hires")
    resume = relationship("Resume")


class CandidateOutcome(Base):
    __tablename__ = "candidate_outcomes"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('hired', 'rejected', 'shortlisted', 'interviewed', 'withdrawn')",
            name="ck_candidate_outcomes_outcome",
        ),
        UniqueConstraint("jd_id", "resume_id", name="uq_candidate_outcomes_jd_resume"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    jd_id = Column(UUID(as_uuid=True), ForeignKey("jds.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    outcome = Column(String(30), nullable=False, index=True)
    reason = Column(String(500), nullable=True)
    decision_notes = Column(Text, nullable=True)
    decision_date = Column(Date, nullable=True)
    source = Column(String(100), default="manual", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    jd = relationship("JobDescription", back_populates="candidate_outcomes")
    resume = relationship("Resume")


class MatchResult(Base):
    __tablename__ = "match_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    jd_id = Column(UUID(as_uuid=True), ForeignKey("jds.id"), nullable=False, index=True)
    benchmark_jd_ids = Column(JSON, nullable=True)  # 历史标杆 JD ID 列表
    benchmark_resume_ids = Column(JSON, nullable=True)  # 历史标杆简历 ID 列表
    ranked_results = Column(JSON, nullable=False)  # 排序后的候选人列表 + 评分 + 解释
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    jd = relationship("JobDescription")
