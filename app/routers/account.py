"""Account routes: profile management (see 2026-03-06-account-center-design.md)."""
import re
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.models.material import Material
from app.schemas.account import (
    ProfileResponse,
    ProfileUpdateRequest,
    MaterialResponse,
    PasswordChangeRequest,
    ThemeResponse,
    ThemeUpdateRequest,
)
from app.utils.security import verify_password, hash_password

router = APIRouter(prefix="/api/account", tags=["account"])

# Username validation pattern (same as auth.py)
USERNAME_PATTERN = re.compile(r"^[\u4e00-\u9fa5a-zA-Z0-9_]{2,32}$")

# Avatar upload: 2MB max, under project static dir
AVATAR_MAX_BYTES = 2 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
EXT_FROM_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp"}

def _static_dir() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "static"


def _err_400(detail: str, code: str) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": detail, "code": code})


@router.get("/profile", response_model=ProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get current user's account and profile info."""
    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()

    return ProfileResponse(
        username=current_user.username,
        email=current_user.email,
        avatar_url=profile.avatar_url if profile else None,
        gender=profile.gender if profile else None,
        school=profile.school if profile else None,
        birthday=profile.birthday if profile else None,
        signature=profile.signature if profile else None,
    )


@router.put("/profile", response_model=ProfileResponse)
async def update_profile(
    body: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user's profile. Email is read-only."""
    # Validate and update username if provided
    if body.username is not None:
        username = body.username.strip()
        if len(username) < 2 or len(username) > 32:
            return _err_400("用户名须为 2–32 个字符", "INVALID_USERNAME")
        if not USERNAME_PATTERN.fullmatch(username):
            return _err_400("用户名仅允许中文、英文、数字、下划线", "INVALID_USERNAME")
        # Check uniqueness (excluding current user)
        existing = await db.execute(
            select(User).where(User.username == username, User.id != current_user.id)
        )
        if existing.scalar_one_or_none() is not None:
            return _err_400("该用户名已被占用，请换一个", "USERNAME_TAKEN")
        current_user.username = username

    # Get or create profile
    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    # Update profile fields if provided. Avatar is managed only by POST /api/account/avatar.
    if body.gender is not None:
        profile.gender = body.gender if body.gender else None
    if body.school is not None:
        profile.school = body.school if body.school else None
    if body.birthday is not None:
        profile.birthday = body.birthday
    elif "birthday" in (body.model_fields_set or set()):
        # Explicitly set to None (clear)
        profile.birthday = None
    if body.signature is not None:
        profile.signature = body.signature if body.signature else None

    await db.flush()

    return ProfileResponse(
        username=current_user.username,
        email=current_user.email,
        avatar_url=profile.avatar_url,
        gender=profile.gender,
        school=profile.school,
        birthday=profile.birthday,
        signature=profile.signature,
    )


@router.post("/avatar")
async def upload_avatar(
    file: Annotated[UploadFile, File(description="Image file")],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload avatar image. Replaces existing; stored under static/uploads/avatars/{user_id}/{uuid}.ext."""
    if not file.content_type or file.content_type.lower() not in ALLOWED_IMAGE_TYPES:
        return JSONResponse(
            status_code=400,
            content={"detail": "仅支持 image/jpeg、image/png、image/gif、image/webp"},
        )
    data = await file.read()
    if len(data) > AVATAR_MAX_BYTES:
        return JSONResponse(
            status_code=400,
            content={"detail": "图片大小不能超过 2MB"},
        )
    ext = EXT_FROM_MIME.get(file.content_type.lower(), "jpg")
    static_dir = _static_dir()
    user_dir = static_dir / "uploads" / "avatars" / str(current_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    # Remove old avatar file if present
    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if profile and profile.avatar_url and profile.avatar_url.startswith("/static/uploads/avatars/"):
        old_rel = profile.avatar_url.replace("/static/", "", 1)
        old_path = static_dir / old_rel
        if old_path.is_file():
            try:
                old_path.unlink()
            except OSError:
                pass
    name = f"{uuid.uuid4().hex}.{ext}"
    dest = user_dir / name
    dest.write_bytes(data)
    rel_url = f"/static/uploads/avatars/{current_user.id}/{name}"
    if profile is None:
        profile = UserProfile(user_id=current_user.id, avatar_url=rel_url)
        db.add(profile)
    else:
        profile.avatar_url = rel_url
    await db.flush()
    return {"avatar_url": rel_url}


@router.get("/materials", response_model=list[MaterialResponse])
async def list_my_materials(
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialResponse]:
    """List materials uploaded by current user (owner_id == current_user.id)."""
    query = select(Material).where(Material.owner_id == current_user.id)

    if keyword:
        kw = f"%{keyword}%"
        query = query.where(
            or_(
                Material.title.like(kw),
                Material.description.like(kw),
            )
        )

    query = query.order_by(Material.id)
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    res = await db.execute(query)
    rows = res.scalars().all()
    return [MaterialResponse.model_validate(r, from_attributes=True) for r in rows]


@router.post("/password")
async def change_password(
    body: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change current user's password."""
    # Verify old password
    if not verify_password(body.old_password, current_user.hashed_password):
        return _err_400("旧密码不正确", "WRONG_OLD_PASSWORD")

    # Validate new password complexity (same rules as registration)
    new_pwd = body.new_password or ""
    if len(new_pwd) < 8:
        return _err_400("密码长度至少为 8 位", "WEAK_PASSWORD")
    if not any(c.isalpha() for c in new_pwd) or not any(c.isdigit() for c in new_pwd):
        return _err_400("密码须同时包含字母和数字", "WEAK_PASSWORD")

    # Update password
    current_user.hashed_password = hash_password(new_pwd)
    await db.flush()

    return {"detail": "密码已更新"}


@router.get("/preferences/theme", response_model=ThemeResponse)
async def get_theme(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get current user's theme preference."""
    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    theme = (profile.theme if profile else None) or "light"
    if theme not in ("light", "dark"):
        theme = "light"
    return ThemeResponse(theme=theme)


@router.put("/preferences/theme")
async def update_theme(
    body: ThemeUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user's theme preference."""
    if body.theme not in ("light", "dark"):
        return _err_400("theme 须为 light 或 dark", "INVALID_THEME")
    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=current_user.id, theme=body.theme)
        db.add(profile)
    else:
        profile.theme = body.theme
    await db.flush()
    return {"success": True}
