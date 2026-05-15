"""轻量 API 认证依赖"""

import logging
from typing import Optional

from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

logger = logging.getLogger(__name__)

security_scheme = HTTPBearer(auto_error=False)


async def require_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security_scheme),
) -> bool:
    """验证 API 请求认证。

    如果 settings.auth_api_key 为空且显式允许开发绕过，跳过认证。
    否则要求 Authorization: Bearer <auth_api_key> 头。
    """
    if not settings.auth_api_key and settings.allow_unauthenticated_dev:
        return True

    if not settings.auth_api_key:
        raise HTTPException(status_code=401, detail="Authentication is not configured")

    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    if credentials.credentials != settings.auth_api_key:
        logger.warning(f"Invalid API key attempt: {credentials.credentials[:8]}...")
        raise HTTPException(status_code=403, detail="Invalid API key")

    return True
