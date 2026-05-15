import unittest

from app.database import validate_sqlite_database_url


class DatabaseConfigTests(unittest.TestCase):
    def test_accepts_sqlite_aiosqlite_urls(self):
        validate_sqlite_database_url("sqlite+aiosqlite:///data/agent_ta.db")
        validate_sqlite_database_url("sqlite+aiosqlite:////app/data/agent_ta.db")

    def test_rejects_postgresql_urls(self):
        with self.assertRaisesRegex(RuntimeError, "SQLite"):
            validate_sqlite_database_url("postgresql+asyncpg://agent_ta:dev@db/agent_ta")
