from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comment import Comment
from app.models.enums import MemberRole
from app.models.user import User
from app.schemas.comment import CommentCreate
from app.services import notification_service, task_service
from app.services.exceptions import NotFoundError, PermissionDeniedError


async def create_comment(
    session: AsyncSession, user: User, board_id: int, task_id: int, data: CommentCreate
) -> Comment:
    """Add a comment to a task; any board member may comment."""
    # get_task also verifies board membership and the task-board relation.
    task = await task_service.get_task(session, user, board_id, task_id)

    comment = Comment(task_id=task_id, author_id=user.id, text=data.text)
    session.add(comment)

    # Let the assignee and the reporter know about the discussion; the
    # commenting user itself is never notified.
    watchers = {task.assignee_id, task.reporter_id} - {None, user.id}
    if watchers:
        notification_service.notify(
            session,
            list(watchers),
            f"{user.first_name} {user.last_name} commented on task '{task.title}'",
            task.id,
        )
    await session.commit()
    await session.refresh(comment)
    return comment


async def list_comments(
    session: AsyncSession, user: User, board_id: int, task_id: int
) -> Sequence[Comment]:
    """Return task comments in chronological order."""
    await task_service.get_task(session, user, board_id, task_id)

    result = await session.scalars(
        select(Comment).where(Comment.task_id == task_id).order_by(Comment.created_at, Comment.id)
    )
    return list(result)


async def delete_comment(
    session: AsyncSession, user: User, board_id: int, task_id: int, comment_id: int
) -> None:
    """Delete a comment; only its author or a board admin may do that."""
    membership = await task_service.require_board_member(session, board_id, user.id)
    # get_task raises 404 when the task is missing or belongs to another board.
    await task_service.get_task(session, user, board_id, task_id)

    comment = await session.get(Comment, comment_id)
    if comment is None or comment.task_id != task_id:
        raise NotFoundError("Comment not found")

    is_admin = membership.role == MemberRole.ADMIN
    if comment.author_id != user.id and not is_admin:
        raise PermissionDeniedError("Only the comment author or a board admin can delete it")

    await session.delete(comment)
    await session.commit()
