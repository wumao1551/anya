"""Schemas for account profile endpoints."""
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    """GET /api/account/profile response - combined user + profile view."""

    username: str
    email: str
    avatar_url: Optional[str] = None
    gender: Optional[str] = None
    school: Optional[str] = None
    birthday: Optional[date] = None
    signature: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    """PUT /api/account/profile request - partial update allowed."""

    username: Optional[str] = Field(None, min_length=2, max_length=32)
    avatar_url: Optional[str] = Field(None, max_length=512)
    gender: Optional[str] = Field(None, max_length=16)
    school: Optional[str] = Field(None, max_length=128)
    birthday: Optional[date] = None
    signature: Optional[str] = Field(None, max_length=500)


class MaterialResponse(BaseModel):
    """Material response for /api/account/materials (aligned with /api/materials)."""

    id: int
    title: str
    description: Optional[str] = None
    type: str
    url: Optional[str] = None
    file_path: Optional[str] = None
    source: str
    owner_id: Optional[int] = None
    visibility: str

    model_config = {"from_attributes": True}


class PasswordChangeRequest(BaseModel):
    """POST /api/account/password request."""

    old_password: str
    new_password: str


class ThemeResponse(BaseModel):
    """GET /api/account/preferences/theme response."""

    theme: str  # "light" | "dark"


class ThemeUpdateRequest(BaseModel):
    """PUT /api/account/preferences/theme request."""

    theme: str  # "light" | "dark"
