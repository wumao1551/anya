"""Tests for password hashing and JWT helpers."""
import pytest

from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_token,
)


def test_hash_password():
    """Hash then verify with same plaintext passes."""
    plain = "mypassword123"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed) is True


def test_verify_password_wrong():
    """Wrong password fails verification."""
    hashed = hash_password("correct")
    assert verify_password("wrong", hashed) is False


def test_create_access_token():
    """Decoded token contains sub."""
    secret = "test-secret"
    payload = {"sub": "alice"}
    token = create_access_token(payload, secret)
    assert isinstance(token, str)
    decoded = decode_token(token, secret)
    assert decoded is not None
    assert decoded.get("sub") == "alice"
