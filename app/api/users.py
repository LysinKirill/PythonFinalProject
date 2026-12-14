from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_session
from app.models.user import User
from app.schemas.auth import PasswordChange, UserBrief, UserRead
from app.services import auth_service, user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the profile of the authenticated user."""
    return current_user


@router.put("/me/password", status_code=204)
async def change_password(
    data: PasswordChange,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Replace the current user's password."""
    try:
        await auth_service.change_password(
            session, current_user, data.current_password, data.new_password
        )
    except auth_service.WrongPasswordError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        ) from None


@router.get("/search", response_model=list[UserBrief])
async def search_users(
    q: Annotated[str, Query(min_length=1, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[UserBrief]:
    """Find users by a substring of email or name.

    Used by the client to pick a user when adding board members or assignees.
    """
    users = await user_service.search_users(session, q, limit)
    return [UserBrief.model_validate(user) for user in users]
