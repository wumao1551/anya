"""User settings routes (LLM providers and encrypted API keys)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.user_api_credential import UserApiCredential
from app.schemas.settings import (
    CredentialStatusResponse,
    LLMSettingsResponse,
    ProviderStatus,
    SetDefaultProviderRequest,
    SetDefaultProviderResponse,
    UpsertCredentialRequest,
)
from app.utils.crypto import encrypt_api_key

router = APIRouter(prefix="/api/settings", tags=["settings"])

# Providers we allow users to manage credentials for (implementation may lag behind).
ALLOWED_PROVIDERS = ["glm", "openai"]


@router.get("/llm", response_model=LLMSettingsResponse)
async def get_llm_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserApiCredential.provider).where(UserApiCredential.user_id == current_user.id)
    )
    configured = {row[0] for row in result.all()}
    return LLMSettingsResponse(
        default_provider=current_user.default_provider,
        providers=[
            ProviderStatus(provider=p, has_key=(p in configured)) for p in ALLOWED_PROVIDERS
        ],
    )


@router.put("/llm/default", response_model=SetDefaultProviderResponse)
async def set_default_provider(
    body: SetDefaultProviderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.provider not in ALLOWED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    current_user.default_provider = body.provider
    db.add(current_user)
    await db.flush()
    return SetDefaultProviderResponse(default_provider=current_user.default_provider)


@router.put("/llm/credentials", response_model=CredentialStatusResponse)
async def upsert_llm_credential(
    body: UpsertCredentialRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.provider not in ALLOWED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    if not settings.credentials_encryption_key:
        raise HTTPException(
            status_code=500,
            detail="Server missing CREDENTIALS_ENCRYPTION_KEY",
        )

    encrypted = encrypt_api_key(body.api_key, settings.credentials_encryption_key)
    res = await db.execute(
        select(UserApiCredential).where(
            UserApiCredential.user_id == current_user.id,
            UserApiCredential.provider == body.provider,
        )
    )
    cred = res.scalar_one_or_none()
    if cred is None:
        cred = UserApiCredential(
            user_id=current_user.id,
            provider=body.provider,
            api_key_encrypted=encrypted,
        )
        db.add(cred)
    else:
        cred.api_key_encrypted = encrypted
        db.add(cred)
    await db.flush()
    return CredentialStatusResponse(provider=body.provider, has_key=True)


@router.delete("/llm/credentials/{provider}", response_model=CredentialStatusResponse)
async def delete_llm_credential(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if provider not in ALLOWED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    await db.execute(
        delete(UserApiCredential).where(
            UserApiCredential.user_id == current_user.id,
            UserApiCredential.provider == provider,
        )
    )
    return CredentialStatusResponse(provider=provider, has_key=False)

