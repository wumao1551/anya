"""User settings routes (LLM providers and encrypted API keys)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.user_api_credential import UserApiCredential
from app.models.user_llm_config import UserLlmConfig
from app.schemas.settings import (
    CapabilitySettings,
    CredentialStatusResponse,
    LLMSettingsResponse,
    ProviderStatus,
    PutLlmConfigRequest,
    SetDefaultProviderRequest,
    SetDefaultProviderResponse,
    UpsertCredentialRequest,
)
from app.utils.crypto import encrypt_api_key

router = APIRouter(prefix="/api/settings", tags=["settings"])

# Providers we allow users to manage credentials for (implementation may lag behind).
ALLOWED_PROVIDERS = ["glm", "openai"]

CAPABILITY_TYPES = ("text", "vision", "general")


def _default_provider_for(user: User, cap: str) -> str | None:
    if cap == "text":
        return user.default_provider_text
    if cap == "vision":
        return user.default_provider_vision
    if cap == "general":
        return user.default_provider_general
    return None


async def _build_capability(
    db: AsyncSession,
    user_id: int,
    cap: str,
    default_provider: str | None,
    configured_providers: set[str],
    configs: dict[tuple[str, str], tuple[str | None, str]],
) -> CapabilitySettings:
    """Build CapabilitySettings for one capability type."""
    providers = []
    for p in ALLOWED_PROVIDERS:
        base_url, model_name = configs.get((p, cap), (None, ""))
        providers.append(
            ProviderStatus(
                provider=p,
                has_key=(p in configured_providers),
                base_url=base_url,
                model_name=model_name or "",
            )
        )
    return CapabilitySettings(default_provider=default_provider, providers=providers)


@router.get("/llm", response_model=LLMSettingsResponse)
async def get_llm_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Which providers have API key for this user
    creds = await db.execute(
        select(UserApiCredential.provider).where(
            UserApiCredential.user_id == current_user.id
        )
    )
    configured = {row[0] for row in creds.all()}

    # All (provider, capability_type) configs for this user
    configs_res = await db.execute(
        select(UserLlmConfig.provider, UserLlmConfig.capability_type, UserLlmConfig.base_url, UserLlmConfig.model_name).where(
            UserLlmConfig.user_id == current_user.id
        )
    )
    configs: dict[tuple[str, str], tuple[str | None, str]] = {}
    for row in configs_res.all():
        configs[(row[0], row[1])] = (row[2], row[3] or "")

    # Reload user to get latest default_provider_* (in case of stale session)
    await db.refresh(current_user)

    return LLMSettingsResponse(
        text=await _build_capability(
            db,
            current_user.id,
            "text",
            _default_provider_for(current_user, "text"),
            configured,
            configs,
        ),
        vision=await _build_capability(
            db,
            current_user.id,
            "vision",
            _default_provider_for(current_user, "vision"),
            configured,
            configs,
        ),
        general=await _build_capability(
            db,
            current_user.id,
            "general",
            _default_provider_for(current_user, "general"),
            configured,
            configs,
        ),
    )


@router.put("/llm/default", response_model=SetDefaultProviderResponse)
async def set_default_provider(
    body: SetDefaultProviderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.text is not None:
        if body.text and body.text not in ALLOWED_PROVIDERS:
            raise HTTPException(status_code=400, detail="Unsupported provider")
        current_user.default_provider_text = body.text or None
    if body.vision is not None:
        if body.vision and body.vision not in ALLOWED_PROVIDERS:
            raise HTTPException(status_code=400, detail="Unsupported provider")
        current_user.default_provider_vision = body.vision or None
    if body.general is not None:
        if body.general and body.general not in ALLOWED_PROVIDERS:
            raise HTTPException(status_code=400, detail="Unsupported provider")
        current_user.default_provider_general = body.general or None
    db.add(current_user)
    await db.flush()
    await db.refresh(current_user)
    return SetDefaultProviderResponse(
        text=current_user.default_provider_text,
        vision=current_user.default_provider_vision,
        general=current_user.default_provider_general,
    )


@router.put("/llm/config")
async def put_llm_config(
    body: PutLlmConfigRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.provider not in ALLOWED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    res = await db.execute(
        select(UserLlmConfig).where(
            UserLlmConfig.user_id == current_user.id,
            UserLlmConfig.provider == body.provider,
            UserLlmConfig.capability_type == body.capability_type,
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        row = UserLlmConfig(
            user_id=current_user.id,
            provider=body.provider,
            capability_type=body.capability_type,
            base_url=body.base_url,
            model_name=body.model_name or "",
        )
        db.add(row)
    else:
        row.base_url = body.base_url
        row.model_name = body.model_name or ""
        db.add(row)
    await db.flush()
    return {"ok": True}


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
            detail="未配置加密密钥。请在项目根目录创建 .env 文件并设置 CREDENTIALS_ENCRYPTION_KEY（可运行 python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\" 生成）",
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
