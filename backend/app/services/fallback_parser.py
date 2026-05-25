"""Deterministic Heuristic Parsers for Resumes and JDs (LLM Failure Recovery Layer)"""

import re
import datetime
import logging
from app.models.schemas import ParsedResume, ParsedJD, WorkExperience, Education, Skill, ScoredSkill

logger = logging.getLogger(__name__)

# Predefined skill aliases mapping
FALLBACK_SKILLS = [
    # 自动驾驶与控制
    ("ADAS", ["adas", "高级驾驶辅助", "辅助驾驶"]),
    ("规控算法", ["规控", "规划控制", "planning and control", "规划与控制"]),
    ("路径规划", ["路径规划", "path planning"]),
    ("速度规划", ["速度规划", "speed planning"]),
    ("轨迹优化", ["轨迹优化", "trajectory optimization"]),
    ("MPC", ["mpc", "模型预测控制"]),
    ("LQR", ["lqr", "线性二次型调节器"]),
    ("PID", ["pid"]),
    ("ROS/ROS2", ["ros", "ros2"]),
    ("HIL", ["hil", "硬件在环"]),
    ("dSPACE", ["dspace"]),
    # 开发语言
    ("C/C++", ["c/c++", r"c\+\+", "c语言", "cpp"]),
    ("Python", ["python", "python3"]),
    ("Go", ["golang", "go语言", "go "]),
    ("Java", ["java", "jvm"]),
    ("Rust", ["rust"]),
    # 前端开发
    ("React", ["react", "react.js", "reactjs"]),
    ("Vue", ["vue", "vue.js", "vuejs", "vue3"]),
    ("JavaScript", ["javascript", "js", "ts", "typescript"]),
    # 基础设施 & 数据库
    ("Docker", ["docker", "container", "容器"]),
    ("Kubernetes", ["kubernetes", "k8s"]),
    ("SQL", ["sql", "mysql", "postgresql", "sqlite", "redis"]),
    # AI/机器学习
    ("PyTorch", ["pytorch"]),
    ("TensorFlow", ["tensorflow"]),
    ("NLP", ["nlp", "自然语言处理"]),
    ("CV", ["cv", "计算机视觉", "opencv"]),
]

def heuristic_parse_years(text: str) -> float | None:
    """Heuristically parse total years of experience from raw text using regex & date patterns"""
    if not text:
        return None

    # 1. 查找明确的工作年限描述，支持"5年以上"、"3年工作经验"、"5+ years"
    exp_matches = re.findall(r'(\d+(?:\.\d+)?)\s*(?:年\s*(?:及?以上)?(?:相关)?(?:工作|开发)?经验|年\s*及?以上|years?\s*(?:of\s*)?(?:relevant\s*)?experience|\+\s*years?)', text, re.IGNORECASE)
    if exp_matches:
        try:
            return float(exp_matches[0])
        except ValueError:
            pass

    # 2. 从项目/工作时间段推算工作年限，如 "2018.09 - 2021.07" 或 "2018/09 ~ 2021/07"
    date_pairs = re.findall(r'(\d{4})[./\-](\d{1,2})\s*[-~至起]\s*(?:(\d{4})[./\-](\d{1,2})|(至今|now))', text, re.IGNORECASE)
    total_months = 0
    now = datetime.datetime.now()
    current_year = now.year
    current_month = now.month
    
    for start_y, start_m, end_y, end_m, until_now in date_pairs:
        try:
            sy, sm = int(start_y), int(start_m)
            if until_now:
                ey, em = current_year, current_month
            else:
                ey, em = int(end_y), int(end_m)
            
            months = (ey - sy) * 12 + (em - sm)
            if 0 < months < 480:  # 过滤异常数据(如40年工作经验)
                total_months += months
        except (ValueError, TypeError):
            continue
            
    if total_months > 0:
        return round(total_months / 12.0, 1)
        
    return None

