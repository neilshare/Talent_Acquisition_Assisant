"""PII 识别与脱敏服务"""

import re
import hashlib
from typing import Optional

from cryptography.fernet import Fernet

from app.config import settings


class PIIService:
    """个人身份信息识别与加密服务"""

    def __init__(self):
        # 从配置密钥派生 Fernet 密钥（32 字节 base64）
        key_bytes = hashlib.sha256(settings.pii_encryption_key.encode()).digest()
        self._fernet = Fernet(__import__("base64").urlsafe_b64encode(key_bytes))

    # ── 识别模式 ──

    EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
    PHONE_CN_PATTERN = re.compile(r"1[3-9]\d{9}")  # 中国手机号
    PHONE_US_PATTERN = re.compile(r"\+?1?\s*\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")
    SECTION_HEADING_KEYWORDS = {
        "个人概述",
        "个人简介",
        "自我评价",
        "工作经历",
        "项目经历",
        "教育背景",
        "技能清单",
        "专业技能",
        "求职意向",
        "联系方式",
        "summary",
        "profile",
        "objective",
        "experience",
        "education",
        "skills",
        "certifications",
        "contact",
    }

    def detect_email(self, text: str) -> Optional[str]:
        matches = self.EMAIL_PATTERN.search(text)
        return matches.group(0) if matches else None

    def detect_phone(self, text: str) -> Optional[str]:
        for pattern in [self.PHONE_CN_PATTERN, self.PHONE_US_PATTERN]:
            matches = pattern.search(text)
            if matches:
                return matches.group(0)
        return None

    def detect_name(self, text: str) -> Optional[str]:
        """
        尝试从简历文本中识别姓名。
        策略：简历开头通常是姓名行（第一行非空文本），
        或用 spaCy NER 识别 PERSON 实体。
        """
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        # 简历第一行通常是姓名（不含技能关键词，长度 2-4 个字符或 2-3 个单词）
        if lines:
            first_line = lines[0]
            # 简单启发式：第一行较短且不含常见非姓名词汇
            if self.is_plausible_name(first_line):
                return first_line
        return None

    def is_plausible_name(self, value: Optional[str]) -> bool:
        """Return true when a short line looks like a person name, not a resume heading."""
        if not value:
            return False
        candidate = value.strip()
        if not candidate or len(candidate) >= 40:
            return False
        normalized = candidate.lower()
        if any(keyword in normalized for keyword in self.SECTION_HEADING_KEYWORDS):
            return False
        if "简历" in candidate or "应聘" in candidate:
            return False
        if self.EMAIL_PATTERN.search(candidate) or self.PHONE_CN_PATTERN.search(candidate):
            return False
        return True

    def redact_pii(self, text: str) -> tuple[str, dict]:
        """
        从文本中删除 PII 并返回 (脱敏文本, PII字典)。

        PII 字典：{name, email, phone, address}
        """
        pii_data = {
            "name": self.detect_name(text),
            "email": self.detect_email(text),
            "phone": self.detect_phone(text),
            "address": None,
        }

        redacted = text
        if pii_data["email"]:
            redacted = redacted.replace(pii_data["email"], "[EMAIL_REDACTED]")
        if pii_data["phone"]:
            redacted = redacted.replace(pii_data["phone"], "[PHONE_REDACTED]")
        if pii_data["name"]:
            redacted = redacted.replace(pii_data["name"], "[NAME_REDACTED]", 1)

        return redacted, pii_data

    def encrypt(self, plaintext: Optional[str]) -> Optional[str]:
        """加密 PII 字段"""
        if not plaintext:
            return None
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: Optional[str]) -> Optional[str]:
        """解密 PII 字段"""
        if not ciphertext:
            return None
        return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")


pii_service = PIIService()
