"""Auth routes: register, login, me (see 2026-03-06-register-design.md)."""
import re
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Username: 2-32 chars, 中文/英文/数字/下划线 only
USERNAME_PATTERN = re.compile(r"^[\u4e00-\u9fa5a-zA-Z0-9_]{2,32}$")
# Simple email format (name@domain)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _err_400(detail: str, code: str) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": detail, "code": code})


@router.post("/register", response_model=TokenResponse)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register a new user. Returns JWT. Validates per register-design."""
    username = (body.username or "").strip()
    email = (body.email or "").strip().lower()
    password = body.password or ""

    if len(username) < 2 or len(username) > 32:
        return _err_400("用户名须为 2–32 个字符", "INVALID_USERNAME")
    if not USERNAME_PATTERN.fullmatch(username):
        return _err_400("用户名仅允许中文、英文、数字、下划线", "INVALID_USERNAME")
    if not email:
        return _err_400("请输入有效的邮箱地址", "INVALID_EMAIL_FORMAT")
    if not EMAIL_PATTERN.fullmatch(email):
        return _err_400("请输入有效的邮箱地址", "INVALID_EMAIL_FORMAT")
    if len(password) < 8:
        return _err_400("密码长度至少为 8 位", "WEAK_PASSWORD")
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return _err_400("密码须同时包含字母和数字", "WEAK_PASSWORD")

    existing_email = await db.execute(select(User).where(User.email == email))
    if existing_email.scalar_one_or_none() is not None:
        return _err_400("该邮箱已注册，请直接登录", "EMAIL_ALREADY_REGISTERED")
    existing_username = await db.execute(select(User).where(User.username == username))
    if existing_username.scalar_one_or_none() is not None:
        return _err_400("该用户名已被占用，请换一个", "USERNAME_TAKEN")

    hashed = hash_password(password)
    user = User(username=username, email=email, hashed_password=hashed, is_admin=False)
    db.add(user)
    await db.flush()
    token = create_access_token({"sub": user.email}, settings.secret_key)
    return TokenResponse(access_token=token, token_type="bearer")


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Login with identifier (email or username) and password. Returns JWT."""
    identifier = (body.identifier or "").strip()
    if not identifier or not body.password:
        return _err_400("请输入账号与密码", "MISSING_CREDENTIALS")

    # 优先按邮箱匹配，再按用户名匹配 (register-design)
    user = None
    if "@" in identifier:
        result = await db.execute(select(User).where(User.email == identifier.lower()))
        user = result.scalar_one_or_none()
    if user is None:
        result = await db.execute(select(User).where(User.username == identifier))
        user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.hashed_password):
        return JSONResponse(
            status_code=401,
            content={"detail": "用户名或密码错误", "code": "INVALID_CREDENTIALS"},
        )
    token = create_access_token({"sub": user.email}, settings.secret_key)
    return TokenResponse(access_token=token, token_type="bearer")


@router.get("/me", response_model=UserResponse)
async def me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return current user info (id, username, is_admin, avatar_url from profile)."""
    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    return UserResponse(
        id=current_user.id,
        username=current_user.username,
        is_admin=current_user.is_admin,
        avatar_url=profile.avatar_url if profile else None,
    )


@router.post("/logout")
async def logout():
    """Logout: no server-side state. Frontend should clear token (e.g. localStorage) on 200."""
    return {"message": "ok"}
