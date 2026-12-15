from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_session
from app.models.enums import TaskPriority, TaskStatus, TaskType
from app.models.user import User
from app.schemas.task import TaskCreate, TaskRead, TaskStatusUpdate, TaskUpdate
from app.services import recommendation_service, task_service
from app.services.exceptions import (
    InvalidOperationError,
    NotFoundError,
    PermissionDeniedError,
)

router = APIRouter(prefix="/boards/{board_id}/tasks", tags=["tasks"])

OrderingField = Literal[
    "created_at", "-created_at", "due_date", "-due_date", "priority", "-priority"
]


def _to_http(error: Exception) -> HTTPException:
    """Map a domain exception to the corresponding HTTP error."""
    mapping = {
        NotFoundError: status.HTTP_404_NOT_FOUND,
        PermissionDeniedError: status.HTTP_403_FORBIDDEN,
        InvalidOperationError: status.HTTP_400_BAD_REQUEST,
    }
    return HTTPException(status_code=mapping[type(error)], detail=str(error))


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    board_id: int,
    data: TaskCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> TaskRead:
    """Create a task on the board in the initial "to do" state."""
    try:
        task = await task_service.create_task(session, current_user, board_id, data)
    except (NotFoundError, PermissionDeniedError, InvalidOperationError) as error:
        raise _to_http(error) from None
    return TaskRead.model_validate(task)


@router.get("", response_model=list[TaskRead])
async def list_tasks(
    board_id: int,
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
    priority: TaskPriority | None = None,
    type_filter: Annotated[TaskType | None, Query(alias="type")] = None,
    assignee_id: int | None = None,
    reporter_id: int | None = None,
    due_before: Annotated[
        date | None, Query(description="Only tasks due no later than this date")
    ] = None,
    due_after: Annotated[
        date | None, Query(description="Only tasks due no earlier than this date")
    ] = None,
    ordering: OrderingField = "created_at",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[TaskRead]:
    """List board tasks with optional filters, ordering and pagination."""
    try:
        tasks = await task_service.list_tasks(
            session,
            current_user,
            board_id,
            status=status_filter,
            priority=priority,
            task_type=type_filter,
            assignee_id=assignee_id,
            reporter_id=reporter_id,
            due_before=due_before,
            due_after=due_after,
            ordering=ordering,
            limit=limit,
            offset=offset,
        )
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
    return [TaskRead.model_validate(task) for task in tasks]


@router.get("/recommended", response_model=list[TaskRead])
async def list_recommended_tasks(
    board_id: int,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[TaskRead]:
    """Recommend open tasks to the current user based on their solved tasks."""
    try:
        tasks = await recommendation_service.recommend_tasks(session, current_user, board_id, limit)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
    return [TaskRead.model_validate(task) for task in tasks]


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    board_id: int,
    task_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> TaskRead:
    """Get a single task of the board."""
    try:
        task = await task_service.get_task(session, current_user, board_id, task_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
    return TaskRead.model_validate(task)


@router.put("/{task_id}", response_model=TaskRead)
async def update_task(
    board_id: int,
    task_id: int,
    data: TaskUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> TaskRead:
    """Update task attributes. The status is changed via a dedicated endpoint."""
    try:
        task = await task_service.update_task(session, current_user, board_id, task_id, data)
    except (NotFoundError, PermissionDeniedError, InvalidOperationError) as error:
        raise _to_http(error) from None
    return TaskRead.model_validate(task)


@router.patch("/{task_id}/status", response_model=TaskRead)
async def update_task_status(
    board_id: int,
    task_id: int,
    data: TaskStatusUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> TaskRead:
    """Move a task along the kanban workflow, validating the transition."""
    try:
        task = await task_service.update_task_status(session, current_user, board_id, task_id, data)
    except (NotFoundError, PermissionDeniedError, InvalidOperationError) as error:
        raise _to_http(error) from None
    return TaskRead.model_validate(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    board_id: int,
    task_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Delete a task together with its comments."""
    try:
        await task_service.delete_task(session, current_user, board_id, task_id)
    except (NotFoundError, PermissionDeniedError) as error:
        raise _to_http(error) from None
