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