def heuristic_parse_education(text: str) -> list[Education]:
    """Heuristically extract education info (schools and degrees)"""
    edu_list = []
    if not text:
        return edu_list

    # 常见学历级别匹配
    degrees = [
        ("博士", ["博士", "phd", "ph.d"]),
        ("硕士", ["硕士", "研究生", "master"]),
        ("本科", ["学士", "本科", "大学", "bachelor", "大专"]),
    ]
    
    # 匹配中国常见高校后缀
    schools = re.findall(r'([\u4e00-\u9fa5]{2,12}(?:大学|学院|分校))', text)
    # 去重且保持顺序
    seen = set()
    schools = [x for x in schools if not (x in seen or seen.add(x))]
    
    # 确定整体学历
    matched_degree = "本科"
    for deg_name, aliases in degrees:
        if any(a in text.lower() for a in aliases):
            matched_degree = deg_name
            break
            
    for idx, school in enumerate(schools[:2]):
        edu_list.append(Education(
            school=school,
            degree=matched_degree if idx == 0 else "本科",
            field="",
            start_date="",
            end_date=""
        ))
        
    return edu_list

def heuristic_parse_skills(text: str) -> list[str]:
    """Identify matching skills using predefined alias list"""
    matched = []
    if not text:
        return matched
        
    normalized = text.lower()
    for skill, aliases in FALLBACK_SKILLS:
        if any(alias.lower() in normalized for alias in aliases):
            matched.append(skill)
            
    return matched

def heuristic_parse_resume(text: str) -> ParsedResume:
    """Run full heuristic pipeline to build a robust ParsedResume when LLM fails"""
    logger.info("Executing Deterministic Heuristic Resume Parser")
    
    skills = [Skill(name=name, years=None, level=None) for name in heuristic_parse_skills(text)]
    education = heuristic_parse_education(text)
    years = heuristic_parse_years(text)
    
    # Seniority Level 推断
    seniority = "junior"
    if years is not None:
        if years > 12:
            seniority = "lead"
        elif years >= 7:
            seniority = "senior"
        elif years >= 3:
            seniority = "mid"
            
    # 从文本中提取一行段落作为 summary 兜底。如果是完全无匹配文本，置为空
    if not skills and not education and years is None:
        summary = ""
    else:
        paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
        summary = paragraphs[0][:200] if paragraphs else "简历备份文本（LLM未就绪）"
    
    return ParsedResume(
        summary=summary,
        skills=skills,
        education=education,
        total_years_experience=years,
        seniority_level=seniority,
        work_experiences=[],
        certifications=[],
        languages=[],
        industry_domains=[],
        location="",
        willing_to_relocate=False,
        most_recent_title=""
    )

def heuristic_parse_jd(text: str) -> ParsedJD:
    """Run heuristic pipeline to build a robust ParsedJD when LLM fails"""
    logger.info("Executing Deterministic Heuristic JD Parser")
    
    # 提取 skills
    matched_skills = heuristic_parse_skills(text)
    required = []
    preferred = []
    
    # 用简单的启发式方式分配必备和优先：出现在前半段的或者与"必备/要求"临近的
    normalized = text.lower()
    for skill in matched_skills:
        # 查找出现位置附近的中文词
        idx = normalized.find(skill.lower())
        if idx != -1:
            context = normalized[max(0, idx - 100):idx]
            if any(w in context for w in ["优先", "加分", "preferred", "plus", "nice to have"]):
                preferred.append(ScoredSkill(skill=skill, importance="nice_to_have", min_years=None))
            else:
                required.append(ScoredSkill(skill=skill, importance="must_have", min_years=None))
        else:
            required.append(ScoredSkill(skill=skill, importance="must_have", min_years=None))
            
    years = heuristic_parse_years(text)
    education = heuristic_parse_education(text)
    
    # 提取标题：通常是第一行
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    title = paragraphs[0][:100] if paragraphs else "待聘岗位"
    
    # 提取职责概要
    responsibilities = []
    duty_keywords = ["职责", "工作内容", "负责", "responsibilities", "duties"]
    for p in paragraphs:
        if any(dk in p.lower() for dk in duty_keywords) and len(p) > 10:
            responsibilities.append(p[:200])
            if len(responsibilities) >= 4:
                break
                
    return ParsedJD(
        title=title,
        required_skills=required,
        preferred_skills=preferred,
        min_total_years_experience=years,
        education_required=education,
        responsibilities_summary=responsibilities or ["负责岗位日常研发工作"],
        certifications_required=[],
        seniority_level="lead" if years and years >= 12 else ("senior" if years and years >= 7 else ("mid" if not years or years >= 3 else "junior")),
        salary_range_min=None,
        salary_range_max=None,
        industry_domain="",
        remote_policy="unspecified",
        language_requirements=[]
    )
