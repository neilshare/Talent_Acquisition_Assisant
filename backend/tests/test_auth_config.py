import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.config import settings, validate_runtime_settings
from app.middleware.auth import require_auth


class AuthConfigTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_auth_key_requires_explicit_dev_bypass(self):
        with patch.object(settings, "auth_api_key", ""), patch.object(
            settings, "allow_unauthenticated_dev", False, create=True
        ):
            with self.assertRaises(HTTPException) as ctx:
                await require_auth(None)
        self.assertEqual(ctx.exception.status_code, 401)

    async def test_empty_auth_key_allowed_when_dev_bypass_enabled(self):
        with patch.object(settings, "auth_api_key", ""), patch.object(
            settings, "allow_unauthenticated_dev", True, create=True
        ):
            self.assertTrue(await require_auth(None))

    def test_production_rejects_default_pii_key(self):
        with patch.object(settings, "environment", "production", create=True), patch.object(
            settings, "pii_encryption_key", "dev-only-change-in-production-32bytes!"
        ), patch.object(settings, "auth_api_key", "secret"):
            with self.assertRaisesRegex(RuntimeError, "PII_ENCRYPTION_KEY"):
                validate_runtime_settings()
