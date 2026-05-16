import unittest

from app.services.pii import PIIService


class PIIServiceTests(unittest.TestCase):
    def test_detect_name_ignores_resume_section_headings(self):
        service = PIIService()

        name = service.detect_name("个人概述\n8 年 ADAS 系统开发经验")

        self.assertIsNone(name)

    def test_detect_name_accepts_short_person_name(self):
        service = PIIService()

        name = service.detect_name("Alice Chen\nBackend Engineer")

        self.assertEqual(name, "Alice Chen")
