import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class DeveloperCommandTests(unittest.TestCase):
    def test_vite_proxy_matches_backend_port(self):
        vite_config = (ROOT / "frontend" / "vite.config.ts").read_text()
        self.assertIn("localhost:8000", vite_config)
        self.assertNotIn("localhost:8001", vite_config)

    def test_makefile_has_backend_test_target(self):
        makefile = (ROOT / "Makefile").read_text()
        self.assertIn("test-backend:", makefile)
        self.assertIn("cd backend && venv/bin/python -m unittest discover -s tests", makefile)
