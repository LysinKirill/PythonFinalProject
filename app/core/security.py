from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Check a plain-text password against a stored bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_token(user_id: int, token_type: str) -> str:
    """Issue a signed JWT carrying the user id, token type and an expiry."""
    settings = get_settings()
    lifetime = (
        timedelta(minutes=settings.jwt_expire_minutes)
        if token_type == ACCESS_TOKEN_TYPE
        else timedelta(days=settings.refresh_token_expire_days)
    )
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "exp": datetime.now(UTC) + lifetime,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int) -> str:
    """Issue a short-lived access token."""
    return create_token(user_id, ACCESS_TOKEN_TYPE)


def create_refresh_token(user_id: int) -> str:
    """Issue a long-lived refresh token."""
    return create_token(user_id, REFRESH_TOKEN_TYPE)


def decode_token(token: str, expected_type: str) -> int:
    """Validate a JWT of the expected type and return the user id."""
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected a {expected_type} token")
    return int(payload["sub"])
