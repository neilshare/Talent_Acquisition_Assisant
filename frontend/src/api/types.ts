// ── Resume types ──

export interface ResumeBrief {
  id: string;
  original_filename: string;
  most_recent_title: string;
  seniority_level: string;
  total_years_experience: number | null;
  skills: string[];
  status: string;
  created_at: string;
}

export interface WorkExperience {
  company: string;
  title: string;
  start_date: string;
  end_date: string;
  description: string;
}

export interface Education {
  school: string;
  degree: string;
  field: string;
  start_date: string;
  end_date: string;
}

export interface Skill {
  name: string;
  years: number | null;
  level: string | null;
}

export interface ParsedResume {
  summary: string;
  work_experiences: WorkExperience[];
  education: Education[];
  skills: Skill[];
  certifications: string[];
  languages: string[];
  total_years_experience: number | null;
  most_recent_title: string;
  seniority_level: string;
  industry_domains: string[];
  location: string;
  willing_to_relocate: boolean;
}

export interface ResumeDetail {
  id: string;
  original_filename: string;
  raw_text: string;
  structured_data: ParsedResume | null;
  status: string;
  parse_confidence: number | null;
  has_pii_access: boolean;
  created_at: string;
}

export interface ResumeUploadResponse {
  resume_id: string;
  filename: string;
  parse_confidence?: number | null;
  structured_data?: ParsedResume | null;
}

export interface ResumeBulkUploadItem {
  filename: string;
  ok: boolean;
  resume_id?: string | null;
  error_message?: string | null;
}

export interface ResumeBulkUploadResponse {
  total: number;
  succeeded: number;
  failed: number;
  results: ResumeBulkUploadItem[];
}

// ── JD types ──

export interface JDRequirement {
  skill: string;
  importance: string;
  min_years: number | null;
}

export interface ParsedJD {
  title: string;
  department: string;
  location: string;
  required_skills: JDRequirement[];
  preferred_skills: JDRequirement[];
  min_total_years_experience: number | null;
  education_required: Education[];
  certifications_required: string[];
  seniority_level: string;
  salary_range_min: number | null;
  salary_range_max: number | null;
  responsibilities_summary: string[];
  industry_domain: string;
  remote_policy: string;
  language_requirements: string[];
}

export interface JDResponse {
  id: string;
  title: string;
  raw_text: string;
  department: string;
  location: string;
  vacancy_count: number | null;
  status: string;
  structured_data: ParsedJD | null;
  created_at: string;
}

export interface JDVacancySummary {
  open_jds: number;
  jds_with_vacancy_count: number;
  jds_without_vacancy_count: number;
  total_vacancies: number;
}

// ── Match types ──

export interface CandidateMatchInfo {
  rank: number;
  resume_id: string;
  candidate_name: string;
  overall_score: number;
  decision: "qualified" | "borderline" | "not_qualified";
  decision_confidence: number;
  must_have_pass: boolean;
  summary: string;
  matched_skills: { skill: string; evidence: string; confidence: number }[];
  missing_skills: string[];
  deal_breakers: string[];
  strengths: string[];
  gaps: string[];
  similar_hired_patterns: string[];
  similar_rejected_patterns: string[];
  risk_flags: string[];
  benchmark_comparison: string;
}

export interface MatchRunRequest {
  jd_id: string;
  candidate_statuses?: "candidate"[];
  positive_resume_ids?: string[];
  negative_resume_ids?: string[];
}

export interface MatchResponse {
  match_id: string;
  jd_id: string;
  jd_title: string;
  benchmark_jds: string[];
  benchmark_count: number;
  positive_benchmark_count: number;
  negative_benchmark_count: number;
  ranked_candidates: CandidateMatchInfo[];
  created_at: string;
}

// ── Historical hire types ──

export interface HistoricalHire {
  id: string;
  jd_id: string;
  jd_title: string;
  resume_id: string;
  hire_date?: string;
  performance_rating?: string;
  source?: string;
  created_at?: string;
}

export interface CandidateOutcome {
  id: string;
  jd_id: string;
  jd_title: string;
  resume_id: string;
  outcome: "hired" | "rejected" | "shortlisted" | "interviewed" | "withdrawn";
  reason?: string;
  decision_notes?: string;
  decision_date?: string | null;
  source?: string;
  created_at?: string;
}

// ── Stats types ──

export interface StatsResponse {
  total_jds: number;
  open_jds: number;
  total_resumes: number;
  hired_count: number;
  total_matches: number;
  match_success_rate: number | null;
  recent_activities: ActivityItem[];
}

export interface ActivityItem {
  type: "jd_created" | "resume_uploaded" | "match_completed" | "candidate_hired";
  timestamp: string;
  description: string;
}
