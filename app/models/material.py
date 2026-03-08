"""Material model: learning resources (links or files)."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Material(Base, TimestampMixin):
    """Learning material uploaded or created by users/admins."""

    __tablename__ = "materials"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # "link" or "file"
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    # For type="link"
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # For type="file"
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)  # bytes

    # "user" or "admin"
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )

    # "private" or "public"
    visibility: Mapped[str] = mapped_column(String(16), nullable=False, default="private")

    owner = relationship("User", foreign_keys=[owner_id])

    # When Material is deleted, related favorites are cascade-deleted.
    favorites: Mapped[list["Favorite"]] = relationship(
        "Favorite",
        back_populates="material",
        cascade="all, delete-orphan",
    )

