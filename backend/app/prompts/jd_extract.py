"""JD 解析 Prompt 模板"""

SYSTEM_PROMPT = """你是一位专业的招聘需求分析助手。你的任务是从职位描述（JD）中提取结构化的需求信息。

【重要规则】
1. 准确区分"必备技能"（must_have）和"加分项/优先考虑"（nice_to_have）
2. 技能名称做标准化处理（例如 "React.js" / "ReactJS" → "React"）
3. 如果 JD 中包含薪资范围，提取具体数字
4. 如果 JD 中包含学历要求，准确提取
5. 如果 JD 中未提及某字段，使用空字符串或空列表
6. JD 可能为中文或英文，请保持原始语言输出"""

USER_MESSAGE_TEMPLATE = """请解析以下职位描述（JD），返回 JSON 格式的结构化数据。

JD 文本：
{jd_text}

请严格按照以下 JSON schema 返回：

{{
  "title": "职位名称",
  "department": "部门",
  "location": "工作地点",
  "required_skills": [
    {{"skill": "技能名称", "importance": "must_have", "min_years": 年数或null}}
  ],
  "preferred_skills": [
    {{"skill": "技能名称", "importance": "nice_to_have", "min_years": 年数或null}}
  ],
  "min_total_years_experience": 数字或null,
  "education_required": [
    {{"school": "", "degree": "学士/硕士/博士", "field": "专业方向", "start_date": "", "end_date": ""}}
  ],
  "certifications_required": ["证书名称"],
  "seniority_level": "junior/mid/senior/lead/executive",
  "salary_range_min": 数字或null,
  "salary_range_max": 数字或null,
  "responsibilities_summary": ["职责要点1", "职责要点2"],
  "industry_domain": "行业领域",
  "remote_policy": "on_site/hybrid/remote/unspecified",
  "language_requirements": ["语言要求1", "语言要求2"]
}}

只返回 JSON，不要其他内容。"""
