"""Pydantic 数据模型 (API 请求/响应)"""

from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field


# ── 简历 ──

class WorkExperience(BaseModel):
    company: str = ""
    title: str = ""
    start_date: str = ""
    end_date: str = ""
    description: str = ""


class Education(BaseModel):
    school: str = ""
    degree: str = ""
    field: str = ""
    start_date: str = ""
    end_date: str = ""


class Skill(BaseModel):
    name: str
    years: float | None = None
    level: str | None = None  # beginner / intermediate / advanced / expert


class ParsedResume(BaseModel):
    """简历结构化提取结果"""
    summary: str = ""
    work_experiences: list[WorkExperience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    skills: list[Skill] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    total_years_experience: float | None = None
    most_recent_title: str = ""
    seniority_level: str = ""  # junior / mid / senior / lead / executive
    industry_domains: list[str] = Field(default_factory=list)
    location: str = ""
    willing_to_relocate: bool = False


class ResumeUploadResponse(BaseModel):
    resume_id: str
    filename: str
    parse_confidence: float | None = None
    structured_data: ParsedResume | None = None


class ResumeBulkUploadItem(BaseModel):
    filename: str
    ok: bool
    resume_id: str | None = None
    error_message: str | None = None


class ResumeBulkUploadResponse(BaseModel):
    total: int
    succeeded: int
    failed: int
    results: list[ResumeBulkUploadItem] = Field(default_factory=list)


class ResumeBrief(BaseModel):
    """简历列表项（脱敏）"""
    id: str
    original_filename: str
    most_recent_title: str = ""
    seniority_level: str = ""
    total_years_experience: float | None = None
    skills: list[str] = Field(default_factory=list)
    status: str = "candidate"
    created_at: datetime

    model_config = {"from_attributes": True}


OutcomeValue = Literal["hired", "rejected", "shortlisted", "interviewed", "withdrawn"]


class CandidateOutcomeCreate(BaseModel):
    jd_id: str
    resume_id: str
    outcome: OutcomeValue
    reason: str = ""
    decision_notes: str = ""
    decision_date: date | None = None
    source: str = "manual"


class CandidateOutcomeUpdate(BaseModel):
    outcome: OutcomeValue | None = None
    reason: str | None = None
    decision_notes: str | None = None
    decision_date: date | None = None
    source: str | None = None


class CandidateOutcomeResponse(BaseModel):
    id: str
    jd_id: str
    jd_title: str = ""
    resume_id: str
    outcome: OutcomeValue
    reason: str = ""
    decision_notes: str = ""
    decision_date: date | None = None
    source: str = ""
    created_at: datetime

    model_config = {"from_attributes": True}


class ResumeDetail(BaseModel):
    """简历详情（根据权限控制 PII 展示）"""
    id: str
    original_filename: str
    raw_text: str = ""
    structured_data: ParsedResume | None = None
    status: str = "candidate"
    parse_confidence: float | None = None
    has_pii_access: bool = False  # 前端据此决定是否展示 PII
    created_at: datetime

    model_config = {"from_attributes": True}


class ResumeStatusUpdate(BaseModel):
    status: Literal["candidate", "hired", "rejected"]


# ── JD ──

class ScoredSkill(BaseModel):
    skill: str
    importance: str = "must_have"  # must_have / nice_to_have
    min_years: float | None = None


class ParsedJD(BaseModel):
    """JD 结构化提取结果"""
    title: str = ""
    department: str = ""
    location: str = ""
    required_skills: list[ScoredSkill] = Field(default_factory=list)
    preferred_skills: list[ScoredSkill] = Field(default_factory=list)
    min_total_years_experience: float | None = None
    education_required: list[Education] = Field(default_factory=list)
    certifications_required: list[str] = Field(default_factory=list)
    seniority_level: str = ""
    salary_range_min: float | None = None
    salary_range_max: float | None = None
    responsibilities_summary: list[str] = Field(default_factory=list)
    industry_domain: str = ""
    remote_policy: str = ""  # on_site / hybrid / remote / unspecified
    language_requirements: list[str] = Field(default_factory=list)


class JDCreateRequest(BaseModel):
    title: str
    raw_text: str
    department: str = ""
    location: str = ""
    vacancy_count: int | None = Field(default=None, ge=0)


class JDUpdateRequest(BaseModel):
    title: str | None = None
    raw_text: str | None = None
    department: str | None = None
    location: str | None = None
    vacancy_count: int | None = Field(default=None, ge=0)


class JDResponse(BaseModel):
    id: str
    title: str
    raw_text: str = ""
    department: str = ""
    location: str = ""
    vacancy_count: int | None = None
    status: str = "open"
    structured_data: ParsedJD | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class JDVacancySummaryResponse(BaseModel):
    open_jds: int = 0
    jds_with_vacancy_count: int = 0
    jds_without_vacancy_count: int = 0
    total_vacancies: int = 0


# ── 历史入职 ──

class HistoricalHireCreate(BaseModel):
    jd_id: str
    resume_id: str
    hire_date: date | None = None
    performance_rating: str = ""
    source: str = "manual"


class HistoricalHireResponse(BaseModel):
    id: str
    jd_id: str
    jd_title: str = ""
    resume_id: str
    hire_date: date | None = None
    performance_rating: str = ""
    source: str = ""
    created_at: datetime

    model_config = {"from_attributes": True}


# ── 匹配 ──

class MatchRequest(BaseModel):
    jd_id: str
    candidate_statuses: list[Literal["candidate"]] = Field(default_factory=lambda: ["candidate"])
    positive_resume_ids: list[str] = Field(default_factory=list)
    negative_resume_ids: list[str] = Field(default_factory=list)


class CandidateMatchInfo(BaseModel):
    """单个候选人的匹配详情"""
    rank: int
    resume_id: str
    candidate_name: str = ""
    overall_score: float  # 0-100
    decision: Literal["qualified", "borderline", "not_qualified"] = "borderline"
    decision_confidence: float = 0.0
    must_have_pass: bool = True
    summary: str  # 综合评价
    matched_skills: list[dict]  # [{skill, evidence, confidence}]
    missing_skills: list[str]
    deal_breakers: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    similar_hired_patterns: list[str] = Field(default_factory=list)
    similar_rejected_patterns: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    benchmark_comparison: str = ""  # 与历史标杆的对比分析


class MatchResponse(BaseModel):
    match_id: str
    jd_id: str
    jd_title: str = ""
    benchmark_jds: list[str] = Field(default_factory=list)  # 历史标杆 JD 标题
    benchmark_count: int = 0
    positive_benchmark_count: int = 0
    negative_benchmark_count: int = 0
    ranked_candidates: list[CandidateMatchInfo] = Field(default_factory=list)
    created_at: datetime
