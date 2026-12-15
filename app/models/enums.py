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


class TaskType(str, enum.Enum):
    """Nature of the work: a defect, a new capability or an enhancement."""

    BUG = "bug"
    FEATURE = "feature"
    IMPROVEMENT = "improvement"


class MemberRole(str, enum.Enum):
    """Role of a user inside a specific board."""

    ADMIN = "admin"
    MEMBER = "member"
