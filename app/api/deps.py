"""Shared FastAPI dependencies: database session and current user."""

from collections.abc import AsyncGenerator

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import async_session_factory
from app.models.user import User

# The login endpoint consumes the standard OAuth2 password form so that
# the interactive Swagger docs can use the built-in "Authorize" button.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a request-scoped database session, closing it afterwards."""
    async with async_session_factory() as session:
        yield session


def _credentials_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Resolve the authenticated user from the bearer token, or fail with 401."""
    try:
        user_id = decode_access_token(token)
    except jwt.InvalidTokenError:
        raise _credentials_error() from None

    user = await session.get(User, user_id)
    if user is None:
        raise _credentials_error()
    return user
