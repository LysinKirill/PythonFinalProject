from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.user import User
from app.services.exceptions import NotFoundError


def notify(
    session: AsyncSession, user_ids: Sequence[int], text: str, task_id: int | None = None
) -> None:
    """Queue notifications for the given users in the current transaction.

    The caller must commit afterwards; duplicates and the actor's own id are
    the caller's responsibility.
    """
    for user_id in set(user_ids):
        session.add(Notification(user_id=user_id, text=text, task_id=task_id))


async def list_notifications(
    session: AsyncSession,
    user: User,
    unread_only: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> Sequence[Notification]:
    """List the user's notifications, newest first."""
    query = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        query = query.where(Notification.is_read.is_(False))
    query = query.order_by(Notification.created_at.desc(), Notification.id.desc())
    query = query.limit(limit).offset(offset)

    result = await session.scalars(query)
    return list(result)


async def mark_read(session: AsyncSession, user: User, notification_id: int) -> Notification:
    """Mark one of the user's notifications as read."""
    notification = await session.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise NotFoundError("Notification not found")

    notification.is_read = True
    await session.commit()
    await session.refresh(notification)
    return notification
