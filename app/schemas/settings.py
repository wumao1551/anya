"""Schemas for user LLM settings and encrypted credentials."""

from typing import Literal

from pydantic import BaseModel, Field


class ProviderStatus(BaseModel):
    provider: str
    has_key: bool
    base_url: str | None = None
    model_name: str = ""


class CapabilitySettings(BaseModel):
    default_provider: str | None
    providers: list[ProviderStatus]


class LLMSettingsResponse(BaseModel):
    text: CapabilitySettings
    vision: CapabilitySettings
    general: CapabilitySettings


class SetDefaultProviderRequest(BaseModel):
    """Partial update: only provided keys are updated."""

    text: str | None = None
    vision: str | None = None
    general: str | None = None


class SetDefaultProviderResponse(BaseModel):
    text: str | None = None
    vision: str | None = None
    general: str | None = None


class UpsertCredentialRequest(BaseModel):
    provider: str = Field(..., min_length=1, max_length=32)
    api_key: str = Field(..., min_length=1)


class CredentialStatusResponse(BaseModel):
    provider: str
    has_key: bool


class PutLlmConfigRequest(BaseModel):
    capability_type: Literal["text", "vision", "general"]
    provider: str = Field(..., min_length=1, max_length=32)
    base_url: str | None = None
    model_name: str = Field(..., max_length=128)
