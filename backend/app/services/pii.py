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
            skip_keywords = ["resume", "cv", "简历", "curriculum", "vitae", "summary",
                             "objective", "profile", "experience", "education",
                             "工作经历", "教育背景", "个人简历", "应聘"]
            if (len(first_line) < 40
                    and not any(kw in first_line.lower() for kw in skip_keywords)
                    and not self.EMAIL_PATTERN.search(first_line)
                    and not self.PHONE_CN_PATTERN.search(first_line)):
                return first_line
        return None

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
