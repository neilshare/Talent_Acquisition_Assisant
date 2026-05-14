"""Deterministic qualification gates for JD/resume matching."""


def evaluate_must_have_gates(jd_data: dict, resume_data: dict) -> dict:
    failed_requirements: list[str] = []

    jd_skills = _skill_names(jd_data.get("required_skills", []))
    resume_skills = _skill_names(resume_data.get("skills", []))
    missing_skills = [skill for skill in jd_skills if skill not in resume_skills]
    for skill in missing_skills:
        failed_requirements.append(f"Missing required skill: {skill}")

    min_years = jd_data.get("min_total_years_experience")
    resume_years = resume_data.get("total_years_experience")
    if _is_number(min_years) and _is_number(resume_years) and float(resume_years) < float(min_years):
        failed_requirements.append(
            f"Experience below requirement: {resume_years} < {min_years} years"
        )

    jd_languages = _normalized_strings(jd_data.get("language_requirements", []))
    resume_languages = _normalized_strings(resume_data.get("languages", []))
    for language in jd_languages:
        if language not in resume_languages:
            failed_requirements.append(f"Missing required language: {language}")

    jd_certs = _normalized_strings(jd_data.get("certifications_required", []))
    resume_certs = _normalized_strings(resume_data.get("certifications", []))
    for cert in jd_certs:
        if cert not in resume_certs:
            failed_requirements.append(f"Missing required certification: {cert}")

    return {
        "must_have_pass": not failed_requirements,
        "failed_requirements": failed_requirements,
        "score_cap": 69 if failed_requirements else None,
    }


def apply_gate_to_score(score: float, gate: dict) -> float:
    score = max(0.0, min(100.0, float(score)))
    cap = gate.get("score_cap")
    if cap is not None:
        return min(score, float(cap))
    return score


def decision_from_score(score: float, must_have_pass: bool) -> str:
    if not must_have_pass:
        return "not_qualified" if score < 60 else "borderline"
    if score >= 75:
        return "qualified"
    if score >= 60:
        return "borderline"
    return "not_qualified"


def _skill_names(skills: list) -> set[str]:
    names: set[str] = set()
    for skill in skills or []:
        if isinstance(skill, dict):
            value = skill.get("skill") or skill.get("name") or ""
        else:
            value = str(skill)
        normalized = _normalize(value)
        if normalized:
            names.add(normalized)
    return names


def _normalized_strings(values: list) -> set[str]:
    return {_normalize(str(value)) for value in values or [] if _normalize(str(value))}


def _normalize(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _is_number(value) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False
