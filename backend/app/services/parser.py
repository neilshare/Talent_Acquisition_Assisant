"""文档解析服务 -- 从 PDF/DOCX 提取纯文本"""

import hashlib
import io
import re

import docx


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """从 PDF 字节流提取文本"""
    import fitz  # PyMuPDF

    doc = fitz.open(stream=file_bytes, filetype="pdf")
    texts = []
    for page in doc:
        texts.append(page.get_text())
    doc.close()
    return "\n".join(texts)


def extract_text_from_docx(file_bytes: bytes) -> str:
    """从 DOCX 字节流提取文本"""
    doc = docx.Document(io.BytesIO(file_bytes))
    texts = []
    for para in doc.paragraphs:
        if para.text.strip():
            texts.append(para.text.strip())

    # 也提取表格中的文本
    for table in doc.tables:
        for row in table.rows:
            row_text = []
            for cell in row.cells:
                if cell.text.strip():
                    row_text.append(cell.text.strip())
            if row_text:
                texts.append(" | ".join(row_text))

    return "\n".join(texts)


def extract_text_from_txt(file_bytes: bytes) -> str:
    """从 TXT 字节流提取文本"""
    return file_bytes.decode("utf-8", errors="replace")


def extract_text(filename: str, file_bytes: bytes) -> tuple[str, str]:
    """
    根据文件扩展名提取文本。

    返回: (raw_text, source_hash)
    """
    source_hash = hashlib.sha256(file_bytes).hexdigest()

    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        raw_text = extract_text_from_pdf(file_bytes)
    elif lower_name.endswith(".docx"):
        raw_text = extract_text_from_docx(file_bytes)
    elif lower_name.endswith(".txt"):
        raw_text = extract_text_from_txt(file_bytes)
    else:
        raise ValueError(f"不支持的文件格式: {filename}（仅支持 PDF、DOCX、TXT）")

    # 清理文本
    raw_text = clean_text(raw_text)

    if not raw_text.strip():
        raise ValueError("未能从文件中提取到文本内容，请检查文件是否包含可提取的文字")

    return raw_text, source_hash


def clean_text(text: str) -> str:
    """清理文本中的多余空白和特殊字符"""
    # 合并多个空白行
    text = re.sub(r"\n{3,}", "\n\n", text)
    # 移除行首行尾多余空白
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(lines)
