import unittest


class AppSmokeTests(unittest.TestCase):
    def test_fastapi_app_imports(self):
        from app.main import app

        self.assertEqual(app.title, "Agent_TA - HR 人才招聘智能助手")

    def test_database_engine_uses_sqlite(self):
        from app.database import engine

        self.assertEqual(engine.url.drivername, "sqlite+aiosqlite")
