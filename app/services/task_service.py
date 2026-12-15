from collections.abc import Sequence
from datetime import date

from sqlalchemy import Select, case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.board import Board, BoardMember
from app.models.enums import TaskPriority, TaskStatus, TaskType
from app.models.task import Task
from app.models.user import User
from app.schemas.task import TaskCreate, TaskStatusUpdate, TaskUpdate
from app.services import notification_service
from app.services.exceptions import InvalidOperationError, NotFoundError, PermissionDeniedError

ALLOWED_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.TODO: {TaskStatus.IN_PROGRESS},
    TaskStatus.IN_PROGRESS: {TaskStatus.TODO, TaskStatus.DONE},
    TaskStatus.DONE: {TaskStatus.IN_PROGRESS},
}

_PRIORITY_ORDER = case(
    (Task.priority == TaskPriority.LOW, 0),
    (Task.priority == TaskPriority.MEDIUM, 1),
    (Task.priority == TaskPriority.HIGH, 2),
)


async def require_board_member(session: AsyncSession, board_id: int, user_id: int) -> BoardMember:
    """Ensure the board exists and the user is its member."""
    board = await session.get(Board, board_id)
    if board is None:
        raise NotFoundError("Board not found")
    membership = await session.get(BoardMember, (board_id, user_id))
    if membership is None:
        raise PermissionDeniedError("You are not a member of this board")
    return membership


def _apply_filters(
    query: Select,
    status: TaskStatus | None,
    priority: TaskPriority | None,
    task_type: TaskType | None,
    assignee_id: int | None,
    reporter_id: int | None,
    due_before: date | None,
    due_after: date | None,
) -> Select:
    """Append optional list filters to the query."""
    if status is not None:
        query = query.where(Task.status == status)
    if priority is not None:
        query = query.where(Task.priority == priority)
    if task_type is not None:
        query = query.where(Task.type == task_type)
    if assignee_id is not None:
        query = query.where(Task.assignee_id == assignee_id)
    if reporter_id is not None:
        query = query.where(Task.reporter_id == reporter_id)
    if due_before is not None:
        query = query.where(Task.due_date <= due_before)
    if due_after is not None:
        query = query.where(Task.due_date >= due_after)
    return query


def _apply_ordering(query: Select, ordering: str) -> Select:
    """Append an ordering clause; a leading '-' means descending."""
    descending = ordering.startswith("-")
    field = ordering.removeprefix("-")

    columns = {
        "created_at": Task.created_at,
        "due_date": Task.due_date,
        "priority": _PRIORITY_ORDER,
    }
    column = columns[field]
    if descending:
        query = query.order_by(column.desc())
    elif field == "due_date":
        query = query.order_by(column.asc().nulls_last())
    else:
        query = query.order_by(column.asc())
    return query


async def create_task(session: AsyncSession, user: User, board_id: int, data: TaskCreate) -> Task:
    """Create a task in the initial "to do" state on the given board."""
    await require_board_member(session, board_id, user.id)

    if data.assignee_id is not None:
        await _require_assignee_is_member(session, board_id, data.assignee_id)

    task = Task(
        board_id=board_id,
        title=data.title,
        description=data.description,
        priority=data.priority,
        type=data.type,
        assignee_id=data.assignee_id,
        reporter_id=user.id,
        due_date=data.due_date,
        status=TaskStatus.TODO,
    )
    session.add(task)
    if data.assignee_id is not None and data.assignee_id != user.id:
        notification_service.notify(
            session,
            [data.assignee_id],
            f"{user.first_name} {user.last_name} assigned you a task '{data.title}'",
        )
    await session.commit()
    await session.refresh(task)
    return task


async def _require_assignee_is_member(
    session: AsyncSession, board_id: int, assignee_id: int
) -> None:
    """Ensure the assignee is a board member (business rule of the board)."""
    membership = await session.get(BoardMember, (board_id, assignee_id))
    if membership is None:
        raise InvalidOperationError("The assignee must be a member of this board")


async def _get_task_or_raise(session: AsyncSession, board_id: int, task_id: int) -> Task:
    """Fetch a task by id and board, or raise NotFoundError."""
    task = await session.get(Task, task_id)
    if task is None or task.board_id != board_id:
        raise NotFoundError("Task not found")
    return task


async def list_tasks(
    session: AsyncSession,
    user: User,
    board_id: int,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    task_type: TaskType | None = None,
    assignee_id: int | None = None,
    reporter_id: int | None = None,
    due_before: date | None = None,
    due_after: date | None = None,
    ordering: str = "created_at",
    limit: int = 20,
    offset: int = 0,
) -> Sequence[Task]:
    """List board tasks with optional filters, ordering and pagination."""
    await require_board_member(session, board_id, user.id)

    query = select(Task).where(Task.board_id == board_id)
    query = _apply_filters(
        query, status, priority, task_type, assignee_id, reporter_id, due_before, due_after
    )
    query = _apply_ordering(query, ordering)
    query = query.limit(limit).offset(offset)

    result = await session.scalars(query)
    return list(result)


async def get_task(session: AsyncSession, user: User, board_id: int, task_id: int) -> Task:
    """Return a single task of the board."""
    await require_board_member(session, board_id, user.id)
    return await _get_task_or_raise(session, board_id, task_id)


async def update_task(
    session: AsyncSession, user: User, board_id: int, task_id: int, data: TaskUpdate
) -> Task:
    """Update task attributes (not the status, which has a dedicated endpoint)."""
    await require_board_member(session, board_id, user.id)
    task = await _get_task_or_raise(session, board_id, task_id)

    updates = data.model_dump(exclude_unset=True)
    if "assignee_id" in updates and updates["assignee_id"] is not None:
        await _require_assignee_is_member(session, board_id, updates["assignee_id"])

    old_assignee_id = task.assignee_id
    for field, value in updates.items():
        setattr(task, field, value)

    if "assignee_id" in updates and task.assignee_id != old_assignee_id:
        if task.assignee_id is not None and task.assignee_id != user.id:
            notification_service.notify(
                session,
                [task.assignee_id],
                f"{user.first_name} {user.last_name} assigned you a task '{task.title}'",
            )
        if old_assignee_id is not None and old_assignee_id != user.id:
            notification_service.notify(
                session,
                [old_assignee_id],
                f"{user.first_name} {user.last_name} unassigned you from task '{task.title}'",
            )
    await session.commit()
    await session.refresh(task)
    return task


async def update_task_status(
    session: AsyncSession, user: User, board_id: int, task_id: int, data: TaskStatusUpdate
) -> Task:
    """Move a task along the kanban workflow, validating the transition."""
    await require_board_member(session, board_id, user.id)
    task = await _get_task_or_raise(session, board_id, task_id)

    allowed = ALLOWED_TRANSITIONS[task.status]
    if data.status not in allowed:
        raise InvalidOperationError(
            f"Transition {task.status.value} -> {data.status.value} is not allowed"
        )

    task.status = data.status

    watchers = {task.assignee_id, task.reporter_id} - {None, user.id}
    if watchers:
        notification_service.notify(
            session,
            list(watchers),
            f"Task '{task.title}' moved to {data.status.value}",
            task.id,
        )
    await session.commit()
    await session.refresh(task)
    return task


async def delete_task(session: AsyncSession, user: User, board_id: int, task_id: int) -> None:
    """Delete a task together with its comments."""
    await require_board_member(session, board_id, user.id)
    task = await _get_task_or_raise(session, board_id, task_id)

    await session.delete(task)
    await session.commit()
