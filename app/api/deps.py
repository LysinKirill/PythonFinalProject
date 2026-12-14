from collections.abc import AsyncGenerator

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.db.session import async_session_factory
from app.models.user import User

# Plain bearer scheme: in Swagger the Authorize dialog asks for a single
# token value instead of the full OAuth2 credentials form.
bearer_scheme = HTTPBearer(auto_error=False)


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
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Resolve the authenticated user from the bearer token, or fail with 401."""
    if credentials is None:
        raise _credentials_error()
    try:
        user_id = decode_token(credentials.credentials, ACCESS_TOKEN_TYPE)
    except jwt.InvalidTokenError:
        raise _credentials_error() from None

    user = await session.get(User, user_id)
    if user is None:
        raise _credentials_error()
    return user
