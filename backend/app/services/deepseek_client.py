"""DeepSeek API 调用封装"""

import json
import logging
import re
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.config import settings

logger = logging.getLogger(__name__)


def _is_transient_error(exception: Exception) -> bool:
    """仅对瞬态错误重试：超时、429、5xx"""
    if isinstance(exception, httpx.TimeoutException):
        return True
    if isinstance(exception, httpx.HTTPStatusError):
        status = exception.response.status_code
        return status == 429 or status >= 500
    return False


class DeepSeekClient:
    """DeepSeek API 客户端 -- 每次请求时从 settings 延迟读取 API key"""

    def _get_base_url(self) -> str:
        return settings.deepseek_base_url.rstrip("/")

    def _get_api_key(self) -> str:
        return settings.deepseek_api_key

    def _get_model(self) -> str:
        return settings.deepseek_model

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._get_base_url(),
            headers={
                "Authorization": f"Bearer {self._get_api_key()}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(120.0),
        )

    @retry(
        retry=retry_if_exception(_is_transient_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    async def _call_api(self, payload: dict) -> dict:
        async with self._build_client() as client:
            resp = await client.post("/v1/chat/completions", json=payload)
            resp.raise_for_status()
            return resp.json()

    async def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
        max_tokens: int = 4096,
        model: str | None = None,
    ) -> dict[str, Any]:
        """
        调用 DeepSeek API 并解析 JSON 响应。

        返回解析后的 dict。如 JSON 解析失败，尝试从 markdown 代码块中提取。
        仅当疑似 response_format 不兼容时回退为无格式调用。
        """
        payload = {
            "model": model or self._get_model(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }

        logger.info(f"调用 DeepSeek API: model={payload['model']}, tokens_max={max_tokens}")

        try:
            result = await self._call_api(payload)
            content = result["choices"][0]["message"]["content"]
            return self._parse_json(content)
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            resp_body = ""
            try:
                resp_body = e.response.text[:500]
            except Exception:
                pass
            if code == 400 and "response_format" in str(e).lower():
                logger.info("response_format 不支持，回退为无格式调用")
                payload.pop("response_format", None)
                try:
                    result = await self._call_api(payload)
                    content = result["choices"][0]["message"]["content"]
                    return self._parse_json(content)
                except Exception as fallback_error:
                    logger.error("DeepSeek 回退调用也失败: model=%s error=%s",
                                 payload.get("model"), fallback_error)
                    raise
            logger.error("DeepSeek HTTP %s: model=%s body=%s", code, payload.get("model"), resp_body)
            raise
        except Exception as e:
            logger.error("DeepSeek API 调用失败: model=%s error=%s type=%s",
                         payload.get("model"), e, type(e).__name__)
            raise

    async def chat_text(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        """调用 DeepSeek API 返回纯文本"""
        payload = {
            "model": self._get_model(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        logger.info(f"调用 DeepSeek API (text): model={self._get_model()}")
        result = await self._call_api(payload)
        return result["choices"][0]["message"]["content"]

    def _parse_json(self, content: str) -> dict:
        """尝试从响应中解析 JSON，支持 markdown 代码块包裹"""
        content = content.strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass

        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        logger.warning(f"DeepSeek 返回内容无法解析为 JSON: {content[:500]}...")
        raise ValueError("无法从 DeepSeek 响应中解析 JSON")

    async def close(self):
        """释放资源（如需清理 httpx 客户端）"""
        pass


# 全局单例（延迟读取 settings，可安全在 import 时创建）
deepseek = DeepSeekClient()
