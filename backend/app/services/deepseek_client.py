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
        """尝试从响应中解析 JSON，支持 markdown 代码块包裹与深度自修复"""
        content = content.strip()

        # 1. 尝试直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # 2. 尝试从 markdown 代码块中提取
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
        if match:
            extracted = match.group(1).strip()
            try:
                return json.loads(extracted)
            except json.JSONDecodeError:
                # 对提取出的内容进行修补后再解析
                repaired = repair_json_string(extracted)
                try:
                    return json.loads(repaired)
                except json.JSONDecodeError:
                    pass

        # 3. 尝试提取最外层 JSON 结构
        extracted_outer = extract_outermost_json(content)
        try:
            return json.loads(extracted_outer)
        except json.JSONDecodeError:
            pass

        # 4. 对整个提取的内容进行修复后再试
        repaired_full = repair_json_string(extracted_outer)
        try:
            return json.loads(repaired_full)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON 自修复解析依然失败: {e}. 修复前: {content[:300]}... 修复后: {repaired_full[:300]}...")

        logger.warning(f"DeepSeek 返回内容无法解析为 JSON: {content[:500]}...")
        raise ValueError("无法从 DeepSeek 响应中解析 JSON")

def repair_json_string(s: str) -> str:
    """修复杂乱或不合规的 JSON 字符串使其符合标准 JSON 格式"""
    s = s.strip()
    if not s:
        return s

    # 1. 移除可能存在的注释
    # 移除单行 // 或 # 注释
    s = re.sub(r'(?<!:)\/\/[^\n]*', '', s)
    s = re.sub(r'(?<!:)#[^\n]*', '', s)
    # 移除多行 /* ... */ 注释
    s = re.sub(r'\/\*.*?\*\/', '', s, flags=re.DOTALL)

    # 2. 替换 Python/JS 常见关键字
    s = re.sub(r'\bTrue\b', 'true', s)
    s = re.sub(r'\bFalse\b', 'false', s)
    s = re.sub(r'\bNone\b', 'null', s)
    s = re.sub(r'\bNaN\b', 'null', s)

    # 3. 修复单引号包裹的键和值
    # 修复键: 'key': -> "key":
    s = re.sub(r"'(?P<key>\w+)'\s*:", r'"\g<key>":', s)
    # 修复值: : 'value' -> : "value"
    s = re.sub(r":\s*'([^']*)'", r': "\1"', s)
    # 修复列表值或逗号隔开的值: ['value1', 'value2'] -> ["value1", "value2"]
    s = re.sub(r"([\[,])\s*'([^']*)'", r'\1 "\2"', s)
    # 修复以 ' 结尾的值: "value', -> "value", 或 "value'} -> "value"}
    s = re.sub(r"'(\s*[,\]\}])", r'"\1', s)

    # 4. 移除多余的逗号（trailing commas）
    s = re.sub(r',\s*\}', '}', s)
    s = re.sub(r',\s*\]', ']', s)

    # 5. 替换未转义的控制字符（如字符串中的实际换行符）
    def replace_newlines(match):
        return match.group(0).replace('\n', '\\n').replace('\r', '\\r')
    s = re.sub(r'"[^"\\]*(?:\\.[^"\\]*)*"', replace_newlines, s)

    return s

def extract_outermost_json(s: str) -> str:
    """提取包含在文本中的最外层 JSON 结构（对象 {} 或 数组 []）"""
    start_brace = s.find('{')
    start_bracket = s.find('[')

    if start_brace == -1 and start_bracket == -1:
        return s

    start_idx = min(x for x in (start_brace, start_bracket) if x != -1)

    # 匹配对应括号
    open_char = s[start_idx]
    close_char = '}' if open_char == '{' else ']'

    count = 0
    end_idx = -1
    for i in range(start_idx, len(s)):
        if s[i] == open_char:
            count += 1
        elif s[i] == close_char:
            count -= 1
            if count == 0:
                end_idx = i
                break

    if end_idx != -1:
        return s[start_idx:end_idx + 1]
    return s[start_idx:]

