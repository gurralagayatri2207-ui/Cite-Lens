from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt


def hash_password(pw: str) -> str:
    if len(pw.encode()) > 72:
        raise ValueError("Password exceeds 72 bytes")
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user_id: str, role: str, secret: str, ttl_minutes: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode({"sub": user_id, "role": role, "iat": now,
                       "exp": now + timedelta(minutes=ttl_minutes)}, secret, algorithm="HS256")


def decode_token(token: str, secret: str) -> dict:
    return jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["sub", "exp", "iat"]})
