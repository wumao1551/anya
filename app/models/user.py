"""User ORM model."""
from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    """User account. email is the primary account identifier (see register-design)."""

    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(256), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # LLM provider preference (e.g. "glm", "openai"); nullable initially
    default_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Per-capability default providers (text / vision / general)
    default_provider_text: Mapped[str | None] = mapped_column(String(32), nullable=True)
    default_provider_vision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    default_provider_general: Mapped[str | None] = mapped_column(String(32), nullable=True)
