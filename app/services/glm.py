"""智谱 GLM Provider（OpenAI 兼容接口）。"""
import json
from collections.abc import AsyncGenerator

import httpx

# 智谱 OpenAI 兼容 Chat Completions endpoint
DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
CHAT_COMPLETIONS_PATH = "/chat/completions"
DEFAULT_MODEL = "glm-4-flash"
# 视觉/多模态请求耗时长，读超时设为 5 分钟
HTTP_READ_TIMEOUT = 300.0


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
    async with httpx.AsyncClient(timeout=HTTP_READ_TIMEOUT) as client:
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
    async with httpx.AsyncClient(timeout=HTTP_READ_TIMEOUT) as client:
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


def build_vision_message(
    prompt: str,
    *,
    image_url: str | None = None,
    image_base64: str | None = None,
    mime_type: str = "image/jpeg",
) -> dict:
    """
    Build a multimodal user message for GLM Vision (OpenAI compatible schema).

    Puts image first so the vision model clearly receives the image; then text instruction.
    content: [
      {"type": "image_url", "image_url": {"url": "..."}},
      {"type": "text", "text": "..."}
    ]
    """
    if not image_url and not image_base64:
        raise ValueError("image_url or image_base64 is required")

    if image_url:
        image_part = {"type": "image_url", "image_url": {"url": image_url}}
    else:
        data_uri = f"data:{mime_type};base64,{image_base64}"
        image_part = {"type": "image_url", "image_url": {"url": data_uri}}
    text_part = {"type": "text", "text": prompt}
    parts: list[dict] = [image_part, text_part]

    return {"role": "user", "content": parts}


async def chat_with_image(
    prompt: str,
    *,
    api_key: str,
    image_url: str | None = None,
    image_base64: str | None = None,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
) -> str:
    """
    Convenience wrapper for GLM Vision: text + image → answer text.
    """
    message = build_vision_message(
        prompt,
        image_url=image_url,
        image_base64=image_base64,
    )
    return await chat([message], api_key=api_key, model=model, base_url=base_url)

