#
# Importing every model module here guarantees that all tables are registered
# on Base.metadata before Alembic autogenerate or create_all runs.

from app.models.board import Board, BoardMember
from app.models.comment import Comment
from app.models.enums import MemberRole, TaskPriority, TaskStatus
from app.models.notification import Notification
from app.models.task import Task
from app.models.user import User

__all__ = [
    "Board",
    "BoardMember",
    "Comment",
    "MemberRole",
    "Notification",
    "Task",
    "TaskPriority",
    "TaskStatus",
    "User",
]
