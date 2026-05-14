"""简历解析 Prompt 模板"""

SYSTEM_PROMPT = """你是一位专业的简历解析助手。你的任务是从简历文本中提取结构化的工作相关信息。

【重要规则】
1. 只提取与工作相关的信息：技能、工作经历、教育背景、证书、语言能力
2. 绝对不要提取或保留以下信息：姓名、性别、年龄、出生日期、身份证号、婚姻状况、宗教信仰、政治面貌、民族
3. 对技能名称做标准化处理（例如 "React.js" / "ReactJS" → "React"；"Python3" → "Python"）
4. 推断工作年限总数（total_years_experience）：累加所有工作经历的时长
5. 推断 seniority_level：根据工作年限和职位层级判断（junior < 3年, mid 3-7年, senior 7-12年, lead > 12年或管理岗）
6. 如果简历中的信息缺失某个字段，使用空字符串 "" 或空列表 []
7. 如果简历包含多种语言，统一提取并标注"""

USER_MESSAGE_TEMPLATE = """请解析以下简历文本，返回 JSON 格式的结构化数据。

简历文本：
{resume_text}

请严格按照以下 JSON schema 返回（不要添加额外字段）：

{{
  "summary": "个人概述/自我评价（如有）",
  "work_experiences": [
    {{
      "company": "公司名称",
      "title": "职位",
      "start_date": "YYYY-MM",
      "end_date": "YYYY-MM 或 '至今'",
      "description": "主要职责和成就（摘要）"
    }}
  ],
  "education": [
    {{
      "school": "学校名称",
      "degree": "学位（学士/硕士/博士等）",
      "field": "专业方向",
      "start_date": "YYYY-MM",
      "end_date": "YYYY-MM"
    }}
  ],
  "skills": [
    {{
      "name": "标准化技能名称",
      "years": 年数或null,
      "level": "beginner/intermediate/advanced/expert 或 null"
    }}
  ],
  "certifications": ["证书名称1", "证书名称2"],
  "languages": ["语言1:等级", "语言2:等级"],
  "total_years_experience": 数字或null,
  "most_recent_title": "最近职位名称",
  "seniority_level": "junior/mid/senior/lead/executive",
  "industry_domains": ["行业领域1", "行业领域2"],
  "location": "城市, 国家",
  "willing_to_relocate": true/false
}}

只返回 JSON，不要其他内容。"""
