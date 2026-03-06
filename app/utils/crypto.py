"""Symmetric encryption utilities for storing user API keys encrypted at rest."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


def _derive_fernet(key: str) -> Fernet:
    """
    Create a Fernet instance from an arbitrary string.

    - If key already looks like a Fernet key (urlsafe base64 32 bytes), use it.
    - Otherwise derive via SHA-256 and urlsafe base64 encode.
    """
    if not key:
        raise ValueError("CREDENTIALS_ENCRYPTION_KEY is required")

    b = key.encode("utf-8")
    try:
        # If it's already a valid Fernet key, this will validate.
        return Fernet(b)
    except Exception:
        derived = hashlib.sha256(b).digest()
        fkey = base64.urlsafe_b64encode(derived)
        return Fernet(fkey)


def encrypt_api_key(api_key: str, encryption_key: str) -> str:
    """Encrypt plaintext API key into a urlsafe base64 token string."""
    if not api_key:
        raise ValueError("api_key is required")
    f = _derive_fernet(encryption_key)
    return f.encrypt(api_key.encode("utf-8")).decode("utf-8")


def decrypt_api_key(api_key_encrypted: str, encryption_key: str) -> str:
    """Decrypt token string into plaintext API key."""
    if not api_key_encrypted:
        raise ValueError("api_key_encrypted is required")
    f = _derive_fernet(encryption_key)
    try:
        return f.decrypt(api_key_encrypted.encode("utf-8")).decode("utf-8")
    except InvalidToken as e:
        raise ValueError("Invalid encrypted API key") from e

