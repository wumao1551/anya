"""Helpers for working with user-uploaded images for LLM (GLM Vision)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import BinaryIO


def to_data_uri(image_bytes: bytes, mime_type: str = "image/jpeg") -> str:
    """Convert raw image bytes into a data: URI suitable for image_url.url."""
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{b64}"


def save_upload_to_user_dir(
    root: Path,
    user_id: int,
    filename: str,
    fileobj: BinaryIO,
) -> Path:
    """
    Save an uploaded file under static/uploads/{user_id}/filename.

    Higher-level routers can then pass the resulting URL to GLM.
    """
    user_dir = root / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    target = user_dir / filename
    with open(target, "wb") as f:
        f.write(fileobj.read())
    return target

