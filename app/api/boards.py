"""Board endpoints: CRUD operations and member management."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_session
from app.models.user import User
from app.schemas.board import (
    BoardCreate,
    BoardMemberAdd,
    BoardMemberRead,
    BoardRead,
    BoardReadDetailed,
    BoardStats,
    BoardUpdate,
)
from app.services import board_service
from app.services.exceptions import (
    AlreadyMemberError,
    MemberNotFoundError,
    NotFoundError,
    PermissionDeniedError,
)

router = APIRouter(prefix="/boards", tags=["boards"])


def _to_http(error: Exception) -> HTTPException:
    """Map a domain exception to the corresponding HTTP error."""
    mapping = {
        NotFoundError: status.HTTP_404_NOT_FOUND,
        PermissionDeniedError: status.HTTP_403_FORBIDDEN,
        AlreadyMemberError: status.HTTP_409_CONFLICT,
        MemberNotFoundError: status.HTTP_404_NOT_FOUND,
    }
    return HTTPException(status_code=mapping[type(error)], detail=str(error))


@router.post("", response_model=BoardRead, status_code=status.HTTP_201_CREATED)
async def create_board(
    data: BoardCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BoardRead:
    """Create a new board owned by the current user."""
    board = await board_service.create_board(session, current_user, data)
    return BoardRead.model_validate(board)


@router.get("", response_model=list[BoardRead])
async def list_boards(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[BoardRead]:
    """List boards the current user participates in."""
    boards = await board_service.list_boards_for_user(session, current_user)
    return [BoardRead.model_validate(board) for board in boards]


@router.get("/{board_id}", response_model=BoardReadDetailed)
async def get_board(
    board_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BoardReadDetailed:
    """Get a board with its member list. Accessible to board members only."""
    try:
        board, members = await board_service.get_board_for_user(session, current_user, board_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
    payload = BoardRead.model_validate(board).model_dump()
    return BoardReadDetailed(members=members, **payload)


@router.put("/{board_id}", response_model=BoardRead)
async def update_board(
    board_id: int,
    data: BoardUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BoardRead:
    """Update board title or description. Admin role required."""
    try:
        board = await board_service.update_board(session, current_user, board_id, data)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
    return BoardRead.model_validate(board)


@router.delete("/{board_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(
    board_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Delete the board with all its tasks and members. Admin role required."""
    try:
        await board_service.delete_board(session, current_user, board_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None


@router.post(
    "/{board_id}/members",
    response_model=BoardMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_member(
    board_id: int,
    data: BoardMemberAdd,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BoardMemberRead:
    """Add a user to the board. Admin role required."""
    try:
        return await board_service.add_member(session, current_user, board_id, data)
    except (NotFoundError, PermissionDeniedError, AlreadyMemberError) as error:
        raise _to_http(error) from None


@router.delete("/{board_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    board_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Remove a user from the board. Admin role required."""
    try:
        await board_service.remove_member(session, current_user, board_id, user_id)
    except (NotFoundError, PermissionDeniedError, MemberNotFoundError) as error:
        raise _to_http(error) from None


@router.get("/{board_id}/stats", response_model=BoardStats)
async def get_board_stats(
    board_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BoardStats:
    """Aggregate task statistics for the board (counts by status and overdue)."""
    try:
        return await board_service.get_board_stats(session, current_user, board_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
