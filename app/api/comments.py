"""Comment endpoints nested under board tasks."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_session
from app.models.user import User
from app.schemas.comment import CommentCreate, CommentRead
from app.services import comment_service
from app.services.exceptions import (
    InvalidOperationError,
    NotFoundError,
    PermissionDeniedError,
)

router = APIRouter(prefix="/boards/{board_id}/tasks/{task_id}/comments", tags=["comments"])


def _to_http(error: Exception) -> HTTPException:
    """Map a domain exception to the corresponding HTTP error."""
    mapping = {
        NotFoundError: status.HTTP_404_NOT_FOUND,
        PermissionDeniedError: status.HTTP_403_FORBIDDEN,
        InvalidOperationError: status.HTTP_400_BAD_REQUEST,
    }
    return HTTPException(status_code=mapping[type(error)], detail=str(error))


@router.post("", response_model=CommentRead, status_code=status.HTTP_201_CREATED)
async def create_comment(
    board_id: int,
    task_id: int,
    data: CommentCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> CommentRead:
    """Add a comment to a task. Any board member may comment."""
    try:
        comment = await comment_service.create_comment(
            session, current_user, board_id, task_id, data
        )
    except (NotFoundError, PermissionDeniedError, InvalidOperationError) as error:
        raise _to_http(error) from None
    return CommentRead.model_validate(comment)


@router.get("", response_model=list[CommentRead])
async def list_comments(
    board_id: int,
    task_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[CommentRead]:
    """List task comments in chronological order."""
    try:
        comments = await comment_service.list_comments(session, current_user, board_id, task_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
    return [CommentRead.model_validate(comment) for comment in comments]


@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    board_id: int,
    task_id: int,
    comment_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Delete a comment. Only the author or a board admin may do that."""
    try:
        await comment_service.delete_comment(session, current_user, board_id, task_id, comment_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
