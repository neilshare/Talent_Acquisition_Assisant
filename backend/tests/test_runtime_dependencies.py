import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class RuntimeDependencyConfigTests(unittest.TestCase):
    def test_requirements_include_sqlite_runtime_and_exclude_postgres_runtime(self):
        requirements = (ROOT / "backend" / "requirements.txt").read_text()

        self.assertIn("aiosqlite", requirements)
        self.assertIn("sqlite-vec", requirements)
        self.assertNotIn("asyncpg", requirements)
        self.assertNotIn("pgvector", requirements)

    def test_env_example_documents_sqlite_default(self):
        env_example = (ROOT / "backend" / ".env.example").read_text()

        self.assertIn("DATABASE_URL=sqlite+aiosqlite:///data/agent_ta.db", env_example)
        self.assertIn("ALLOW_UNAUTHENTICATED_DEV=true", env_example)
        self.assertIn("RESUME_EXTRACT_TIMEOUT_SECONDS=", env_example)

    def test_docker_compose_does_not_define_postgres_service(self):
        compose = (ROOT / "docker-compose.yml").read_text()

        self.assertNotIn("pgvector/pgvector", compose)
        self.assertNotIn("POSTGRES_", compose)
        self.assertIn("sqlite+aiosqlite:////app/data/agent_ta.db", compose)
