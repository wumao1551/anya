"""智谱 GLM Provider（OpenAI 兼容接口）。"""
import json
from collections.abc import AsyncGenerator

import httpx

# 智谱 OpenAI 兼容 Chat Completions endpoint
DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
CHAT_COMPLETIONS_PATH = "/chat/completions"
DEFAULT_MODEL = "glm-4-flash"


async def chat(
    messages: list[dict],
    api_key: str,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
) -> str:
    """
    非流式调用：返回完整回复文本。
    """
    if not api_key:
        raise ValueError("api_key is required")
    url = base_url.rstrip("/") + CHAT_COMPLETIONS_PATH
    payload = {"model": model, "messages": messages, "stream": False}
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"GLM request failed: {resp.status_code}")
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def chat_stream(
    messages: list[dict],
    api_key: str,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
) -> AsyncGenerator[str, None]:
    """
    流式调用：yield 每个 content delta 字符串。
    """
    if not api_key:
        raise ValueError("api_key is required")
    url = base_url.rstrip("/") + CHAT_COMPLETIONS_PATH
    payload = {"model": model, "messages": messages, "stream": True}
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream(
            "POST", url, json=payload, headers=headers
        ) as resp:
            if resp.status_code != 200:
                raise RuntimeError(f"GLM stream request failed: {resp.status_code}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                payload_line = line[6:].strip()
                if payload_line == "[DONE]":
                    return
                try:
                    obj = json.loads(payload_line)
                    delta = obj.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content")
                    if content:
                        yield content
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue
