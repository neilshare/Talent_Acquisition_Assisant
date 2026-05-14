"""
Generate architecture diagrams using Pillow (matplotlib not available).
Outputs PNG images to tools/diagrams/ directory.
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT_DIR = Path(__file__).parent / "diagrams"

# Colors
C = {
    "frontend":  (78, 205, 196),
    "api":       (255, 107, 107),
    "service":   (69, 183, 209),
    "db":        (150, 206, 180),
    "external":  (255, 234, 167),
    "prompts":   (221, 160, 221),
    "bg":        (248, 249, 250),
    "edge":      (52, 73, 94),
    "text":      (44, 62, 80),
    "arrow":     (127, 140, 141),
    "highlight": (231, 76, 60),
    "green":     (39, 174, 96),
    "orange":    (230, 126, 34),
    "white":     (255, 255, 255),
}


def find_font(size=14):
    """Find a suitable CJK-capable font."""
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
        None,
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size) if path else ImageFont.load_default()
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def draw_rbox(draw, x, y, w, h, text, color, font=None, bold=False):
    """Draw a rounded rectangle with centered text."""
    r = 6
    draw.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=color + (217,), outline=C["edge"], width=2)
    if font:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((x + w / 2 - tw / 2, y + h / 2 - th / 2), text, fill=C["text"], font=font)


def draw_arrow(draw, x1, y1, x2, y2):
    """Draw a simple arrow line."""
    draw.line([(x1, y1), (x2, y2)], fill=C["arrow"], width=2)
    # Arrowhead
    dx, dy = x2 - x1, y2 - y1
    if abs(dx) > 2 or abs(dy) > 2:
        angle = __import__("math").atan2(dy, dx)
        head_len = 8
        ax1 = x2 - head_len * __import__("math").cos(angle - 0.4)
        ay1 = y2 - head_len * __import__("math").sin(angle - 0.4)
        ax2 = x2 - head_len * __import__("math").cos(angle + 0.4)
        ay2 = y2 - head_len * __import__("math").sin(angle + 0.4)
        draw.polygon([(x2, y2), (ax1, ay1), (ax2, ay2)], fill=C["arrow"])


def draw_system_architecture():
    W, H = 1200, 800
    img = Image.new("RGB", (W, H), C["bg"])
    draw = ImageDraw.Draw(img)
    font_m = find_font(16)
    font_s = find_font(13)
    font_xs = find_font(11)

    # Title
    draw.text((W // 2, 30), "Agent_TA 系统总体架构", fill=C["text"], font=find_font(22), anchor="mt")

    # Layer labels
    layers = [("前端层", 80), ("API 层", 180), ("服务层", 330), ("数据层", 550)]
    for label, y in layers:
        bbox = draw.textbbox((0, 0), label, font=font_m)
        draw.text((15, y + 30), label, fill=C["arrow"], font=font_m)

    # Frontend
    draw_rbox(draw, 60, 60, 1080, 50, "React + TypeScript 前端 (Mantine UI, Vite, i18n)", C["frontend"], font=font_m, bold=True)

    # API Layer
    boxes_api = [
        (60, 165, "resumes\n简历管理"),
        (320, 165, "jds\n职位管理"),
        (580, 165, "matches\n人才匹配"),
        (840, 165, "historical\n历史记录"),
    ]
    for x, y, text in boxes_api:
        draw_rbox(draw, x, y, 200, 55, text, C["api"], font=font_s)
    draw.text((W // 2, 150), "FastAPI REST 路由层", fill=C["text"], font=find_font(18), anchor="mt")

    # Service Layer
    services = [
        (60, 330, "parser\n文档解析"),
        (260, 330, "embedding\nBGE-M3 向量化"),
        (460, 330, "deepseek_client\nLLM 调用"),
        (660, 330, "search\n混合检索"),
        (860, 330, "pii\nPII 保护"),
    ]
    for x, y, text in services:
        draw_rbox(draw, x, y, 160, 55, text, C["service"], font=font_s)
    draw_rbox(draw, 490, 400, 160, 50, "prompts/\nPrompt 模板", C["prompts"], font=font_xs)
    draw.text((W // 2, 315), "业务服务层", fill=C["text"], font=find_font(18), anchor="mt")

    # Data Layer
    draw_rbox(draw, 60, 550, 320, 80,
              "SQLite + sqlite-vec\n(resumes, jds, chunks, historical_hires, match_results)",
              C["db"], font=font_s, bold=True)
    draw_rbox(draw, 460, 550, 300, 80,
              "sqlite-vec 向量索引\n(1024-dim, cosine) + FTS5 全文搜索",
              C["db"], font=font_s)
    draw_rbox(draw, 840, 550, 300, 80,
              "DeepSeek API\n(deepseek-chat) LLM 推理服务",
              C["external"], font=font_s)

    # Arrows
    for cx in [160, 420, 680, 940]:
        draw_arrow(draw, cx, 110, cx, 162)
    for cx in [140, 340, 540, 740, 940]:
        draw_arrow(draw, cx, 220, cx + 20, 325)
    draw_arrow(draw, 220, 365, 220, 545)
    draw_arrow(draw, 610, 365, 610, 545)
    draw_arrow(draw, 990, 365, 990, 545)

    # Legend
    draw.text((60, 660), "HTTP REST", fill=C["arrow"], font=font_xs)
    draw.text((200, 660), "aiosqlite (内嵌 SQLite)", fill=C["arrow"], font=font_xs)
    draw.text((840, 660), "HTTP/JSON", fill=C["arrow"], font=font_xs)

    img.save(OUT_DIR / "01_system_architecture.png", dpi=(180, 180))
    print("[OK] 01_system_architecture.png")


def draw_rag_pipeline():
    W, H = 1200, 750
    img = Image.new("RGB", (W, H), C["bg"])
    draw = ImageDraw.Draw(img)
    font_m = find_font(16)
    font_s = find_font(13)
    font_xs = find_font(11)

    draw.text((W // 2, 25), "双路径 RAG 人才匹配管线", fill=C["text"], font=find_font(22), anchor="mt")

    # Stage 1: JD Input
    draw_rbox(draw, 400, 55, 400, 60, "[Input] JD 职位描述输入", C["frontend"], font=font_s, bold=True)
    draw_arrow(draw, 600, 115, 600, 155)

    # Stage 2: DeepSeek Parse
    draw_rbox(draw, 400, 155, 400, 55, "[AI] DeepSeek 结构化解析 JD", C["external"], font=font_s)
    draw_arrow(draw, 600, 210, 600, 250)

    # Stage 3: Embed
    draw_rbox(draw, 350, 250, 500, 55, "[Embed] 构建查询文本 + BGE-M3 向量化", C["service"], font=font_s)
    draw_arrow(draw, 370, 285, 120, 340)
    draw_arrow(draw, 830, 285, 1080, 340)

    # Stage 4a: Path 1
    draw.text((200, 345), "路径一：候选人检索", fill=C["highlight"], font=font_m, anchor="mt")
    draw_rbox(draw, 50, 370, 400, 100,
              "Hybrid Search (α=0.7)\n向量相似度 (sqlite-vec) + FTS5 (全文搜索)\n→ 查询 resume_chunks 表\n→ 聚合去重取 Top-K 候选人",
              C["db"], font=font_xs)

    # Stage 4b: Path 2
    draw.text((1000, 345), "路径二：历史标杆检索", fill=C["orange"], font=font_m, anchor="mt")
    draw_rbox(draw, 750, 370, 400, 100,
              "Vector Search → Historical Hires\n向量搜索 jd_chunks → 历史相似 JD\n→ JOIN historical_hires 表\n→ 获取成功入职的简历作为标杆",
              C["db"], font=font_xs)

    # Merge
    draw_arrow(draw, 250, 400, 480, 500)
    draw_arrow(draw, 950, 400, 720, 500)
    draw_rbox(draw, 380, 500, 440, 60, "[Merge] 组装上下文：JD + 候选人列表 + 历史标杆", C["prompts"], font=font_s)

    draw_arrow(draw, 600, 560, 600, 600)

    # LLM Rank
    draw_rbox(draw, 380, 600, 440, 55, "[LLM] DeepSeek LLM 排序 + 评估 + 解释", C["external"], font=font_s, bold=True)

    draw_arrow(draw, 600, 655, 600, 680)
    draw_rbox(draw, 400, 680, 400, 45, "[Done] 返回排序结果 + 存储 MatchResult", C["green"], font=font_s, bold=True)

    # Phase labels on right
    labels = [(730, "输入"), (730, "解析"), (730, "向量化"), (730, "双路径检索"), (730, "LLM 排序")]
    phases_y = [85, 180, 275, 395, 630]
    for y, label in zip(phases_y, labels):
        draw.text((label[0], y), label[1], fill=C["arrow"], font=font_xs)

    img.save(OUT_DIR / "02_rag_pipeline.png", dpi=(180, 180))
    print("[OK] 02_rag_pipeline.png")


def draw_er_diagram():
    W, H = 1200, 700
    img = Image.new("RGB", (W, H), C["bg"])
    draw = ImageDraw.Draw(img)
    font_m = find_font(16)
    font_s = find_font(13)
    font_xs = find_font(11)

    draw.text((W // 2, 20), "数据库 ER 关系图", fill=C["text"], font=find_font(22), anchor="mt")

    # Tables
    tables_data = [
        ("resumes", [
            ("id (PK)", "String"),
            ("source_hash", "TEXT UNIQUE"),
            ("original_filename", "TEXT"),
            ("raw_text", "TEXT"),
            ("structured_data", "TEXT (JSON)"),
            ("status", "TEXT"),
            ("parse_confidence", "FLOAT"),
        ]),
        ("resume_pii", [
            ("id (PK)", "String"),
            ("resume_id (FK)", "String"),
            ("encrypted_name", "BLOB"),
            ("encrypted_email", "BLOB"),
            ("encrypted_phone", "BLOB"),
        ]),
        ("resume_chunks", [
            ("id (PK)", "String"),
            ("resume_id (FK)", "String"),
            ("chunk_text", "TEXT"),
            ("embedding", "BLOB (float32)"),
            ("chunk_type", "TEXT"),
        ]),
        ("jds", [
            ("id (PK)", "String"),
            ("title", "TEXT"),
            ("structured_data", "TEXT (JSON)"),
            ("raw_text", "TEXT"),
            ("status", "TEXT"),
        ]),
        ("jd_chunks", [
            ("id (PK)", "String"),
            ("jd_id (FK)", "String"),
            ("chunk_text", "TEXT"),
            ("embedding", "BLOB (float32)"),
            ("chunk_type", "TEXT"),
        ]),
        ("historical_hires", [
            ("id (PK)", "String"),
            ("jd_id (FK)", "String"),
            ("resume_id (FK)", "String"),
            ("hired_at", "DATETIME"),
        ]),
        ("candidate_outcomes", [
            ("id (PK)", "String"),
            ("jd_id (FK)", "String"),
            ("resume_id (FK)", "String"),
            ("outcome", "TEXT"),
            ("reason", "TEXT"),
        ]),
        ("match_results", [
            ("id (PK)", "String"),
            ("jd_id (FK)", "String"),
            ("results_json", "TEXT (JSON)"),
            ("created_at", "DATETIME"),
        ]),
    ]

    # Layout: 3 columns x 3 rows
    positions = [
        (40, 55), (440, 55), (840, 55),
        (40, 290), (440, 290), (840, 290),
        (40, 490), (440, 490),
    ]

    table_colors = [
        C["db"], C["service"], C["api"],
        C["db"], C["api"], C["service"],
        C["api"], C["service"],
    ]

    for (tx, ty), (name, fields), color in zip(positions, tables_data, table_colors):
        # Header
        h = 30
        col_w = 280
        draw.rounded_rectangle([tx, ty, tx + col_w, ty + h], radius=5, fill=color + (200,), outline=C["edge"], width=2)
        bbox = draw.textbbox((0, 0), name, font=font_s)
        draw.text((tx + col_w // 2 - (bbox[2] - bbox[0]) // 2, ty + 5), name, fill=C["white"], font=font_s)
        # Fields
        row_h = 18
        for i, (fname, ftype) in enumerate(fields):
            fy = ty + h + i * row_h
            draw.rectangle([tx, fy, tx + col_w, fy + row_h], fill=C["white"], outline=C["edge"], width=1)
            draw.text((tx + 5, fy + 1), fname, fill=C["text"], font=font_xs)
            tw = draw.textbbox((0, 0), ftype, font=font_xs)
            draw.text((tx + col_w - 5 - (tw[2] - tw[0]), fy + 1), ftype, fill=C["arrow"], font=font_xs)

    # FK arrows (simplified: just draw lines between related tables)
    connections = [
        ((440, 55 + 30), (40, 290)),       # resumes → resume_pii
        ((440, 55 + 30), (440, 290)),      # resumes → resume_chunks
        ((840, 55 + 30), (840, 290)),      # jds → jd_chunks
        ((440, 290 + 30), (440, 490)),     # jd_chunks → historical_hires (via jd)
        ((440, 55 + 30), (840, 490)),      # resumes → match_results
        ((840, 55 + 30), (840, 490)),      # jds → match_results
    ]
    for (x1, y1), (x2, y2) in connections:
        draw.line([(x1 + 140, y1), (x2 + 140, y2)], fill=C["arrow"], width=1)

    img.save(OUT_DIR / "03_er_diagram.png", dpi=(180, 180))
    print("[OK] 03_er_diagram.png")


def draw_api_endpoints():
    W, H = 1200, 600
    img = Image.new("RGB", (W, H), C["bg"])
    draw = ImageDraw.Draw(img)
    font_m = find_font(16)
    font_s = find_font(13)
    font_xs = find_font(11)

    draw.text((W // 2, 20), "API 端点总览", fill=C["text"], font=find_font(22), anchor="mt")

    groups = [
        ("Resumes 简历", "#FF6B6B", [
            ("POST /api/resumes/upload", "上传解析简历"),
            ("GET  /api/resumes", "列表（分页）"),
            ("GET  /api/resumes/{id}", "详情"),
            ("PATCH /api/resumes/{id}/status", "更新状态"),
        ]),
        ("JDs 职位", "#FF6B6B", [
            ("POST /api/jds/create", "创建解析 JD"),
            ("GET  /api/jds", "列表（分页）"),
            ("GET  /api/jds/{id}", "详情"),
        ]),
        ("Match 匹配", "#45B7D1", [
            ("POST /api/match", "执行匹配"),
            ("GET  /api/match", "历史列表"),
            ("GET  /api/match/{id}", "结果详情"),
        ]),
        ("Historical 历史", "#96CEB4", [
            ("POST /api/historical-hires", "记录入职"),
            ("GET  /api/historical-hires", "历史入职列表"),
            ("DELETE /api/historical-hires/{id}", "删除记录"),
        ]),
        ("Outcomes 结果", "#DDA0DD", [
            ("POST /api/candidate-outcomes", "创建结果"),
            ("GET  /api/candidate-outcomes", "结果列表"),
            ("PATCH /api/candidate-outcomes/{id}", "更新结果"),
            ("DELETE /api/candidate-outcomes/{id}", "删除结果"),
        ]),
        ("System 系统", "#FFEAA7", [
            ("GET  /api/health", "健康检查"),
            ("GET  /api/health/ready", "就绪检查"),
            ("GET  /api/stats", "仪表盘统计"),
        ]),
    ]

    col_w = 180
    gap = 15
    start_x = 20
    for i, (title, color_str, endpoints) in enumerate(groups):
        x = start_x + i * (col_w + gap)
        y = 55
        r = tuple(int(color_str[j:j+2], 16) for j in (1, 3, 5))
        draw.rounded_rectangle([x, y, x + col_w, y + 28], radius=5, fill=r + (217,), outline=C["edge"], width=1)
        draw.text((x + 5, y + 4), title, fill=C["white"], font=font_s)
        for j, (endpoint, desc) in enumerate(endpoints):
            ey = y + 32 + j * 48
            draw.rectangle([x, ey, x + col_w, ey + 45], fill=C["white"], outline=C["edge"], width=1)
            draw.text((x + 3, ey + 2), endpoint, fill=C["text"], font=font_xs)
            draw.text((x + 3, ey + 23), desc, fill=C["arrow"], font=font_xs)

    img.save(OUT_DIR / "04_api_endpoints.png", dpi=(180, 180))
    print("[OK] 04_api_endpoints.png")


if __name__ == "__main__":
    OUT_DIR.mkdir(exist_ok=True)
    draw_system_architecture()
    draw_rag_pipeline()
    draw_er_diagram()
    draw_api_endpoints()
