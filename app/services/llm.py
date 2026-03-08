"""Unified LLM entry: dispatch provider calls for a given user by capability type."""

from collections.abc import AsyncGenerator
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User
from app.models.user_api_credential import UserApiCredential
from app.models.user_llm_config import UserLlmConfig
from app.services import glm
from app.utils.crypto import decrypt_api_key


PROVIDER_IMPL = {
    "glm": glm,
}

# Default base_url and model per provider when user has not set config
PROVIDER_DEFAULTS = {
    "glm": ("https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"),
}

ACCOUNT_LLM_HASH = "/static/account.html#llm"


def _default_provider_for(user: User, cap: str) -> str | None:
    if cap == "text":
        return user.default_provider_text
    if cap == "vision":
        return user.default_provider_vision
    if cap == "general":
        return user.default_provider_general
    return None


def _candidate_providers(user: User, capability_type: Literal["text", "vision", "general"]) -> list[str]:
    """Order of provider candidates: capability-specific first, then general."""
    if capability_type == "text":
        candidates = [user.default_provider_text, user.default_provider_general]
    elif capability_type == "vision":
        candidates = [user.default_provider_vision, user.default_provider_general]
    else:
        candidates = [user.default_provider_general]
    out = []
    seen = set()
    for p in candidates:
        if p and p not in seen and p in PROVIDER_IMPL:
            seen.add(p)
            out.append(p)
    return out


async def _resolve_provider_and_config(
    db: AsyncSession,
    user: User,
    capability_type: Literal["text", "vision", "general"],
) -> tuple[str, str, str | None]:
    """
    Resolve provider, model_name, and base_url for this user and capability.
    Returns (provider, model_name, base_url).
    Raises HTTPException 400 if no valid config (with link to account.html#llm&tab=...).
    """
    tab = capability_type
    link = f"{ACCOUNT_LLM_HASH}&tab={tab}"
    if not settings.credentials_encryption_key:
        raise HTTPException(
            status_code=500,
            detail="Server missing CREDENTIALS_ENCRYPTION_KEY",
        )

    candidates = _candidate_providers(user, capability_type)
    if not candidates:
        raise HTTPException(
            status_code=400,
            detail=f"未配置{_cap_label(capability_type)}的默认模型。请到个人中心「模型设置」配置：{link}",
        )

    # Load all configs for this user for this capability type
    configs_res = await db.execute(
        select(UserLlmConfig.provider, UserLlmConfig.base_url, UserLlmConfig.model_name).where(
            UserLlmConfig.user_id == user.id,
            UserLlmConfig.capability_type == capability_type,
        )
    )
    config_by_provider = {row[0]: (row[1], row[2] or "") for row in configs_res.all()}

    for provider in candidates:
        cred_res = await db.execute(
            select(UserApiCredential).where(
                UserApiCredential.user_id == user.id,
                UserApiCredential.provider == provider,
            )
        )
        cred = cred_res.scalar_one_or_none()
        if cred is None:
            continue
        base_url, model_name = config_by_provider.get(provider, (None, ""))
        if not model_name and provider in PROVIDER_DEFAULTS:
            _, model_name = PROVIDER_DEFAULTS[provider]
        if not base_url and provider in PROVIDER_DEFAULTS:
            base_url, _ = PROVIDER_DEFAULTS[provider]
        return (provider, model_name or "glm-4-flash", base_url)

    raise HTTPException(
        status_code=400,
        detail=f"未配置{_cap_label(capability_type)}的 API Key 或模型。请到个人中心「模型设置」配置：{link}",
    )


def _cap_label(cap: str) -> str:
    if cap == "text":
        return "文本模型"
    if cap == "vision":
        return "视觉模型"
    return "通用模型"


async def chat_for_user(
    db: AsyncSession,
    user: User,
    messages: list[dict],
    stream: bool = False,
    capability_type: Literal["text", "vision", "general"] = "text",
) -> str | AsyncGenerator[str, None]:
    """
    Resolve user's provider and config by capability type (with fallback to general),
    then call provider.

    - capability_type "text": for chat, plans (default_provider_text → default_provider_general).
    - capability_type "vision": for search photo, homework images (default_provider_vision → default_provider_general).
    - Missing credential or config -> 400 with link to account.html#llm&tab=...
    """
    provider, model_name, base_url = await _resolve_provider_and_config(
        db, user, capability_type
    )
    provider_mod = PROVIDER_IMPL[provider]

    res = await db.execute(
        select(UserApiCredential).where(
            UserApiCredential.user_id == user.id,
            UserApiCredential.provider == provider,
        )
    )
    cred = res.scalar_one_or_none()
    assert cred is not None  # _resolve_provider_and_config already ensured this

    api_key = decrypt_api_key(cred.api_key_encrypted, settings.credentials_encryption_key)
    default_base = PROVIDER_DEFAULTS.get(provider, ("", ""))[0]
    resolved_base_url = base_url or default_base

    if stream:
        return provider_mod.chat_stream(
            messages, api_key=api_key, model=model_name, base_url=resolved_base_url
        )
    return await provider_mod.chat(
        messages, api_key=api_key, model=model_name, base_url=resolved_base_url
    )
