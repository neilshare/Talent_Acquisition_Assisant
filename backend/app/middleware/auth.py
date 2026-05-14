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

    如果 settings.auth_api_key 为空（开发模式），跳过认证。
    否则要求 Authorization: Bearer <auth_api_key> 头。
    """
    if not settings.auth_api_key:
        return True

    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    if credentials.credentials != settings.auth_api_key:
        logger.warning(f"Invalid API key attempt: {credentials.credentials[:8]}...")
        raise HTTPException(status_code=403, detail="Invalid API key")

    return True
