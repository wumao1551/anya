"""Password hashing and JWT helpers (bcrypt + python-jose JWT).

Bcrypt hashing uses the bcrypt library directly; hash format is compatible with
passlib's bcrypt. (passlib 1.7.4 has a known compatibility issue with bcrypt 4.x
during backend detection, so we use bcrypt directly while keeping passlib[bcrypt]
in requirements for optional use.)
"""
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

# Default expiry for access token (24h)
ACCESS_TOKEN_EXPIRE_HOURS = 24


def hash_password(password: str) -> str:
    """Return bcrypt hash of password."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("ascii")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True if plain_password matches hashed_password."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("ascii"),
    )


def create_access_token(data: dict, secret_key: str) -> str:
    """Create JWT with optional exp (default 24h)."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, secret_key, algorithm="HS256")


def decode_token(token: str, secret_key: str) -> dict | None:
    """Decode JWT and return payload or None if invalid."""
    try:
        return jwt.decode(token, secret_key, algorithms=["HS256"])
    except JWTError:
        return None
