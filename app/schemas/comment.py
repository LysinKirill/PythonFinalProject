"""Pydantic schemas for task comments."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CommentCreate(BaseModel):
    """Payload for adding a comment to a task."""

    text: str = Field(min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        """Reject comments that are empty or contain only whitespace."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Comment text must not be blank")
        return stripped


class CommentRead(BaseModel):
    """Comment representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    author_id: int
    text: str
    created_at: datetime
