"""
Generate Agent_TA comprehensive Chinese manual as PDF.
Uses fpdf2 with embedded Chinese fonts.
"""
from fpdf import FPDF
from pathlib import Path
import textwrap

PROJECT_ROOT = Path(__file__).parent.parent
DIAGRAMS_DIR = Path(__file__).parent / "diagrams"
OUTPUT_DIR = Path(__file__).parent.parent / "docs"
OUTPUT_DIR.mkdir(exist_ok=True)

# Font paths (Windows)
FONT_BODY = "C:/Windows/Fonts/simhei.ttf"         # SimHei for body text
FONT_BOLD = "C:/Windows/Fonts/simhei.ttf"          # SimHei for bold (faux bold)
FONT_HEADING = "C:/Windows/Fonts/simhei.ttf"        # SimHei for headings
FONT_MONO = "C:/Windows/Fonts/simhei.ttf"           # SimHei for code (Chinese compatible)


class ManualPDF(FPDF):
    """Custom PDF with header, footer, and Chinese font support."""

    def __init__(self):
        super().__init__("P", "mm", "A4")
        self.set_auto_page_break(True, 25)

        # Register fonts
        self.add_font("CJK", "", FONT_BODY)
        self.add_font("CJK", "B", FONT_BOLD)
        self.add_font("CJKH", "", FONT_HEADING)
        self.add_font("Mono", "", FONT_MONO)

        # Colors
        self.colors = {
            "primary":   (41, 128, 185),   # Blue
            "secondary": (52, 73, 94),     # Dark gray
            "accent":    (231, 76, 60),    # Red
            "green":     (39, 174, 96),    # Green
            "orange":    (230, 126, 34),   # Orange
            "light_bg":  (236, 240, 241),  # Light gray
            "code_bg":   (245, 245, 245),  # Code background
            "text":      (44, 62, 80),     # Dark text
            "muted":     (127, 140, 141),  # Muted text
        }

        self.chapter_title = ""
        self.page_has_chapter_title = True

    # ── Header / Footer ───────────────────────────────────────

    def header(self):
        if self.page_no() == 1:
            return  # Cover page handled separately
        self.set_font("CJK", "", 7.5)
        self.set_text_color(*self.colors["muted"])
        h = "Agent_TA — HR 人才招聘智能助手"
        if self.chapter_title:
            h += f"  |  {self.chapter_title}"
        self.cell(0, 6, h, align="L")
        self.cell(0, 6, f"第 {self.page_no()} 页", align="R", new_x="LMARGIN", new_y="NEXT")
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-18)
        self.set_font("CJK", "", 7)
        self.set_text_color(*self.colors["muted"])
        self.cell(0, 8, "Agent_TA 中文介绍与操作手册", align="C")

    # ── Layout helpers ─────────────────────────────────────────

    def chapter_heading(self, num, title):
        """Chapter heading with number and title."""
        self.chapter_title = f"第{num}章 {title}"
        self.set_font("CJKH", "", 22)
        self.set_text_color(*self.colors["primary"])
        self.cell(0, 10, f"第{num}章", align="L", new_x="LMARGIN", new_y="NEXT")
        self.set_font("CJK", "B", 16)
        self.set_text_color(*self.colors["secondary"])
        self.cell(0, 8, title, align="L", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        self._rule()
        self.ln(5)

    def section_heading(self, title):
        self.ln(3)
        self.set_font("CJK", "B", 13)
        self.set_text_color(*self.colors["primary"])
        self.cell(0, 8, title, align="L", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def sub_heading(self, title):
        self.set_font("CJK", "B", 11)
        self.set_text_color(*self.colors["secondary"])
        self.cell(0, 7, title, align="L", new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def body(self, text):
        self.set_x(self.l_margin)
        self.set_font("CJK", "", 10)
        self.set_text_color(*self.colors["text"])
        self.multi_cell(self.w - self.l_margin - self.r_margin, 6.2, text, align="L")
        self.ln(1)

    def body_bold(self, text):
        self.set_x(self.l_margin)
        self.set_font("CJK", "B", 10)
        self.set_text_color(*self.colors["text"])
        self.multi_cell(self.w - self.l_margin - self.r_margin, 6.2, text, align="L")
        self.ln(1)

    def bullet(self, text, indent=8):
        self.set_x(self.l_margin)
        self.set_font("CJK", "", 10)
        self.set_text_color(*self.colors["text"])
        self.cell(indent, 6, "")
        bullet_char = ">"
        self.cell(5, 6, bullet_char)
        bw = self.w - self.l_margin - self.r_margin - indent - 5
        self.multi_cell(bw, 6.2, text, align="L")

    def numbered(self, num, text, indent=8):
        self.set_x(self.l_margin)
        self.set_font("CJK", "", 10)
        self.set_text_color(*self.colors["text"])
        self.cell(indent, 6, "")
        self.set_font("CJK", "B", 10)
        self.cell(8, 6, f"{num}.")
        self.set_font("CJK", "", 10)
        bw = self.w - self.l_margin - self.r_margin - indent - 8
        self.multi_cell(bw, 6.2, text, align="L")

    def code_block(self, code_text):
        """Render a code block with monospace font and light background."""
        self.ln(2)
        x = self.get_x()
        y = self.get_y()

        # Measure block height
        lines = code_text.split("\n")
        line_h = 5
        block_h = len(lines) * line_h + 6
        block_w = self.w - self.l_margin - self.r_margin

        # Background
        self.set_fill_color(*self.colors["code_bg"])
        self.rect(self.l_margin, y, block_w, block_h, "F")

        # Border
        self.set_draw_color(*self.colors["muted"])
        self.rect(self.l_margin, y, block_w, block_h, "D")

        # Text
        self.set_font("Mono", "", 7.5)
        self.set_text_color(*self.colors["text"])
        self.set_xy(self.l_margin + 4, y + 3)
        for line in lines:
            self.cell(0, line_h, line, new_x="LMARGIN", new_y="NEXT")
            self.set_x(self.l_margin + 4)

        self.set_xy(self.l_margin, y + block_h + 3)
        self.ln(2)

    def inline_code(self, text):
        """Inline code styling."""
        self.set_font("Mono", "", 9)
        self.set_text_color(*self.colors["accent"])
        self.cell(self.get_string_width(text) + 2, 6, text)
        self.set_font("CJK", "", 10)
        self.set_text_color(*self.colors["text"])

    def image_centered(self, path, max_w=170):
        """Insert an image centered on the page."""
        self.ln(3)
        img = self.image(str(path), x=None, w=max_w)
        self.ln(3)

    def _rule(self):
        self.set_draw_color(*self.colors["primary"])
        self.set_line_width(0.4)
        y = self.get_y()
        self.line(self.l_margin, y, self.w - self.r_margin, y)
        self.set_line_width(0.2)
        self.set_draw_color(0, 0, 0)

    def info_box(self, title, text, color=None):
        """A colored info/tip/warning box."""
        if color is None:
            color = self.colors["primary"]
        self.ln(2)
        save_x = self.get_x()
        y0 = self.get_y()

        # Measure text height
        self.set_font("CJK", "", 9)
        # Rough estimate
        lines = len(text) // 80 + text.count("\n") + 3
        box_h = 10 + lines * 5.5
        box_w = self.w - self.l_margin - self.r_margin

        # Colored left bar
        self.set_fill_color(*color)
        self.rect(self.l_margin, y0, 3, box_h, "F")

        # Background
        self.set_fill_color(*self.colors["light_bg"])
        self.rect(self.l_margin + 3, y0, box_w - 3, box_h, "F")

        # Title
        self.set_xy(self.l_margin + 9, y0 + 4)
        self.set_font("CJK", "B", 10)
        self.set_text_color(*color)
        self.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")

        # Content
        self.set_xy(self.l_margin + 9, self.get_y() + 1)
        self.set_font("CJK", "", 9)
        self.set_text_color(*self.colors["text"])
        self.multi_cell(box_w - 18, 5.5, text)

        self.set_xy(self.l_margin, y0 + box_h + 3)
        self.ln(2)

    def table(self, headers, rows, col_widths=None):
        """Simple bordered table."""
        if col_widths is None:
            col_widths = [self.w / len(headers)] * len(headers)
        total_w = sum(col_widths)

        # Header
        self.set_fill_color(*self.colors["primary"])
        self.set_text_color(255, 255, 255)
        self.set_font("CJK", "B", 9)
        self.set_draw_color(*self.colors["primary"])
        for i, h in enumerate(headers):
            self.cell(col_widths[i], 8, h, border=1, fill=True, align="C")
        self.ln()

        # Rows
        self.set_draw_color(200, 200, 200)
        for ri, row in enumerate(rows):
            if ri % 2 == 0:
                self.set_fill_color(252, 252, 252)
            else:
                self.set_fill_color(255, 255, 255)
            self.set_text_color(*self.colors["text"])
            self.set_font("CJK", "", 8.5)
            for i, cell in enumerate(row):
                self.cell(col_widths[i], 7, str(cell), border=1, fill=True, align="C")
            self.ln()
        self.ln(3)


# ═══════════════════════════════════════════════════════════════
# Cover Page
# ═══════════════════════════════════════════════════════════════
def draw_cover(pdf):
    pdf.add_page()
    pdf.ln(30)

    # Title block
    pdf.set_fill_color(*pdf.colors["primary"])
    pdf.rect(pdf.l_margin, pdf.get_y(), pdf.w - pdf.l_margin - pdf.r_margin, 70, "F")

    pdf.set_xy(pdf.l_margin, pdf.get_y() + 14)
    pdf.set_font("CJKH", "", 32)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 14, "Agent_TA", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("CJK", "B", 18)
    pdf.cell(0, 10, "HR 人才招聘智能助手", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("CJK", "", 12)
    pdf.cell(0, 8, "完整介绍与操作手册", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(20)

    # Meta info
    pdf.set_font("CJK", "", 11)
    pdf.set_text_color(*pdf.colors["secondary"])
    meta_lines = [
        f"版本：0.1.0",
        f"后端：Python 3.12 + FastAPI + PostgreSQL (pgvector)",
        f"前端：React 18 + TypeScript + Mantine UI",
        f"AI 引擎：DeepSeek V4 Pro + BGE-M3 向量模型",
        "",
        f"文档生成日期：2026 年 5 月 13 日",
    ]
    for line in meta_lines:
        pdf.cell(0, 8, line, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(15)

    # TOC preview
    pdf.set_fill_color(*pdf.colors["light_bg"])
    pdf.rect(pdf.l_margin + 20, pdf.get_y(), pdf.w - pdf.l_margin - pdf.r_margin - 40, 92, "F")

    pdf.set_xy(pdf.l_margin + 30, pdf.get_y() + 6)
    pdf.set_font("CJK", "B", 13)
    pdf.set_text_color(*pdf.colors["primary"])
    pdf.cell(0, 8, "目  录", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    toc_items = [
        ("第 1 章", "项目概述"),
        ("第 2 章", "系统架构"),
        ("第 3 章", "核心功能"),
        ("第 4 章", "环境要求与安装部署"),
        ("第 5 章", "配置指南"),
        ("第 6 章", "界面操作指南"),
        ("第 7 章", "API 参考"),
        ("第 8 章", "数据流与匹配管线详解"),
        ("第 9 章", "PII 隐私保护机制"),
        ("第 10 章", "开发指南"),
        ("第 11 章", "常见问题与故障排除"),
    ]

    pdf.set_font("CJK", "", 10)
    pdf.set_text_color(*pdf.colors["text"])
    for num, title in toc_items:
        pdf.set_x(pdf.l_margin + 40)
        pdf.cell(20, 7, num, align="L")
        pdf.cell(0, 7, title, align="L", new_x="LMARGIN", new_y="NEXT")


# ═══════════════════════════════════════════════════════════════
# Chapter 1: Project Overview
# ═══════════════════════════════════════════════════════════════
def chapter1(pdf):
    pdf.add_page()
    pdf.chapter_heading("一", "项目概述")

    pdf.section_heading("1.1 什么是 Agent_TA")
    pdf.body(
        "Agent_TA 是一款基于大语言模型（LLM）和检索增强生成（RAG）技术的 AI 驱动 "
        "HR 人才招聘智能助手。它能够自动解析招聘需求（JD）和候选人简历，通过双路径 "
        "RAG 引擎实现精准的人岗匹配，帮助招聘团队大幅提升筛选效率与匹配质量。"
    )
    pdf.body(
        "系统采用前后端分离架构：后端基于 Python FastAPI 提供 RESTful API，前端使用 "
        "React + TypeScript + Mantine UI 构建现代化单页面应用。数据存储采用 PostgreSQL "
        "数据库，并利用 pgvector 扩展实现高性能向量检索。AI 能力由 DeepSeek V4 Pro "
        "大模型和本地运行的 BGE-M3 嵌入模型共同支撑。"
    )

    pdf.section_heading("1.2 解决的业务痛点")
    problems = [
        ("海量简历筛选效率低", "传统 HR 需要逐份阅读数十甚至上百份简历，耗时巨大。Agent_TA 在秒级完成候选人初筛和排序。"),
        ("人岗匹配依赖主观经验", "不同招聘人员对同一 JD 的理解可能不同，导致标准不一致。AI 匹配提供客观、可量化的评分体系。"),
        ("缺乏历史数据复用", "过去成功招聘案例的经验无法沉淀为组织知识。Agent_TA 通过历史标杆机制自动复用成功案例。"),
        ("简历隐私保护不足", "上传到第三方平台的简历存在 PII（个人身份信息）泄露风险。Agent_TA 内置 PII 检测、脱敏与加密机制。"),
    ]
    for title, desc in problems:
        pdf.bullet(f"{title}：{desc}")

    pdf.section_heading("1.3 核心亮点")
    highlights = [
        "双路径 RAG 匹配引擎：向量 + BM25 混合检索候选人，同时检索历史成功入职者作为标杆，双重保障匹配质量。",
        "PII 自动保护：姓名、邮箱、电话、地址自动检测并加密存储，AI 处理前自动脱敏。",
        "本地向量模型：BGE-M3 嵌入模型在本地 CPU 运行，无需额外 API 费用，数据不出服务器。",
        "双语国际化：前端支持中文/英文一键切换。",
        "Docker 一键部署：完整的 Docker Compose 编排，一条命令启动所有服务。",
    ]
    for h in highlights:
        pdf.bullet(h)


# ═══════════════════════════════════════════════════════════════
# Chapter 2: System Architecture
# ═══════════════════════════════════════════════════════════════
def chapter2(pdf):
    pdf.add_page()
    pdf.chapter_heading("二", "系统架构")

    pdf.section_heading("2.1 总体架构图")
    pdf.body("下图展示了 Agent_TA 的四层架构：前端层 → API 层 → 服务层 → 数据层。")
    pdf.image_centered(DIAGRAMS_DIR / "01_system_architecture.png", max_w=180)

    pdf.section_heading("2.2 技术栈总览")
    pdf.table(
        ["层级", "技术选型", "版本 / 说明"],
        [
            ["前端框架", "React + TypeScript", "React 18.3, TypeScript 5.7"],
            ["UI 组件库", "Mantine UI v7", "现代化 React 组件库"],
            ["构建工具", "Vite", "Vite 6.0, 开发端口 3000"],
            ["国际化", "i18next + react-i18next", "中 / 英文双语支持"],
            ["图标", "Tabler Icons React", "MIT 开源图标集"],
            ["后端框架", "FastAPI", "Python 3.12, ASGI"],
            ["ASGI 服务器", "Uvicorn", "端口 8000, 支持热重载"],
            ["ORM", "SQLAlchemy 2.0", "异步模式 (asyncpg 驱动)"],
            ["数据验证", "Pydantic v2", "请求/响应模型校验"],
            ["数据库", "PostgreSQL 16 + pgvector", "向量检索 + GIN 全文索引"],
            ["向量模型", "BGE-M3", "sentence-transformers, 本地 CPU 推理"],
            ["LLM API", "DeepSeek V4 Pro", "deepseek-chat 模型, httpx 客户端"],
            ["LLM 重试", "tenacity", "指数退避, 最多 3 次重试"],
            ["PDF 解析", "PyMuPDF (fitz)", "提取简历 PDF 文本"],
            ["DOCX 解析", "python-docx", "提取 Word 文档文本"],
            ["PII 加密", "cryptography (Fernet)", "AES-128-CBC 对称加密"],
            ["容器化", "Docker + Docker Compose", "db + api 双服务编排"],
            ["数据库迁移", "Alembic", "异步迁移支持"],
        ],
        col_widths=[42, 55, 78],
    )

    pdf.section_heading("2.3 项目目录结构")
    pdf.code_block(textwrap.dedent("""\
    Agent_TA/
    ├── backend/                    # Python FastAPI 后端
    │   ├── Dockerfile              # API 容器构建文件
    │   ├── requirements.txt        # Python 依赖列表
    │   ├── .env                    # 环境变量配置
    │   ├── alembic.ini             # 数据库迁移配置
    │   ├── alembic/
    │   │   └── env.py              # 异步迁移环境
    │   ├── db/
    │   │   └── init.sql            # PG 扩展初始化
    │   └── app/
    │       ├── main.py             # FastAPI 应用入口
    │       ├── config.py           # 应用配置 (pydantic-settings)
    │       ├── database.py         # 异步数据库会话
    │       ├── models/
    │       │   ├── db.py           # SQLAlchemy ORM 模型 (6 表)
    │       │   └── schemas.py      # Pydantic 请求/响应模型
    │       ├── api/routes/
    │       │   ├── resumes.py      # 简历 CRUD + 上传 + 解析
    │       │   ├── jds.py          # JD CRUD + 解析
    │       │   ├── matches.py      # 匹配引擎 (双路径 RAG)
    │       │   └── historical.py   # 历史入职记录
    │       ├── services/
    │       │   ├── parser.py       # 文档文本提取
    │       │   ├── embedding.py    # BGE-M3 嵌入服务
    │       │   ├── deepseek_client.py  # LLM API 客户端
    │       │   ├── search.py       # 混合检索 + 标杆检索
    │       │   └── pii.py          # PII 检测 + 加密
    │       └── prompts/
    │           ├── resume_extract.py   # 简历解析 Prompt
    │           ├── jd_extract.py       # JD 解析 Prompt
    │           └── match_rank.py       # 匹配排序 Prompt
    ├── frontend/                   # React TypeScript 前端
    │   ├── index.html
    │   ├── package.json
    │   ├── vite.config.ts          # Vite + API 代理
    │   └── src/
    │       ├── main.tsx            # React 入口
    │       ├── App.tsx             # 应用壳 (导航布局)
    │       ├── api.ts              # API 客户端
    │       ├── i18n/               # 中英文翻译
    │       └── pages/
    │           ├── JDPage.tsx      # 职位管理页
    │           ├── ResumePage.tsx  # 简历管理页
    │           └── MatchPage.tsx   # 人才匹配页
    ├── docker-compose.yml          # Docker 编排
    └── data/
        └── sample_jds/             # 示例 JD 数据"""))


# ═══════════════════════════════════════════════════════════════
# Chapter 3: Core Features
# ═══════════════════════════════════════════════════════════════
def chapter3(pdf):
    pdf.add_page()
    pdf.chapter_heading("三", "核心功能")

    # 3.1
    pdf.section_heading("3.1 简历智能解析")
    pdf.body(
        "用户上传 PDF、DOCX 或 TXT 格式的简历文件后，系统自动完成以下处理："
    )
    pdf.numbered(1, "文档提取：根据文件格式调用对应的解析器（PyMuPDF / python-docx / UTF-8 解码），提取原始文本。")
    pdf.numbered(2, "PII 检测与脱敏：自动识别姓名、邮箱、电话、地址等个人身份信息，将原始文本中的 PII 替换为占位符 "
                 "（如 [NAME_REDACTED]），确保发送给 AI 的文本不含隐私数据。")
    pdf.numbered(3, "DeepSeek 结构化解析：将脱敏后的简历文本发送给 DeepSeek LLM，提取结构化信息："
                 "个人总结、工作经历、教育背景、技能列表（含年限等级）、证书、语言能力、行业领域、"
                 "预估职级和工作年限。")
    pdf.numbered(4, "分块与向量化：将结构化简历按摘要、技能、工作经历等语义段分块，使用 BGE-M3 模型生成 "
                 "1024 维向量嵌入，存入 pgvector 的 HNSW 索引。")
    pdf.numbered(5, "PII 加密存储：原始 PII 使用 Fernet 对称加密后存入独立的 resume_pii 表，与主表物理隔离。")

    # 3.2
    pdf.section_heading("3.2 JD 智能解析")
    pdf.body(
        "招聘人员输入自然语言描述的职位需求后，DeepSeek LLM 自动提取以下结构化字段："
    )
    jd_fields = [
        "职位名称、部门、工作地点",
        "必备技能 (must_have) 与加分技能 (nice_to_have)，含重要性标记和年限要求",
        "学历要求（学位、专业）",
        "证书与资质要求",
        "薪资范围与远程办公政策",
        "语言能力要求",
        "核心职责列表",
    ]
    for f in jd_fields:
        pdf.bullet(f)

    pdf.body(
        "解析完成后，JD 文本同样进行分块和向量化，存入 jd_chunks 表，为后续匹配检索做好准备。"
    )

    # 3.3
    pdf.section_heading("3.3 双路径 RAG 人才匹配")
    pdf.body(
        "这是 Agent_TA 的核心功能，也是与传统简历筛选系统最大的区别所在。匹配引擎采用双路径并行检索架构："
    )
    pdf.sub_heading("路径一：候选人检索 (Candidate Retrieval)")
    pdf.body(
        "使用混合搜索策略：向量余弦相似度 (pgvector <=> 操作符) 与 BM25 全文搜索 "
        "(PostgreSQL plainto_tsquery + ts_rank) 的加权组合。默认权重 α=0.7（70% 向量 + 30% BM25），"
        "可兼顾语义匹配和关键词精确匹配。查询 resume_chunks 表后，按候选人聚合去重，取最高分，返回 Top-50。"
    )
    pdf.sub_heading("路径二：历史标杆检索 (Benchmark Retrieval)")
    pdf.body(
        "通过向量搜索 jd_chunks 表找到与当前 JD 最相似的历史 JD，然后通过 historical_hires 表关联查询"
        "这些历史 JD 下成功入职的候选人简历数据。这些「标杆」候选人的技能画像为 LLM 提供了宝贵的参考基准，"
        "帮助判断当前候选人与以往成功案例的匹配程度。"
    )
    pdf.sub_heading("LLM 排序与评估")
    pdf.body(
        "将当前 JD 需求、候选人列表、历史标杆数据组装为上下文，发送给 DeepSeek LLM。"
        "模型以「20 年资深招聘顾问」的角色对每位候选人给出：综合评分 (0-100)、匹配技能列表（含证据）、"
        "缺失技能、优势分析、不足之处、与历史标杆的对比评价。评分包含详细阈值说明 "
        "（90-100=完美匹配，85-89=优秀，70-84=良好，50-69=基本合格，40-49=勉强，0-39=不匹配）。"
    )
    pdf.body(
        "如果 LLM 调用失败（网络超时、API 错误等），系统自动降级为按检索分数排序，保证基本可用性。"
    )

    # 3.4
    pdf.section_heading("3.4 PII 隐私保护")
    pdf.body(
        "Agent_TA 从设计之初就内置了完整的 PII 保护机制，确保候选人隐私数据在整个处理流程中安全可控："
    )
    pii_features = [
        "自动检测：基于正则表达式匹配邮箱、电话（中国 + 美国格式），基于启发式规则识别姓名。",
        "上传时脱敏：简历文本在发送给 DeepSeek 之前，PII 被替换为 [NAME_REDACTED] 等占位符。",
        "加密存储：原始 PII 使用 Fernet (AES-128-CBC) 对称加密，密钥从环境变量派生。",
        "物理隔离：加密后的 PII 存储在独立的 resume_pii 表中，与主 resumes 表通过外键关联。",
        "按需访问：列表接口默认不返回 PII；详情接口需显式传参 show_pii=true 才解密返回。",
    ]
    for f in pii_features:
        pdf.bullet(f)


# ═══════════════════════════════════════════════════════════════
# Chapter 4: Environment & Deployment
# ═══════════════════════════════════════════════════════════════
def chapter4(pdf):
    pdf.add_page()
    pdf.chapter_heading("四", "环境要求与安装部署")

    pdf.section_heading("4.1 环境要求")
    pdf.table(
        ["组件", "最低要求", "推荐配置"],
        [
            ["操作系统", "Windows 10+ / macOS 12+ / Linux", "Ubuntu 22.04+ / macOS 14+"],
            ["CPU", "4 核 (BGE-M3 本地推理)", "8 核+"],
            ["内存", "8 GB (含 1GB 模型加载)", "16 GB+"],
            ["磁盘", "5 GB (不含 Docker 镜像)", "20 GB+ (含镜像和模型缓存)"],
            ["Python", "3.11+", "3.12"],
            ["Node.js", "18+", "20 LTS"],
            ["Docker", "24+", "27+ with Docker Compose v2"],
            ["PostgreSQL", "16 (含 pgvector 扩展)", "16 (Docker 提供)"],
        ],
        col_widths=[35, 70, 70],
    )

    pdf.section_heading("4.2 Docker Compose 部署（推荐）")
    pdf.body("这是最简便的部署方式，一条命令启动所有服务：")
    pdf.numbered(1, "克隆项目并进入目录。")
    pdf.numbered(2, "配置 DeepSeek API Key（参见第 5 章）。")
    pdf.code_block(textwrap.dedent("""\
    # 1. 配置 API Key
    cd backend
    cp .env.example .env   # 如果存在模板文件
    # 编辑 .env，填入 DEEPSEEK_API_KEY=sk-xxxxxxxx

    # 2. 启动所有服务
    cd ..
    docker compose up -d

    # 3. 验证服务状态
    docker compose ps
    curl http://localhost:8000/api/health"""))

    pdf.numbered(3, "服务启动后：后端 API http://localhost:8000，前端 http://localhost:3000（需单独启动前端或构建生产版本）。")

    pdf.info_box("提示",
        "docker-compose.yml 中定义了两个服务：db（PostgreSQL 16 + pgvector，端口 5432）"
        "和 api（FastAPI 后端，端口 8000）。api 服务依赖 db 的健康检查通过后才会启动。"
        "init.sql 脚本会自动创建 pgvector 和 pg_trgm 扩展。",
        pdf.colors["primary"])

    pdf.section_heading("4.3 手动部署")
    pdf.sub_heading("4.3.1 数据库准备")
    pdf.code_block(textwrap.dedent("""\
    # 启动 PostgreSQL 容器
    docker run -d --name agent-ta-db \\
      -e POSTGRES_USER=agent_ta \\
      -e POSTGRES_PASSWORD=agent_ta_dev \\
      -e POSTGRES_DB=agent_ta \\
      -p 5432:5432 \\
      pgvector/pgvector:pg16

    # 执行初始化 SQL
    docker exec -i agent-ta-db psql -U agent_ta -d agent_ta < backend/db/init.sql"""))

    pdf.sub_heading("4.3.2 后端启动")
    pdf.code_block(textwrap.dedent("""\
    cd backend
    pip install -r requirements.txt

    # 配置 .env (详见第 5 章)

    # 启动服务 (开发模式)
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

    # 启动服务 (生产模式)
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4"""))

    pdf.sub_heading("4.3.3 前端启动")
    pdf.code_block(textwrap.dedent("""\
    cd frontend
    npm install
    npm run dev        # 开发模式，端口 3000

    # 生产构建
    npm run build      # 输出到 dist/"""))


# ═══════════════════════════════════════════════════════════════
# Chapter 5: Configuration Guide
# ═══════════════════════════════════════════════════════════════
def chapter5(pdf):
    pdf.add_page()
    pdf.chapter_heading("五", "配置指南")

    pdf.section_heading("5.1 环境变量一览")
    pdf.body("后端配置通过 backend/.env 文件管理，使用 pydantic-settings 自动加载。以下是完整配置项：")
    pdf.table(
        ["变量名", "默认值", "说明"],
        [
            ["DATABASE_URL", "postgresql+asyncpg://agent_ta:agent_ta_dev@localhost:5432/agent_ta", "PostgreSQL 异步连接串"],
            ["DEEPSEEK_API_KEY", "(必填)", "DeepSeek API 密钥，从 platform.deepseek.com 获取"],
            ["DEEPSEEK_BASE_URL", "https://api.deepseek.com", "DeepSeek API 基础地址"],
            ["DEEPSEEK_MODEL", "deepseek-chat", "使用的模型标识符"],
            ["EMBEDDING_MODEL_NAME", "BAAI/bge-m3", "本地嵌入模型名称（HuggingFace ID）"],
            ["EMBEDDING_DIM", "1024", "向量维度（BGE-M3 输出维度）"],
            ["TOP_K_CANDIDATES", "50", "候选人检索最大返回数"],
            ["TOP_K_BENCHMARKS", "5", "历史标杆最大返回数"],
            ["HYBRID_ALPHA", "0.7", "混合搜索中向量相似度权重 (1-α 为 BM25 权重)"],
            ["PII_ENCRYPTION_KEY", "dev-only-change-in-production-32bytes!", "PII 加密密钥基础字符串（生产环境务必更换）"],
        ],
        col_widths=[48, 58, 69],
    )

    pdf.section_heading("5.2 获取 DeepSeek API Key")
    pdf.numbered(1, "访问 DeepSeek 开放平台：https://platform.deepseek.com")
    pdf.numbered(2, "注册并登录账号。")
    pdf.numbered(3, "进入「API Keys」页面，点击「创建新的 API Key」。")
    pdf.numbered(4, "复制生成的 Key（以 sk- 开头），填入 backend/.env 的 DEEPSEEK_API_KEY 字段。")

    pdf.info_box("安全提醒",
        "切勿将 API Key 提交到 Git 仓库。backend/.env 已被 .gitignore 排除。"
        "生产环境建议通过环境变量或 Secret 管理服务注入。",
        pdf.colors["accent"])

    pdf.section_heading("5.3 数据库配置")
    pdf.body(
        "PostgreSQL 数据库必须启用 pgvector 和 pg_trgm 扩展。Docker 部署会自动通过 db/init.sql 完成。"
        "如果使用外部 PostgreSQL，需要手动执行："
    )
    pdf.code_block("CREATE EXTENSION IF NOT EXISTS vector;\nCREATE EXTENSION IF NOT EXISTS pg_trgm;")

    pdf.section_heading("5.4 PII 加密密钥配置")
    pdf.body(
        "生产环境必须更换 PII_ENCRYPTION_KEY。该密钥用于生成 Fernet 加密密钥。"
        "注意：更换密钥后，之前加密的 PII 数据将无法解密，因此请在系统首次上线前确定密钥并妥善保管。"
    )
    pdf.code_block(textwrap.dedent("""\
    # 生成安全的随机密钥
    python -c "import secrets; print(secrets.token_hex(32))"

    # 将输出填入 backend/.env
    PII_ENCRYPTION_KEY=your-generated-64-character-hex-string"""))


# ═══════════════════════════════════════════════════════════════
# Chapter 6: UI Operation Guide
# ═══════════════════════════════════════════════════════════════
def chapter6(pdf):
    pdf.add_page()
    pdf.chapter_heading("六", "界面操作指南")

    pdf.body(
        "Agent_TA 前端提供三个核心页面，通过左侧导航栏切换：职位管理、简历管理、人才匹配。"
        "界面默认语言为中文，可通过语言切换器切换为英文。"
    )

    pdf.section_heading("6.1 职位管理 (JD Management)")
    pdf.body("本页面用于创建和管理招聘岗位的职位描述。")
    pdf.sub_heading("查看 JD 列表")
    pdf.body(
        "进入页面后，系统自动加载所有 JD，以表格形式展示。表格包含以下列："
        "职位名称、部门、地点、状态（开放/关闭）、创建时间。"
        "支持分页浏览，每页默认显示 10 条记录。"
    )
    pdf.sub_heading("创建 JD")
    pdf.numbered(1, "点击右上角的「创建 JD」按钮，弹出创建对话框。")
    pdf.numbered(2, "填写职位名称、部门、工作地点。")
    pdf.numbered(3, "在文本区域粘贴完整的职位描述原文（支持中英文）。")
    pdf.numbered(4, "点击「提交」，系统自动调用 DeepSeek LLM 解析 JD 文本，提取结构化需求信息。")
    pdf.numbered(5, "解析完成后，JD 出现在列表中，同时生成向量嵌入供后续匹配使用。")
    pdf.sub_heading("查看 JD 详情")
    pdf.body(
        "点击表格中的任意 JD 行，弹出详情模态框。详情页展示 AI 解析后的结构化信息："
        "必备技能（红色标签）和加分技能（蓝色标签）、经验年限要求、学历要求、核心职责列表等。"
    )

    pdf.section_heading("6.2 简历管理 (Resume Management)")
    pdf.body("本页面用于上传候选人和管理简历库。")
    pdf.sub_heading("上传简历")
    pdf.numbered(1, "点击右上角的「上传简历」按钮，弹出文件选择器。")
    pdf.numbered(2, "选择 PDF、DOCX 或 TXT 格式的简历文件（支持单个文件上传）。")
    pdf.numbered(3, "系统自动完成文本提取 → PII 检测脱敏 → DeepSeek 结构化解析 → 向量化入库。")
    pdf.numbered(4, "上传成功后，简历出现在列表中。如文件已存在（基于 SHA-256 去重），系统会提示重复。")
    pdf.sub_heading("查看简历详情")
    pdf.body(
        "点击简历行弹出详情模态框，展示以下结构化信息：个人概述、工作经历（公司/职位/时间/描述）、"
        "技能列表（含年限和熟练等级）、教育背景、证书、语言能力、预估职级（初级/中级/高级/"
        "负责人/高管，以不同颜色标签区分）、工作地点等。"
    )
    pdf.body(
        "默认不显示 PII（姓名、邮箱、电话、地址）。如需查看，可点击「显示 PII」开关。"
    )
    pdf.sub_heading("更新简历状态")
    pdf.body(
        "在简历详情页底部，可以将简历标记为「候选人」「已入职」或「已拒绝」。"
        "标记为「已入职」后，可将该简历关联到对应 JD 创建历史入职记录。"
    )

    pdf.section_heading("6.3 人才匹配 (Talent Matching)")
    pdf.body("这是 Agent_TA 最核心的操作页面，用于执行 AI 驱动的人岗匹配。")
    pdf.sub_heading("执行匹配")
    pdf.numbered(1, "从页面顶部的下拉框中选择一个目标 JD。")
    pdf.numbered(2, "点击「开始匹配」按钮。")
    pdf.numbered(3, "系统显示「匹配中…」加载状态。整个过程包括：双路径检索（候选人 + 历史标杆）"
                 "→ DeepSeek LLM 排序评估 → 存储结果。通常耗时 5-15 秒。")
    pdf.numbered(4, "完成后展示匹配结果。")
    pdf.sub_heading("理解匹配结果")
    pdf.body("每位候选人的匹配结果卡片包含以下信息：")
    result_items = [
        "排名和综合评分（0-100，颜色编码：绿色 ≥85、青色 ≥70、黄色 ≥50、红色 <50）。",
        "匹配技能列表（展开可查看每项技能的具体证据和匹配置信度）。",
        "缺失技能列表（候选人尚不具备的 JD 关键要求）。",
        "优势分析（候选人的突出优点）。",
        "不足之处（需要关注的差距）。",
        "历史标杆对比（与过去成功入职者的相似度和比较分析）。",
    ]
    for item in result_items:
        pdf.bullet(item)

    pdf.info_box("操作提示",
        "匹配结果会自动保存到数据库（match_results 表），可通过 API 查询历史匹配记录。"
        "建议在简历库中积累足够数量的候选人简历（建议 20+ 份）后再使用匹配功能，以获得更准确的排序效果。",
        pdf.colors["green"])


# ═══════════════════════════════════════════════════════════════
# Chapter 7: API Reference
# ═══════════════════════════════════════════════════════════════
def chapter7(pdf):
    pdf.add_page()
    pdf.chapter_heading("七", "API 参考")

    pdf.section_heading("7.1 API 端点总览")
    pdf.body(
        "所有 API 端点的基础 URL 为 http://localhost:8000/api。系统共提供 13 个 REST 端点，"
        "按功能分为五个模块。每个请求和响应的数据格式均为 JSON（文件上传使用 multipart/form-data）。"
    )
    pdf.image_centered(DIAGRAMS_DIR / "04_api_endpoints.png", max_w=175)

    pdf.section_heading("7.2 简历管理 API — /api/resumes")
    pdf.sub_heading("POST /api/resumes/upload")
    pdf.body("上传简历文件。Content-Type: multipart/form-data，字段名 file。")
    pdf.body("支持格式：.pdf, .docx, .txt。最大文件大小：10MB（可在代码中调整）。")
    pdf.body("成功响应 (200)：返回 ResumeUploadResponse，包含 resume_id、解析置信度、结构化数据。")
    pdf.body("409 冲突：同一文件（SHA-256 哈希相同）已存在。")

    pdf.sub_heading("GET /api/resumes")
    pdf.body("分页获取简历列表。Query 参数：page (默认 1)、page_size (默认 10)、status (默认 candidate)。")
    pdf.body("返回 ResumeBrief[]，不含 PII 和原始文本。")

    pdf.sub_heading("GET /api/resumes/{resume_id}")
    pdf.body("获取简历详情。Query 参数：show_pii (默认 false)，设为 true 时解密并返回 PII 数据。")

    pdf.sub_heading("PATCH /api/resumes/{resume_id}/status")
    pdf.body("更新简历状态。Request Body：{\"status\": \"hired\"}。可选值：candidate / hired / rejected。")

    pdf.section_heading("7.3 职位管理 API — /api/jds")
    pdf.sub_heading("POST /api/jds/create")
    pdf.body("创建 JD。Request Body：{\"title\": \"...\", \"raw_text\": \"...\", \"department\": \"...\", \"location\": \"...\"}。")
    pdf.body("系统自动调用 DeepSeek 解析 raw_text 并生成向量嵌入。")

    pdf.sub_heading("GET /api/jds")
    pdf.body("分页获取 JD 列表。Query 参数：page、page_size、status (默认 open)。")

    pdf.sub_heading("GET /api/jds/{jd_id}")
    pdf.body("获取 JD 详情，包含结构化解析结果。")

    pdf.section_heading("7.4 人才匹配 API — /api/match")
    pdf.sub_heading("POST /api/match")
    pdf.body("执行双路径 RAG 匹配。Request Body：{\"jd_id\": \"uuid\"}。")
    pdf.body("这是系统的核心 API，执行完整的匹配管线：加载 JD → 向量编码 → 双路径检索 "
             "→ DeepSeek LLM 排序 → 存储结果。响应时间通常 5-15 秒。")
    pdf.body("成功响应包含：matched_jd 信息、benchmark_summary、ranked_candidates 数组"
             "（每位候选人的排名、评分、匹配/缺失技能、优劣势、标杆对比）。")

    pdf.sub_heading("GET /api/match/{match_id}")
    pdf.body("获取历史匹配结果（从 match_results 表读取）。")

    pdf.section_heading("7.5 历史记录 API — /api/historical-hires")
    pdf.sub_heading("POST /api/historical-hires")
    pdf.body("记录一次成功的入职案例。Request Body：{\"jd_id\": \"...\", \"resume_id\": \"...\", "
             "\"hire_date\": \"2024-01-15\", \"performance_rating\": 5, \"source\": \"internal_referral\"}。")
    pdf.body("创建成功后，系统自动将对应简历状态更新为 hired。")

    pdf.sub_heading("GET /api/historical-hires")
    pdf.body("分页获取历史入职记录列表，自动 JOIN 查询关联的 JD 职位名称。")

    pdf.sub_heading("DELETE /api/historical-hires/{hh_id}")
    pdf.body("删除一条历史入职记录（不会删除关联的简历或 JD）。")

    pdf.section_heading("7.6 健康检查 — /api/health")
    pdf.body("GET /api/health — 返回 {\"status\": \"ok\"}，用于负载均衡器和监控系统探活。")


# ═══════════════════════════════════════════════════════════════
# Chapter 8: Data Flow & Matching Pipeline
# ═══════════════════════════════════════════════════════════════
def chapter8(pdf):
    pdf.add_page()
    pdf.chapter_heading("八", "数据流与匹配管线详解")

    pdf.section_heading("8.1 完整匹配管线流程")
    pdf.body(
        "以下流程图展示了从 JD 创建到匹配结果输出的完整数据流。理解这个流程对于"
        "诊断匹配效果问题和优化系统参数至关重要。"
    )
    pdf.image_centered(DIAGRAMS_DIR / "02_rag_pipeline.png", max_w=180)

    pdf.section_heading("8.2 各阶段详细说明")

    pdf.sub_heading("阶段 1：JD 解析与向量化")
    pdf.body(
        "当用户创建 JD 时，系统调用 DeepSeek LLM 将自然语言描述的职位需求解析为结构化 JSON。"
        "解析结果包含：职位名称、部门、地点、必备技能列表、加分技能列表、学历要求、工作年限、"
        "薪资范围等。随后，系统调用 _build_jd_chunks() 函数，将 JD 按语义分为："
        "全文块、需求摘要块（必备+加分技能合并）、职责描述块。每个块独立通过 BGE-M3 编码为 "
        "1024 维向量，存入 jd_chunks 表的 HNSW 索引。"
    )

    pdf.sub_heading("阶段 2：构建查询向量")
    pdf.body(
        "执行匹配时，系统调用 _build_jd_query_text() 构建查询文本：将 JD 标题和所有技能"
        "（必备+加分）拼接为一句话，例如「高级后端工程师 Python Django PostgreSQL Redis 微服务 Docker Kubernetes」。"
        "该文本通过 BGE-M3 编码为查询向量。"
    )

    pdf.sub_heading("阶段 3：双路径并行检索")
    pdf.body(
        "这是匹配管线的核心创新。两条检索路径同时执行："
    )
    pdf.bullet(
        "路径一 (search_candidates)：在 resume_chunks 表中执行混合搜索。"
        "SQL 查询使用加权评分公式：score = α × vector_similarity + (1-α) × ts_rank。"
        "向量相似度使用 pgvector 的 <=> (cosine distance) 操作符，利用 HNSW 索引加速。"
        "全文搜索使用 PostgreSQL 的 plainto_tsquery('english') + ts_rank 实现 BM25。"
        "结果按 resume_id 聚合，每位候选人取最高分 chunk，返回 Top-K（默认 50）。"
    )
    pdf.bullet(
        "路径二 (search_benchmarks)：三步检索流程。"
        "第一步：用 JD 向量在 jd_chunks 表中搜索最相似的历史 JD。"
        "第二步：通过 historical_hires 表 JOIN 查询这些历史 JD 下成功入职的简历 ID。"
        "第三步：从 resumes 表获取这些标杆简历的结构化数据。"
        "最多返回 Top-K 个标杆（默认 5 个）。"
    )

    pdf.sub_heading("阶段 4：LLM 排序与评估")
    pdf.body(
        "系统将三部分数据组装为 JSON 上下文：当前 JD 的结构化需求、历史标杆简历列表、"
        "候选人简历列表（含工作经历和技能摘要）。通过 match_rank.py 中的 Prompt 模板发送给 "
        "DeepSeek LLM。该 Prompt 精心设计了评分标准、反偏见规则和证据要求，"
        "确保排序结果的客观性和可解释性。"
    )

    pdf.sub_heading("阶段 5：结果存储与降级")
    pdf.body(
        "LLM 成功返回后，系统将完整的 MatchResult（含 JD ID、标杆 JD/简历 ID 列表、"
        "排序后的候选人数组）存入 match_results 表。如果 LLM 调用失败（网络超时、"
        "API 错误、JSON 解析失败），系统自动降级：按原始检索分数降序排列候选人，"
        "生成简化的匹配结果，不包含技能对比和标杆分析。"
    )

    pdf.section_heading("8.3 混合搜索参数调优")
    pdf.body(
        "HYBRID_ALPHA 是影响匹配质量的关键参数，可通过 .env 文件调整："
    )
    pdf.table(
        ["α 值", "向量权重", "BM25 权重", "适用场景"],
        [
            ["1.0", "100%", "0%", "纯语义匹配，适合概念性岗位描述"],
            ["0.7 (默认)", "70%", "30%", "推荐值，兼顾语义和精确匹配"],
            ["0.5", "50%", "50%", "关键词匹配重要的场景（如特定技术栈）"],
            ["0.3", "30%", "70%", "精确术语匹配为主（如医疗、法律领域）"],
            ["0.0", "0%", "100%", "纯关键词检索"],
        ],
        col_widths=[28, 32, 32, 83],
    )


# ═══════════════════════════════════════════════════════════════
# Chapter 9: PII Protection
# ═══════════════════════════════════════════════════════════════
def chapter9(pdf):
    pdf.add_page()
    pdf.chapter_heading("九", "PII 隐私保护机制")

    pdf.section_heading("9.1 设计原则")
    pdf.body(
        "Agent_TA 遵循「默认隐私」和「最小数据暴露」原则。系统在简历上传的第一时间即介入"
        "PII 保护，确保隐私数据在后续所有处理环节（AI 解析、检索、展示）中均受到保护。"
    )

    pdf.section_heading("9.2 PII 检测机制")
    pdf.body("PII 检测由 pii.py 中的 PIIService 类实现，覆盖以下四类个人信息：")
    pdf.table(
        ["PII 类型", "检测方法", "检测模式"],
        [
            ["邮箱", "正则表达式", r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"],
            ["手机号 (中国)", "正则表达式", r"1[3-9]\d{9}"],
            ["电话 (美国)", "正则表达式", r"(\+1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}"],
            ["姓名", "启发式规则", "简历首行短文本，排除已知标题关键词和邮箱/电话"],
        ],
        col_widths=[35, 40, 100],
    )

    pdf.section_heading("9.3 脱敏与加密流程")
    pdf.body("完整的 PII 处理流程如下：")
    pdf.numbered(1, "简历文本提取后，立即调用 redact_pii() 方法检测 PII。")
    pdf.numbered(2, "原始文本中的 PII 被替换为占位符：")
    pdf.code_block(textwrap.dedent("""\
    原始文本：
    张三 | zhangsan@email.com | 13800138000 | 北京市朝阳区xxx

    脱敏后文本：
    [NAME_REDACTED] | [EMAIL_REDACTED] | [PHONE_REDACTED] | [ADDRESS_REDACTED]"""))
    pdf.numbered(3, "脱敏后的文本发送给 DeepSeek LLM 进行解析——AI 永远不会看到原始 PII。")
    pdf.numbered(4, "原始 PII 使用 Fernet (AES-128-CBC) 对称加密：")
    pdf.code_block(textwrap.dedent("""\
    # 加密流程 (pii.py)
    from cryptography.fernet import Fernet
    import hashlib, base64

    key = base64.urlsafe_b64encode(
        hashlib.sha256(PII_ENCRYPTION_KEY.encode()).digest()
    )
    cipher = Fernet(key)
    encrypted = cipher.encrypt("zhangsan@email.com".encode())"""))
    pdf.numbered(5, "加密后的密文存入 resume_pii 表，与 resumes 表通过 resume_id 外键关联（1:1）。")
    pdf.numbered(6, "API 列表接口 (GET /api/resumes) 始终不返回 PII。详情接口需显式传入 show_pii=true。")

    pdf.section_heading("9.4 安全建议")
    security_tips = [
        "生产环境务必更换默认的 PII_ENCRYPTION_KEY，并使用安全的随机字符串。",
        "加密密钥应存储在密钥管理服务（如 HashiCorp Vault、AWS KMS）中，而非明文写入 .env。",
        "定期审计 API 访问日志，监控 show_pii=true 的调用频率和来源。",
        "考虑引入字段级访问控制（如 RBAC），仅授权角色可访问 PII。",
        "数据库备份文件同样包含加密数据，需确保备份存储的安全性。",
    ]
    for tip in security_tips:
        pdf.bullet(tip)


# ═══════════════════════════════════════════════════════════════
# Chapter 10: Development Guide
# ═══════════════════════════════════════════════════════════════
def chapter10(pdf):
    pdf.add_page()
    pdf.chapter_heading("十", "开发指南")

    pdf.section_heading("10.1 项目模块职责速查")
    pdf.table(
        ["模块", "文件", "职责"],
        [
            ["入口", "app/main.py", "FastAPI 应用初始化，路由注册，CORS 配置"],
            ["配置", "app/config.py", "环境变量管理 (pydantic-settings)"],
            ["数据库", "app/database.py", "异步引擎与会话工厂"],
            ["ORM 模型", "app/models/db.py", "6 张表的 SQLAlchemy 定义"],
            ["API 模型", "app/models/schemas.py", "Pydantic 请求/响应 Schema"],
            ["简历路由", "app/api/routes/resumes.py", "简历上传/列表/详情/状态"],
            ["JD 路由", "app/api/routes/jds.py", "JD 创建/列表/详情"],
            ["匹配路由", "app/api/routes/matches.py", "匹配执行/结果查询"],
            ["历史路由", "app/api/routes/historical.py", "历史入职记录 CRUD"],
            ["文档解析", "app/services/parser.py", "PDF/DOCX/TXT 文本提取"],
            ["向量嵌入", "app/services/embedding.py", "BGE-M3 单例服务"],
            ["LLM 客户端", "app/services/deepseek_client.py", "DeepSeek API + 重试"],
            ["混合检索", "app/services/search.py", "双路径 RAG 检索核心"],
            ["PII 保护", "app/services/pii.py", "检测/脱敏/加密/解密"],
            ["Prompt-简历", "app/prompts/resume_extract.py", "简历解析 Prompt"],
            ["Prompt-JD", "app/prompts/jd_extract.py", "JD 解析 Prompt"],
            ["Prompt-匹配", "app/prompts/match_rank.py", "匹配排序 Prompt"],
        ],
        col_widths=[38, 55, 82],
    )

    pdf.section_heading("10.2 如何扩展系统")

    pdf.sub_heading("添加新的文档解析格式")
    pdf.body(
        "在 app/services/parser.py 中添加新的解析函数（如 extract_text_from_markdown），"
        "然后在 extract_text() 函数的分发逻辑中增加对应的扩展名判断。"
    )

    pdf.sub_heading("替换 LLM 提供商")
    pdf.body(
        "在 app/services/ 中创建新的客户端类（如 openai_client.py），实现与 DeepSeekClient "
        "相同的 chat_json() 和 chat_text() 接口。然后在路由文件中切换导入即可。"
        "DeepSeek API 完全兼容 OpenAI SDK 格式，因此切换到 OpenAI 仅需修改 base_url 和 api_key。"
    )

    pdf.sub_heading("添加新的匹配维度")
    pdf.body(
        "修改三个 Prompt 模板文件（主要在 match_rank.py），在 USER_MESSAGE_TEMPLATE 的 JSON "
        "Schema 中增加新的评分维度。同时在 app/models/schemas.py 的 CandidateMatchInfo 模型中"
        "添加对应字段。前端 MatchPage.tsx 的 CandidateCard 组件也需要同步更新展示。"
    )

    pdf.sub_heading("添加用户认证")
    pdf.body(
        "在 app/api/ 下新增 auth.py 路由模块，实现 JWT 或 OAuth2 认证。"
        "在 main.py 中注册路由，并添加 FastAPI 中间件或依赖注入进行请求鉴权。"
        "前端需新增登录页面和 Token 管理逻辑。"
    )

    pdf.section_heading("10.3 数据库迁移 (Alembic)")
    pdf.body("当需要修改数据库表结构时，使用 Alembic 生成和执行迁移：")
    pdf.code_block(textwrap.dedent("""\
    cd backend

    # 生成迁移脚本 (自动检测 ORM 模型变化)
    alembic revision --autogenerate -m "add_new_column"

    # 检查生成的迁移文件: alembic/versions/xxxx_add_new_column.py

    # 执行迁移
    alembic upgrade head

    # 回滚一个版本
    alembic downgrade -1"""))

    pdf.info_box("开发提示",
        "app/database.py 中的 init_db() 函数使用 Base.metadata.create_all 直接创建表，"
        "仅适用于开发环境。生产环境务必使用 Alembic 迁移管理数据库变更。"
        "如果使用 Docker 部署，可以在 docker-compose.yml 的 api 服务中添加启动前迁移命令。",
        pdf.colors["orange"])

    pdf.section_heading("10.4 数据库 ER 关系图")
    pdf.body(
        "下图展示了 6 张核心数据表的完整关系模型。理解表间关系对于数据查询和功能扩展至关重要。"
    )
    pdf.image_centered(DIAGRAMS_DIR / "03_er_diagram.png", max_w=180)


# ═══════════════════════════════════════════════════════════════
# Chapter 11: FAQ & Troubleshooting
# ═══════════════════════════════════════════════════════════════
def chapter11(pdf):
    pdf.add_page()
    pdf.chapter_heading("十一", "常见问题与故障排除")

    faqs = [
        ("Q1: Docker Compose 启动后 API 服务无法连接数据库",
         "原因：PostgreSQL 容器尚未完成初始化和健康检查。\n"
         "解决：等待 10-15 秒后重试。可通过 docker compose logs db 查看数据库启动进度。"
         "确认 init.sql 中的扩展创建成功。如果问题持续，检查 docker-compose.yml 中的 "
         "DATABASE_URL 是否正确。"),

        ("Q2: 上传简历后解析失败",
         "原因可能有以下几种：\n"
         "  a) DeepSeek API Key 未配置或无效 → 检查 .env 中的 DEEPSEEK_API_KEY。\n"
         "  b) 文件格式不支持 → 确认文件为 .pdf / .docx / .txt。\n"
         "  c) PDF 为扫描版图片 → 当前版本不支持 OCR，需使用文字型 PDF。\n"
         "  d) API 网络超时 → 检查服务器是否能访问 api.deepseek.com。"),

        ("Q3: 匹配结果质量不理想",
         "可从以下方面排查和优化：\n"
         "  a) 简历库数量不足 → 建议至少积累 20+ 份简历后再使用匹配功能。\n"
         "  b) 简历解析质量低 → 检查原始简历格式是否清晰、信息是否完整。\n"
         "  c) JD 描述过于笼统 → 建议 JD 中包含具体的技能名称和技术栈关键词。\n"
         "  d) 调整 HYBRID_ALPHA → 尝试不同权重值（详见第 8.3 节）。\n"
         "  e) 缺少历史标杆数据 → 积累 3-5 个成功入职案例后可显著提升匹配精准度。"),

        ("Q4: 前端页面加载但数据为空",
         "原因：最常见的原因是 CORS 或 API 代理配置问题。\n"
         "解决：确认 vite.config.ts 中的代理配置指向正确的后端地址。"
         "确认后端已启动且 http://localhost:8000/api/health 正常响应。"
         "浏览器开发者工具的 Network 面板可以查看具体请求失败原因。"),

        ("Q5: BGE-M3 模型加载失败或内存不足",
         "原因：BGE-M3 模型约 2.2GB，首次加载需要下载并占用内存。\n"
         "解决：首次启动时确保网络畅通（模型从 HuggingFace 下载）。"
         "如果内存不足，考虑：增加系统内存、关闭其他应用、"
         "或修改 embedding.py 将模型加载到 GPU（需 CUDA 支持）。"
         "模型文件缓存路径默认为 ~/.cache/huggingface/。"),

        ("Q6: 如何备份和恢复数据",
         "备份：使用 pg_dump 导出完整数据库。\n"
         "  docker exec agent-ta-db pg_dump -U agent_ta agent_ta > backup.sql\n"
         "恢复：\n"
         "  docker exec -i agent-ta-db psql -U agent_ta -d agent_ta < backup.sql\n"
         "注意：备份文件包含加密的 PII 数据，需妥善保管。生产环境建议使用 PostgreSQL "
         "的持续备份方案（如 WAL-G、pgBackRest）。"),

        ("Q7: 如何重置所有数据",
         "方式一（Docker）：docker compose down -v && docker compose up -d\n"
         "  这会删除数据库卷并重新创建。\n"
         "方式二（手动）：连接数据库执行 DROP SCHEMA public CASCADE; "
         "CREATE SCHEMA public; 然后重启 API 服务让 init_db() 重新建表。\n"
         "注意：两种方式都会永久删除所有数据，操作前请确认备份。"),

        ("Q8: 前端如何切换语言",
         "前端内置中英文双语支持。在应用右上角（未来版本将添加切换按钮）或通过修改 "
         "i18n/index.ts 中的默认语言设置。当前默认语言为中文 (zh)，"
         "设为 en 可切换为英文界面。翻译文件位于 frontend/src/i18n/zh.json 和 en.json。"),
    ]

    for q, a in faqs:
        pdf.sub_heading(q)
        pdf.body(a)


# ═══════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════
def main():
    pdf = ManualPDF()

    # Cover
    draw_cover(pdf)

    # Chapters
    chapter1(pdf)
    chapter2(pdf)
    chapter3(pdf)
    chapter4(pdf)
    chapter5(pdf)
    chapter6(pdf)
    chapter7(pdf)
    chapter8(pdf)
    chapter9(pdf)
    chapter10(pdf)
    chapter11(pdf)

    # Output
    out_path = OUTPUT_DIR / "Agent_TA_Manual.pdf"
    pdf.output(str(out_path))
    print(f"PDF generated: {out_path}")
    print(f"  Pages: {pdf.page_no()}")


if __name__ == "__main__":
    main()
