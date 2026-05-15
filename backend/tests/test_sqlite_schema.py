import os
import sqlite3
import tempfile
import unittest
from pathlib import Path


class SQLiteSchemaTests(unittest.TestCase):
    def test_alembic_migrations_apply_to_sqlite_database(self):
        backend_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "migration.db"
            command = (
                f"cd {backend_dir} && "
                f"DATABASE_URL=sqlite+aiosqlite:///{db_path} "
                "venv/bin/alembic upgrade head"
            )
            self.assertEqual(os.system(command), 0)

            conn = sqlite3.connect(db_path)
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
                )
            }
            jd_columns = {
                row[1]
                for row in conn.execute("PRAGMA table_info(jds)")
            }
            conn.close()

        self.assertIn("resumes", tables)
        self.assertIn("resume_chunks", tables)
        self.assertIn("candidate_outcomes", tables)
        self.assertIn("match_results", tables)
        self.assertIn("vacancy_count", jd_columns)
