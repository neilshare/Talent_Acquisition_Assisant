"""
Generate architecture diagrams for Agent_TA manual.
Outputs PNG images to tools/diagrams/ directory.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
from pathlib import Path

OUT_DIR = Path(__file__).parent / "diagrams"
OUT_DIR.mkdir(exist_ok=True)

# ── Font setup ──────────────────────────────────────────────
plt.rcParams["font.family"] = "Microsoft YaHei"
plt.rcParams["font.size"] = 10

# ── Color palette ───────────────────────────────────────────
C = {
    "frontend":    "#4ECDC4",
    "api":         "#FF6B6B",
    "service":     "#45B7D1",
    "db":          "#96CEB4",
    "external":    "#FFEAA7",
    "prompts":     "#DDA0DD",
    "bg":          "#F8F9FA",
    "edge":        "#34495E",
    "text":        "#2C3E50",
    "arrow":       "#7F8C8D",
    "highlight":   "#E74C3C",
    "green":       "#27AE60",
    "orange":      "#E67E22",
}

def box(ax, x, y, w, h, text, color, fontsize=9, bold=False):
    """Draw a rounded box with centered text."""
    weight = "bold" if bold else "normal"
    rect = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.08", linewidth=1.2,
        edgecolor=C["edge"], facecolor=color, alpha=0.85
    )
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, text, ha="center", va="center",
            fontsize=fontsize, fontweight=weight, color=C["text"])

def arrow(ax, x1, y1, x2, y2, style="->", color=None, lw=1.2):
    """Draw an arrow between two points."""
    if color is None:
        color = C["arrow"]
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color=color,
                               lw=lw, connectionstyle="arc3,rad=0"))

def curved_arrow(ax, x1, y1, x2, y2, rad=0.2, color=None, lw=1.2):
    """Draw a curved arrow."""
    if color is None:
        color = C["arrow"]
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="->", color=color, lw=lw,
                               connectionstyle=f"arc3,rad={rad}"))

# ═══════════════════════════════════════════════════════════════
# Diagram 1: System Architecture Overview
# ═══════════════════════════════════════════════════════════════
def draw_system_architecture():
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_facecolor(C["bg"])
    fig.patch.set_facecolor(C["bg"])

    # ── Title ──
    ax.text(7, 9.5, "Agent_TA 系统总体架构", ha="center", fontsize=18, fontweight="bold", color=C["text"])

    # ── Layer labels ──
    ax.text(0.3, 8.3, "前端层", fontsize=10, color=C["arrow"], rotation=90, va="center")
    ax.text(0.3, 5.8, "API 层", fontsize=10, color=C["arrow"], rotation=90, va="center")
    ax.text(0.3, 3.3, "服务层", fontsize=10, color=C["arrow"], rotation=90, va="center")
    ax.text(0.3, 1.1, "数据层", fontsize=10, color=C["arrow"], rotation=90, va="center")

    # ── Frontend ──
    box(ax, 1, 7.5, 12, 0.8, "React + TypeScript 前端 (Mantine UI, Vite, i18n)", C["frontend"], fontsize=10, bold=True)

    # ── API Layer ──
    box(ax, 1, 5.5, 2.5, 0.7, "resumes\n简历管理", C["api"], fontsize=8)
    box(ax, 3.8, 5.5, 2.5, 0.7, "jds\n职位管理", C["api"], fontsize=8)
    box(ax, 6.6, 5.5, 2.5, 0.7, "matches\n人才匹配", C["api"], fontsize=8)
    box(ax, 9.4, 5.5, 2.5, 0.7, "historical\n历史记录", C["api"], fontsize=8)
    ax.text(7, 6.5, "FastAPI REST 路由层", ha="center", fontsize=11, fontweight="bold", color=C["text"])

    # ── Service Layer ──
    svc_y = 3.6
    svc_w = 1.9
    box(ax, 1, svc_y, svc_w, 0.7, "parser\n文档解析", C["service"], fontsize=8)
    box(ax, 3.2, svc_y, svc_w, 0.7, "embedding\nBGE-M3 向量化", C["service"], fontsize=8)
    box(ax, 5.4, svc_y, svc_w, 0.7, "deepseek_client\nLLM 调用", C["service"], fontsize=8)
    box(ax, 7.6, svc_y, svc_w, 0.7, "search\n混合检索", C["service"], fontsize=8)
    box(ax, 9.8, svc_y, svc_w, 0.7, "pii\nPII 保护", C["service"], fontsize=8)
    box(ax, 6.1, svc_y-1.0, 1.9, 0.7, "prompts/\nPrompt 模板", C["prompts"], fontsize=8)
    ax.text(7, 4.7, "业务服务层", ha="center", fontsize=11, fontweight="bold", color=C["text"])

    # ── Data Layer ──
    box(ax, 1, 1.0, 3.5, 0.9, "SQLite + sqlite-vec\n(resumes, jds, chunks,\nhistorical_hires, match_results)", C["db"], fontsize=8, bold=True)
    box(ax, 5.5, 1.0, 3.5, 0.9, "sqlite-vec 向量索引\n(1024-dim, cosine)\n+ FTS5 全文搜索", C["db"], fontsize=8)
    box(ax, 10, 1.0, 3.5, 0.9, "DeepSeek API\n(deepseek-chat)\nLLM 推理服务", C["external"], fontsize=8)

    # ── Arrows (layers) ──
    for cx in [2.2, 5, 7.8, 10.6]:
        arrow(ax, cx, 7.4, cx, 6.3, lw=0.8)
    for cx in [1.9, 4.1, 7.3, 10.3]:
        arrow(ax, cx, 5.4, cx+0.3, 4.5, lw=0.8)

    arrow(ax, 2.75, 3.5, 2.75, 2.0, lw=0.8)
    arrow(ax, 7.25, 3.5, 7.25, 2.0, lw=0.8)
    arrow(ax, 11.75, 3.5, 11.75, 2.0, lw=0.8)

    # ── Legend ──
    ax.text(1, 0.3, "HTTP REST", fontsize=7, color=C["arrow"])
    ax.text(3, 0.3, "aiosqlite\n(内嵌 SQLite)", fontsize=7, color=C["arrow"])
    ax.text(5.5, 0.3, "HTTP/JSON", fontsize=7, color=C["arrow"])

    fig.tight_layout()
    fig.savefig(OUT_DIR / "01_system_architecture.png", dpi=180, bbox_inches="tight", facecolor=C["bg"])
    plt.close(fig)
    print("  [OK] 01_system_architecture.png")


# ═══════════════════════════════════════════════════════════════
# Diagram 2: Dual-Path RAG Matching Pipeline
# ═══════════════════════════════════════════════════════════════
def draw_rag_pipeline():
    fig, ax = plt.subplots(figsize=(16, 10))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_facecolor(C["bg"])
    fig.patch.set_facecolor(C["bg"])

    ax.text(8, 9.5, "双路径 RAG 人才匹配管线", ha="center", fontsize=18, fontweight="bold", color=C["text"])

    # ── Stage 1: JD Input ──
    box(ax, 6, 8.2, 4, 0.8, "[Input] JD 职位描述输入", C["frontend"], fontsize=10, bold=True)
    arrow(ax, 8, 8.2, 8, 7.2)

    # ── Stage 2: DeepSeek Parse ──
    box(ax, 6, 6.5, 4, 0.7, "[AI] DeepSeek 结构化解析 JD", C["external"], fontsize=9)
    arrow(ax, 8, 6.5, 8, 5.5)

    # ── Stage 3: Build query + Embed ──
    box(ax, 5.5, 4.8, 5, 0.7, "[Embed] 构建查询文本 + BGE-M3 向量化", C["service"], fontsize=9)
    arrow(ax, 5, 5.15, 2, 3.5, lw=1)
    arrow(ax, 11, 5.15, 14, 3.5, lw=1)

    # ── Stage 4a: Path 1 ──
    ax.text(3.5, 3.6, "路径一：候选人检索", ha="center", fontsize=11, fontweight="bold", color=C["highlight"])
    box(ax, 1, 2.5, 5, 1.2,
        "Hybrid Search (α=0.7)\n向量相似度 (sqlite-vec) + FTS5 (全文搜索)\n→ 查询 resume_chunks 表\n→ 聚合去重取 Top-K 候选人",
        C["db"], fontsize=8)

    # ── Stage 4b: Path 2 ──
    ax.text(12.5, 3.6, "路径二：历史标杆检索", ha="center", fontsize=11, fontweight="bold", color=C["orange"])
    box(ax, 10, 2.5, 5, 1.2,
        "Vector Search → Historical Hires\n向量搜索 jd_chunks → 历史相似 JD\n→ JOIN historical_hires 表\n→ 获取成功入职的简历作为标杆",
        C["db"], fontsize=8)

    # ── Stage 5: Merge ──
    arrow(ax, 3.5, 2.5, 6.5, 1.5)
    arrow(ax, 12.5, 2.5, 9.5, 1.5)

    box(ax, 5, 1.2, 6, 0.8, "[Merge] 组装上下文：JD + 候选人列表 + 历史标杆", C["prompts"], fontsize=9)

    arrow(ax, 8, 1.2, 8, 0.4)

    # ── Stage 6: DeepSeek Rank ──
    box(ax, 5, -0.3, 6, 0.7, "[LLM] DeepSeek LLM 排序 + 评估 + 解释", C["external"], fontsize=9, bold=True)

    arrow(ax, 8, -0.3, 8, -1.0)
    box(ax, 5.5, -1.3, 5, 0.7, "[Done] 返回排序结果 + 存储 MatchResult", C["green"], fontsize=9, bold=True)

    # ── Phase labels ──
    for y, label in [(8.6, "输入"), (6.9, "解析"), (5.15, "向量化"), (2.5, "双路径检索"), (0.2, "LLM 排序")]:
        ax.text(15.2, y, label, fontsize=8, color=C["arrow"], va="center", rotation=0)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "02_rag_pipeline.png", dpi=180, bbox_inches="tight", facecolor=C["bg"])
    plt.close(fig)
    print("  [OK] 02_rag_pipeline.png")


# ═══════════════════════════════════════════════════════════════
# Diagram 3: Database ER Diagram
# ═══════════════════════════════════════════════════════════════
def draw_er_diagram():
    fig, ax = plt.subplots(figsize=(16, 9))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    ax.set_facecolor(C["bg"])
    fig.patch.set_facecolor(C["bg"])

    ax.text(8, 8.7, "数据库 ER 关系图", ha="center", fontsize=18, fontweight="bold", color=C["text"])

    # Helper to draw a table entity
    def table_entity(name, fields, x, y, w=3.2, color=None):
        if color is None:
            color = C["db"]
        n = len(fields)
        row_h = 0.22
        h = 0.5 + n * row_h + 0.1
        # Header
        rect = FancyBboxPatch((x, y), w, 0.5, boxstyle="round,pad=0.04",
                              linewidth=1.5, edgecolor=C["edge"], facecolor=color, alpha=0.9)
        ax.add_patch(rect)
        ax.text(x + w/2, y + 0.25, name, ha="center", va="center",
                fontsize=9, fontweight="bold", color="white")
        # Fields
        for i, (fname, ftype) in enumerate(fields):
            fy = y - 0.5 - (i+1) * row_h
            rect2 = FancyBboxPatch((x, fy), w, row_h, boxstyle="round,pad=0.02",
                                  linewidth=0.5, edgecolor=C["edge"], facecolor="white", alpha=0.9)
            ax.add_patch(rect2)
            ax.text(x + 0.15, fy + row_h/2, fname, fontsize=7, va="center", color=C["text"])
            ax.text(x + w - 0.15, fy + row_h/2, ftype, fontsize=6, va="center", ha="right", color=C["arrow"])
        total_h = 0.5 + n * row_h + 0.05
        return x + w/2, y, x + w/2, y - total_h  # center_x, top_y, center_x, bottom_y

    # ── 6 Tables ──
    r_ct, r_top, r_cb, r_bot = table_entity("resumes", [
        ("id (PK)", "UUID"),
        ("source_hash", "VARCHAR UNIQUE"),
        ("original_filename", "VARCHAR"),
        ("raw_text", "TEXT"),
        ("structured_data", "JSONB"),
        ("status", "VARCHAR"),
        ("parse_confidence", "FLOAT"),
        ("created_at / updated_at", "TIMESTAMP"),
    ], 0.3, 5.5)

    p_ct, p_top, p_cb, p_bot = table_entity("resume_pii", [
        ("id (PK)", "UUID"),
        ("resume_id (FK)", "UUID"),
        ("encrypted_name", "TEXT"),
        ("encrypted_email", "TEXT"),
        ("encrypted_phone", "TEXT"),
        ("encrypted_address", "TEXT"),
    ], 2.5, 3.2, color=C["highlight"])

    rc_ct, rc_top, rc_cb, rc_bot = table_entity("resume_chunks", [
        ("id (PK)", "UUID"),
        ("resume_id (FK)", "UUID"),
        ("chunk_type", "VARCHAR"),
        ("chunk_text", "TEXT"),
        ("embedding", "VECTOR(1024)"),
        ("HNSW Index", "cosine"),
        ("GIN Index", "full-text"),
    ], 4.0, 5.5)

    jd_ct, jd_top, jd_cb, jd_bot = table_entity("jds", [
        ("id (PK)", "UUID"),
        ("title", "VARCHAR"),
        ("raw_text", "TEXT"),
        ("structured_data", "JSONB"),
        ("department / location", "VARCHAR"),
        ("status", "VARCHAR"),
        ("created_at / updated_at", "TIMESTAMP"),
    ], 7.5, 5.5)

    jdc_ct, jdc_top, jdc_cb, jdc_bot = table_entity("jd_chunks", [
        ("id (PK)", "UUID"),
        ("jd_id (FK)", "UUID"),
        ("chunk_type", "VARCHAR"),
        ("chunk_text", "TEXT"),
        ("embedding", "VECTOR(1024)"),
    ], 11.2, 5.5)

    hh_ct, hh_top, hh_cb, hh_bot = table_entity("historical_hires", [
        ("id (PK)", "UUID"),
        ("jd_id (FK)", "UUID"),
        ("resume_id (FK)", "UUID"),
        ("hire_date", "DATE"),
        ("performance_rating", "INT"),
        ("source", "VARCHAR"),
    ], 9.3, 3.2, color=C["orange"])

    mr_ct, mr_top, mr_cb, mr_bot = table_entity("match_results", [
        ("id (PK)", "UUID"),
        ("jd_id (FK)", "UUID"),
        ("benchmark_jd_ids", "JSONB"),
        ("benchmark_resume_ids", "JSONB"),
        ("ranked_results", "JSONB"),
        ("created_at", "TIMESTAMP"),
    ], 13.0, 3.2, color=C["green"])

    # ── Relationship lines ──
    # resume ←1:1→ resume_pii
    ax.plot([r_ct, p_ct], [r_top-0.2, p_top], lw=1, color=C["arrow"])
    ax.text(2.1, 4.5, "1:1", fontsize=7, color=C["highlight"], ha="center",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, pad=0.1))

    # resume ←1:N→ resume_chunks
    ax.plot([r_ct, rc_ct], [r_top-0.2, rc_top], lw=1, color=C["arrow"])
    ax.text(3.6, 5.8, "1:N", fontsize=7, color=C["arrow"], ha="center",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, pad=0.1))

    # jds ←1:N→ jd_chunks
    ax.plot([jd_ct, jdc_ct], [jd_top-0.2, jdc_top], lw=1, color=C["arrow"])
    ax.text(11.0, 5.8, "1:N", fontsize=7, color=C["arrow"], ha="center",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, pad=0.1))

    # jds ←1:N→ historical_hires
    ax.plot([jd_cb, hh_ct + 1.5], [jd_bot, hh_ct - 0.5], lw=1, color=C["arrow"])
    ax.annotate("1:N", xy=(hh_ct + 1.5, hh_ct - 0.5), fontsize=7, color=C["orange"],
                ha="center", bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, pad=0.1))
    curved_arrow(ax, jd_cb, jd_bot, hh_ct + 1.0, hh_top, rad=-0.3, color=C["arrow"], lw=1)

    # historical_hires ←N:1→ resume
    ax.plot([hh_ct - 1.5, r_cb], [hh_ct - 0.5, r_bot], lw=1, color=C["arrow"])
    ax.annotate("N:1", xy=(r_cb + 0.5, r_bot + 0.2), fontsize=7, color=C["orange"],
                ha="center", bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, pad=0.1))

    # jds ←1:N→ match_results
    ax.plot([jd_ct, mr_ct], [jd_top-0.2, mr_top], lw=1, color=C["arrow"])
    ax.text(12.0, 4.5, "1:N", fontsize=7, color=C["green"], ha="center",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, pad=0.1))

    # ── Legend ──
    ax.text(0.5, 1.5, "PK = 主键   FK = 外键   HNSW = 向量近似最近邻索引", fontsize=7, color=C["arrow"])

    fig.tight_layout()
    fig.savefig(OUT_DIR / "03_er_diagram.png", dpi=180, bbox_inches="tight", facecolor=C["bg"])
    plt.close(fig)
    print("  [OK] 03_er_diagram.png")


# ═══════════════════════════════════════════════════════════════
# Diagram 4: API Endpoints Overview
# ═══════════════════════════════════════════════════════════════
def draw_api_endpoints():
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_facecolor(C["bg"])
    fig.patch.set_facecolor(C["bg"])

    ax.text(7, 9.6, "REST API 端点总览", ha="center", fontsize=18, fontweight="bold", color=C["text"])
    ax.text(7, 9.2, "Base URL: http://localhost:8000/api", ha="center", fontsize=10, color=C["arrow"])

    # Helper to draw endpoint
    def endpoint(method, path, desc, x, y, w=6.2, color=None):
        colors_map = {"GET": "#27AE60", "POST": "#2980B9", "PATCH": "#E67E22", "DELETE": "#E74C3C"}
        mc = colors_map.get(method, "#7F8C8D")
        # Method badge
        rect = FancyBboxPatch((x, y), 0.75, 0.3, boxstyle="round,pad=0.03",
                              facecolor=mc, edgecolor="none", alpha=0.9)
        ax.add_patch(rect)
        ax.text(x+0.375, y+0.15, method, ha="center", va="center", fontsize=7,
                fontweight="bold", color="white")
        # Path
        ax.text(x+0.85, y+0.15, path, fontsize=8, va="center", color=C["text"],
                fontfamily="monospace")
        # Description
        ax.text(x+0.85+w-0.1, y+0.15, desc, fontsize=8, va="center", ha="right", color=C["arrow"])

    y = 8.5

    # ── Group: Health ──
    ax.text(0.3, y, "系统", fontsize=10, fontweight="bold", color=C["highlight"])
    endpoint("GET", "/api/health", "健康检查", 0.3, y-0.35)
    y -= 1.0

    # ── Group: Resumes ──
    ax.text(0.3, y, "简历管理 /api/resumes", fontsize=10, fontweight="bold", color=C["highlight"])
    endpoint("POST", "/api/resumes/upload", "上传简历文件 (PDF/DOCX/TXT)", 0.3, y-0.35)
    endpoint("GET",  "/api/resumes", "获取简历列表 (分页、按状态筛选)", 0.3, y-0.7)
    endpoint("GET",  "/api/resumes/{id}", "获取简历详情 (含可选 PII)", 0.3, y-1.05)
    endpoint("PATCH", "/api/resumes/{id}/status", "更新简历状态", 0.3, y-1.4)
    y -= 2.05

    # ── Group: JDs ──
    ax.text(0.3, y, "职位管理 /api/jds", fontsize=10, fontweight="bold", color=C["highlight"])
    endpoint("POST", "/api/jds/create", "创建职位描述 (AI 解析)", 0.3, y-0.35)
    endpoint("GET",  "/api/jds", "获取职位列表 (分页、按状态筛选)", 0.3, y-0.7)
    endpoint("GET",  "/api/jds/{id}", "获取职位详情", 0.3, y-1.05)
    y -= 1.7

    # ── Group: Match ──
    ax.text(0.3, y, "人才匹配 /api/match", fontsize=10, fontweight="bold", color=C["highlight"])
    endpoint("POST", "/api/match", "执行双路径 RAG 匹配", 0.3, y-0.35)
    endpoint("GET",  "/api/match/{id}", "获取历史匹配结果", 0.3, y-0.7)
    y -= 1.35

    # ── Group: Historical ──
    ax.text(0.3, y, "历史记录 /api/historical-hires", fontsize=10, fontweight="bold", color=C["highlight"])
    endpoint("POST",   "/api/historical-hires", "记录成功入职案例", 0.3, y-0.35)
    endpoint("GET",    "/api/historical-hires", "获取历史记录列表", 0.3, y-0.7)
    endpoint("DELETE", "/api/historical-hires/{id}", "删除历史记录", 0.3, y-1.05)

    # ── Right side: Core Pipeline Highlight ──
    box(ax, 7.5, 7.8, 6, 1.7, "", C["prompts"], fontsize=8)
    ax.text(10.5, 9.3, "★ 核心匹配管线", fontsize=10, fontweight="bold", color=C["highlight"], ha="center")
    steps = [
        "① POST /api/match → 触发匹配",
        "② 加载 JD + BGE-M3 向量编码",
        "③ 路径一: Hybrid Search 候选检索",
        "④ 路径二: 历史标杆检索",
        "⑤ DeepSeek LLM 排序 + 评分",
        "⑥ 存储 MatchResult + 返回结果",
    ]
    for i, s in enumerate(steps):
        ax.text(7.8, 9.05 - i*0.25, s, fontsize=7, color=C["text"])

    fig.tight_layout()
    fig.savefig(OUT_DIR / "04_api_endpoints.png", dpi=180, bbox_inches="tight", facecolor=C["bg"])
    plt.close(fig)
    print("  [OK] 04_api_endpoints.png")


# ═══════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("Generating diagrams...")
    draw_system_architecture()
    draw_rag_pipeline()
    draw_er_diagram()
    draw_api_endpoints()
    print(f"Done! Images saved to {OUT_DIR}/")
