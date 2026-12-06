"""Pydantic schemas for boards and board membership."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import MemberRole


def _strip_or_fail(value: str) -> str:
    """Reject titles that are empty or contain only whitespace."""
    stripped = value.strip()
    if not stripped:
        raise ValueError("Title must not be blank")
    return stripped


class BoardCreate(BaseModel):
    """Payload for creating a board."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)

    _validate_title = field_validator("title")(_strip_or_fail)


class BoardUpdate(BaseModel):
    """Payload for updating a board. All fields are optional."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        return None if value is None else _strip_or_fail(value)


class BoardRead(BaseModel):
    """Board representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    owner_id: int
    created_at: datetime


class BoardMemberAdd(BaseModel):
    """Payload for adding a user to a board."""

    user_id: int
    role: MemberRole = MemberRole.MEMBER


class BoardMemberRead(BaseModel):
    """A single board membership entry."""

    user_id: int
    role: MemberRole
    full_name: str
    joined_at: datetime


class BoardReadDetailed(BoardRead):
    """Board representation including the full member list."""

    members: list[BoardMemberRead]


class BoardStats(BaseModel):
    """Aggregated task statistics for a single board."""

    total: int
    todo: int
    in_progress: int
    done: int
    # Tasks whose due_date has passed while not being done yet.
    overdue: int
