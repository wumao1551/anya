"""Per (user, provider, capability_type) LLM config: base_url and model_name."""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class UserLlmConfig(Base, TimestampMixin):
    """Base URL and model name for a user's provider in a given capability type."""

    __tablename__ = "user_llm_config"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "provider", "capability_type", name="uq_user_provider_capability"
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    capability_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
