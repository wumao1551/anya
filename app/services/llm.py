"""Unified LLM entry: dispatch provider calls for a given user."""

from collections.abc import AsyncGenerator

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User
from app.models.user_api_credential import UserApiCredential
from app.services import glm
from app.utils.crypto import decrypt_api_key


PROVIDER_IMPL = {
    "glm": glm,
}


async def chat_for_user(
    db: AsyncSession,
    user: User,
    messages: list[dict],
    stream: bool = False,
) -> str | AsyncGenerator[str, None]:
    """
    Resolve user's default provider and encrypted API key, then call provider.

    - Missing credential -> 400, ask user to configure in settings
    - Unsupported provider -> 400
    """
    provider = user.default_provider or "glm"
    if provider not in PROVIDER_IMPL:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    if not settings.credentials_encryption_key:
        raise HTTPException(
            status_code=500, detail="Server missing CREDENTIALS_ENCRYPTION_KEY"
        )

    res = await db.execute(
        select(UserApiCredential).where(
            UserApiCredential.user_id == user.id,
            UserApiCredential.provider == provider,
        )
    )
    cred = res.scalar_one_or_none()
    if cred is None:
        raise HTTPException(
            status_code=400,
            detail="Missing API key for provider; configure it in /api/settings/llm",
        )

    api_key = decrypt_api_key(cred.api_key_encrypted, settings.credentials_encryption_key)
    provider_mod = PROVIDER_IMPL[provider]

    if stream:
        return provider_mod.chat_stream(messages, api_key=api_key)
    return await provider_mod.chat(messages, api_key=api_key)

