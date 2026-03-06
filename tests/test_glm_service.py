"""Tests for GLM service (mock httpx, no real API call)."""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.glm import chat, chat_stream, chat_with_image


@pytest.mark.asyncio
async def test_chat_non_stream_returns_content():
    """Non-stream: mock httpx returns JSON with choices[0].message.content; assert content."""
    fake_content = "你好，我是助手。"
    fake_body = {
        "choices": [
            {"message": {"role": "assistant", "content": fake_content}}
        ]
    }

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_post = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = fake_body  # httpx Response.json() is sync
        mock_post.return_value = mock_resp
        mock_client_cls.return_value.__aenter__.return_value.post = mock_post

        result = await chat(
            [{"role": "user", "content": "hi"}],
            api_key="fake-key",
        )
        assert result == fake_content
        mock_post.assert_called_once()
        call_kw = mock_post.call_args[1]
        assert call_kw["json"]["stream"] is False
        assert call_kw["json"]["messages"] == [{"role": "user", "content": "hi"}]


@pytest.mark.asyncio
async def test_chat_non_stream_no_api_key_raises():
    """No API key: raises ValueError."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        with pytest.raises(ValueError):
            await chat([{"role": "user", "content": "hi"}], api_key="")
        mock_client_cls.assert_not_called()


@pytest.mark.asyncio
async def test_chat_non_stream_bad_status_raises():
    """Non-stream 4xx/5xx: raises."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_post = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_post.return_value = mock_resp
        mock_client_cls.return_value.__aenter__.return_value.post = mock_post

        with pytest.raises(RuntimeError):
            await chat([{"role": "user", "content": "hi"}], api_key="fake-key")


@pytest.mark.asyncio
async def test_chat_stream_yields_chunks():
    """Stream: mock SSE lines; assert collected content contains expected string."""
    sse_lines = [
        "data: " + json.dumps({"choices": [{"delta": {"content": "你"}}]}),
        "data: " + json.dumps({"choices": [{"delta": {"content": "好"}}]}),
        "data: " + json.dumps({"choices": [{"delta": {"content": "。"}}]}),
        "data: [DONE]",
    ]

    async def fake_aiter_lines():
        for line in sse_lines:
            yield line

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.aiter_lines = fake_aiter_lines  # callable returning async gen

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_stream_ctx = MagicMock()
        mock_stream_ctx.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_stream_ctx.__aexit__ = AsyncMock(return_value=None)
        # stream() is sync, returns async context manager
        mock_stream = MagicMock(return_value=mock_stream_ctx)
        mock_client_cls.return_value.__aenter__.return_value.stream = mock_stream

        chunks = []
        async for c in chat_stream(
            [{"role": "user", "content": "hi"}],
            api_key="fake-key",
        ):
            chunks.append(c)
        full = "".join(chunks)
        assert full == "你好。"
        assert "好" in full


@pytest.mark.asyncio
async def test_chat_with_image_builds_multimodal_payload():
    """chat_with_image should build text+image_url content and succeed."""
    fake_content = "这是图片题目的解析。"
    fake_body = {
        "choices": [
            {"message": {"role": "assistant", "content": fake_content}}
        ]
    }
    image_url = "https://example.com/image.jpg"

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_post = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = fake_body
        mock_post.return_value = mock_resp
        mock_client_cls.return_value.__aenter__.return_value.post = mock_post

        result = await chat_with_image(
            "请解这道题",
            api_key="fake-key",
            image_url=image_url,
        )
        assert result == fake_content

        mock_post.assert_called_once()
        payload = mock_post.call_args.kwargs["json"]
        msgs = payload["messages"]
        assert len(msgs) == 1
        content = msgs[0]["content"]
        # content[0] is text, content[1] is image_url
        assert content[0]["type"] == "text"
        assert content[1]["type"] == "image_url"
        assert content[1]["image_url"]["url"] == image_url
