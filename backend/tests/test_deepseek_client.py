import unittest

from app.services.deepseek_client import DeepSeekClient


class DeepSeekClientParseTests(unittest.TestCase):
    def setUp(self):
        self.client = DeepSeekClient()

    def test_parse_json_accepts_trailing_text_after_valid_object(self):
        content = """
        {
          "ranked_candidates": [
            {"rank": 1, "resume_id": "resume-1"}
          ]
        }

        Note: ranking completed successfully.
        """

        parsed = self.client._parse_json(content)

        self.assertEqual(parsed["ranked_candidates"][0]["resume_id"], "resume-1")

    def test_parse_json_accepts_preface_before_valid_object(self):
        content = """
        Here is the requested JSON:
        {
          "ranked_candidates": [
            {"rank": 1, "resume_id": "resume-2"}
          ]
        }
        """

        parsed = self.client._parse_json(content)

        self.assertEqual(parsed["ranked_candidates"][0]["resume_id"], "resume-2")