def coerce_resume_data(data: dict) -> dict:
    """强制转换并校准简历字典数据以符合 ParsedResume Pydantic 结构"""
    if not isinstance(data, dict):
        return {}

    # 1. 净化 skills
    skills = data.get("skills", [])
    cleaned_skills = []
    if isinstance(skills, list):
        for s in skills:
            if isinstance(s, str):
                cleaned_skills.append({"name": s, "years": None, "level": None})
            elif isinstance(s, dict):
                name = s.get("name") or s.get("skill") or ""
                if name:
                    years = s.get("years")
                    try:
                        years = float(years) if years is not None else None
                    except (ValueError, TypeError):
                        years = None
                    cleaned_skills.append({
                        "name": str(name),
                        "years": years,
                        "level": s.get("level"),
                    })
    data["skills"] = cleaned_skills

    # 2. 净化 work_experiences
    work = data.get("work_experiences", [])
    cleaned_work = []
    if isinstance(work, list):
        for w in work:
            if isinstance(w, dict):
                cleaned_work.append({
                    "company": str(w.get("company", "") or ""),
                    "title": str(w.get("title", "") or ""),
                    "start_date": str(w.get("start_date", "") or ""),
                    "end_date": str(w.get("end_date", "") or ""),
                    "description": str(w.get("description", "") or ""),
                })
            elif isinstance(w, str):
                cleaned_work.append({
                    "company": "",
                    "title": "",
                    "start_date": "",
                    "end_date": "",
                    "description": w,
                })
    data["work_experiences"] = cleaned_work

    # 3. 净化 education
    edu = data.get("education", [])
    cleaned_edu = []
    if isinstance(edu, list):
        for e in edu:
            if isinstance(e, dict):
                cleaned_edu.append({
                    "school": str(e.get("school", "") or ""),
                    "degree": str(e.get("degree", "") or ""),
                    "field": str(e.get("field", "") or ""),
                    "start_date": str(e.get("start_date", "") or ""),
                    "end_date": str(e.get("end_date", "") or ""),
                })
    data["education"] = cleaned_edu

    # 4. 其它字段强制类型转换
    for list_key in ("certifications", "languages", "industry_domains"):
        val = data.get(list_key, [])
        if not isinstance(val, list):
            val = [str(val)] if val else []
        data[list_key] = [str(v) for v in val if v]

    # total_years_experience
    tye = data.get("total_years_experience")
    if tye is not None:
        try:
            data["total_years_experience"] = float(tye)
        except (ValueError, TypeError):
            data["total_years_experience"] = None

    # willing_to_relocate
    wtr = data.get("willing_to_relocate")
    if isinstance(wtr, str):
        data["willing_to_relocate"] = wtr.lower() in ("true", "yes", "1", "willing")
    else:
        data["willing_to_relocate"] = bool(wtr)

    # 默认兜底字段确保存在
    for k, default in [("summary", ""), ("most_recent_title", ""), ("seniority_level", ""), ("location", "")]:
        if k not in data or data[k] is None:
            data[k] = default
        else:
            data[k] = str(data[k])

    return data

def coerce_jd_data(data: dict) -> dict:
    """强制转换并校准 JD 字典数据以符合 ParsedJD Pydantic 结构"""
    if not isinstance(data, dict):
        return {}

    # 1. 净化 required_skills 与 preferred_skills
    for skill_key, importance in [("required_skills", "must_have"), ("preferred_skills", "nice_to_have")]:
        skills = data.get(skill_key, [])
        cleaned = []
        if isinstance(skills, list):
            for s in skills:
                if isinstance(s, str):
                    cleaned.append({"skill": s, "importance": importance, "min_years": None})
                elif isinstance(s, dict):
                    name = s.get("skill") or s.get("name") or ""
                    if name:
                        min_years = s.get("min_years") or s.get("years")
                        try:
                            min_years = float(min_years) if min_years is not None else None
                        except (ValueError, TypeError):
                            min_years = None
                        cleaned.append({
                            "skill": str(name),
                            "importance": str(s.get("importance", importance)),
                            "min_years": min_years,
                        })
        data[skill_key] = cleaned

    # 2. 净化 education_required
    edu = data.get("education_required", [])
    cleaned_edu = []
    if isinstance(edu, list):
        for e in edu:
            if isinstance(e, dict):
                cleaned_edu.append({
                    "school": str(e.get("school", "") or ""),
                    "degree": str(e.get("degree", "") or ""),
                    "field": str(e.get("field", "") or ""),
                    "start_date": str(e.get("start_date", "") or ""),
                    "end_date": str(e.get("end_date", "") or ""),
                })
    data["education_required"] = cleaned_edu

    # 3. 其它字段强制转换
    for list_key in ("certifications_required", "responsibilities_summary", "language_requirements"):
        val = data.get(list_key, [])
        if not isinstance(val, list):
            val = [str(val)] if val else []
        data[list_key] = [str(v) for v in val if v]

    for float_key in ("min_total_years_experience", "salary_range_min", "salary_range_max"):
        val = data.get(float_key)
        if val is not None:
            try:
                data[float_key] = float(val)
            except (ValueError, TypeError):
                data[float_key] = None

    for str_key in ("title", "department", "location", "seniority_level", "industry_domain", "remote_policy"):
        if str_key not in data or data[str_key] is None:
            data[str_key] = ""
        else:
            data[str_key] = str(data[str_key])

    return data

    async def close(self):
        """释放资源（如需清理 httpx 客户端）"""
        pass


# 全局单例（延迟读取 settings，可安全在 import 时创建）
deepseek = DeepSeekClient()
