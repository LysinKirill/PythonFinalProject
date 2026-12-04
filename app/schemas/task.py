"""Pydantic schemas for tasks."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import TaskPriority, TaskStatus
from app.schemas.board import _strip_or_fail


class TaskCreate(BaseModel):
    """Payload for creating a task on a board."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority = TaskPriority.MEDIUM
    assignee_id: int | None = None
    # ISO date string, e.g. "2026-12-20"; a past date is allowed
    # and simply makes the task overdue.
    due_date: date | None = None

    _validate_title = field_validator("title")(_strip_or_fail)


class TaskUpdate(BaseModel):
    """Payload for updating a task. All fields are optional."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority | None = None
    assignee_id: int | None = None
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        return None if value is None else _strip_or_fail(value)


class TaskStatusUpdate(BaseModel):
    """Payload for the dedicated status transition endpoint."""

    status: TaskStatus


class TaskRead(BaseModel):
    """Task representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    board_id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    assignee_id: int | None
    reporter_id: int
    due_date: date | None
    created_at: datetime
    updated_at: datetime
