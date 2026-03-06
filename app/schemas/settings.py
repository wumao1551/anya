"""Schemas for user LLM settings and encrypted credentials."""

from pydantic import BaseModel, Field


class ProviderStatus(BaseModel):
    provider: str
    has_key: bool


class LLMSettingsResponse(BaseModel):
    default_provider: str | None
    providers: list[ProviderStatus]


class SetDefaultProviderRequest(BaseModel):
    provider: str = Field(..., min_length=1, max_length=32)


class SetDefaultProviderResponse(BaseModel):
    default_provider: str | None


class UpsertCredentialRequest(BaseModel):
    provider: str = Field(..., min_length=1, max_length=32)
    api_key: str = Field(..., min_length=1)


class CredentialStatusResponse(BaseModel):
    provider: str
    has_key: bool

