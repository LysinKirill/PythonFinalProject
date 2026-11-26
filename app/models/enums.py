"""Enumerations shared by models, schemas and business logic."""

import enum


class TaskStatus(str, enum.Enum):
    """Lifecycle of a task on the kanban board."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskPriority(str, enum.Enum):
    """Relative importance of a task."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class MemberRole(str, enum.Enum):
    """Role of a user inside a specific board."""

    ADMIN = "admin"
    MEMBER = "member"
