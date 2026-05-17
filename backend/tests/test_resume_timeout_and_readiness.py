import asyncio
import unittest
from unittest.mock import patch

from app.api.routes.resumes import _parse_resume_with_timeout
from app.config import settings
from app.models.schemas import ParsedResume


class ResumeTimeoutReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def test_resume_parse_returns_empty_structured_data_on_timeout(self):
        async def slow_call(*args, **kwargs):
            await asyncio.sleep(0.2)
            return {"summary": "too slow"}

        with patch("app.api.routes.resumes.deepseek.chat_json", side_effect=slow_call), patch.object(
            settings, "resume_extract_timeout_seconds", 0.01, create=True
        ):
            structured, confidence = await _parse_resume_with_timeout("candidate text")

        self.assertIsInstance(structured, ParsedResume)
        self.assertEqual(confidence, 0.0)
        self.assertEqual(structured.summary, "")

    async def test_resume_parse_uses_dedicated_model_and_max_tokens(self):
        captured = {}

        async def fast_call(*args, **kwargs):
            captured.update(kwargs)
            return {
                "summary": "ok",
                "work_experiences": [],
                "education": [],
                "skills": [],
                "certifications": [],
                "languages": [],
                "total_years_experience": 1,
                "most_recent_title": "Research Assistant",
                "seniority_level": "junior",
                "industry_domains": [],
                "location": "",
                "willing_to_relocate": False,
            }

        with patch("app.api.routes.resumes.deepseek.chat_json", side_effect=fast_call), patch.object(
            settings, "resume_extract_model", "deepseek-v4-flash", create=True
        ), patch.object(
            settings, "resume_extract_max_tokens", 2048, create=True
        ):
            await _parse_resume_with_timeout("candidate text")

        self.assertEqual(captured["model"], "deepseek-v4-flash")
        self.assertEqual(captured["max_tokens"], 2048)
