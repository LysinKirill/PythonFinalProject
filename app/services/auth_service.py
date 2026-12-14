from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.auth import UserCreate


class EmailAlreadyRegisteredError(Exception):
    """Raised when a new user tries to register with an existing email."""


async def register_user(session: AsyncSession, data: UserCreate) -> User:
    """Create a new user with a securely hashed password."""
    existing = await session.scalar(select(User).where(User.email == data.email))
    if existing is not None:
        raise EmailAlreadyRegisteredError(data.email)

    user = User(
        email=data.email,
        first_name=data.first_name,
        last_name=data.last_name,
        hashed_password=hash_password(data.password),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User | None:
    """Return the user for valid credentials, otherwise None."""
    user = await session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user


class WrongPasswordError(Exception):
    """Raised when the current password does not match on a password change."""


async def change_password(
    session: AsyncSession, user: User, current_password: str, new_password: str
) -> None:
    """Replace the user's password after checking the current one."""
    if not verify_password(current_password, user.hashed_password):
        raise WrongPasswordError

    user.hashed_password = hash_password(new_password)
    await session.commit()
