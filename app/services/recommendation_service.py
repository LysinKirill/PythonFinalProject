import re
from collections import Counter
from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import TaskPriority, TaskStatus
from app.models.task import Task
from app.models.user import User
from app.services.task_service import require_board_member

# Words too common to say anything about task similarity; both languages of the
# product are covered. The tokenizer drops words shorter than 3 characters, so
# short entries like "и" or "на" are listed only for completeness.
_STOPWORDS = frozenset(
    (
        "the a an and or of to for in on with without at by from into after before "
        "not no this that these those it its is are was were be been being do does done "
        "для или и не нет на в во с со по под над от до за при о об из без "
        "это этот эта эти тот та те как что чтобы "
        "был была было были быть есть будет готово готова сделано сделана сделаны"
    ).split()
)

_WORD_PATTERN = re.compile(r"[a-zа-яё0-9]{3,}")

_PRIORITY_RANK = {
    TaskPriority.LOW: 0,
    TaskPriority.MEDIUM: 1,
    TaskPriority.HIGH: 2,
}


def _tokenize(task: Task) -> Counter:
    """Count meaningful lowercase words in the task title and description."""
    tokens: Counter = Counter()
    for text in (task.title, task.description):
        if text:
            tokens.update(
                word for word in _WORD_PATTERN.findall(text.lower()) if word not in _STOPWORDS
            )
    return tokens


def _history_profile(solved_tasks: Sequence[Task]) -> Counter:
    """Aggregate the word profile of the tasks the user has solved."""
    profile: Counter = Counter()
    for task in solved_tasks:
        profile += _tokenize(task)
    return profile


def _similarity(task: Task, profile: Counter) -> int:
    """Number of shared meaningful words between a task and the profile."""
    return sum((_tokenize(task) & profile).values())


def _backlog_fallback(open_tasks: Sequence[Task], limit: int) -> list[Task]:
    """Without history: unassigned todo tasks, highest priority first."""
    backlog = [t for t in open_tasks if t.assignee_id is None and t.status == TaskStatus.TODO]
    backlog.sort(key=lambda t: (-_PRIORITY_RANK[t.priority], t.created_at))
    return backlog[:limit]


async def recommend_tasks(
    session: AsyncSession, user: User, board_id: int, limit: int = 5
) -> Sequence[Task]:
    """Recommend open board tasks to the user based on their solved tasks.

    Open tasks are scored by word overlap with the tasks the user has already
    completed on this board. Without any history (or without matches) the
    fallback is the unassigned backlog, highest priority first.
    """
    await require_board_member(session, board_id, user.id)

    solved = (
        await session.scalars(
            select(Task).where(
                Task.board_id == board_id,
                Task.status == TaskStatus.DONE,
                Task.assignee_id == user.id,
            )
        )
    ).all()
    open_tasks = (
        await session.scalars(
            select(Task).where(
                Task.board_id == board_id,
                Task.status.in_((TaskStatus.TODO, TaskStatus.IN_PROGRESS)),
                (Task.assignee_id != user.id) | (Task.assignee_id.is_(None)),
            )
        )
    ).all()

    if not open_tasks:
        return []

    if solved:
        profile = _history_profile(solved)
        matched = [(task, _similarity(task, profile)) for task in open_tasks]
        matched = [(task, score) for task, score in matched if score > 0]
        if matched:
            matched.sort(
                key=lambda item: (
                    -item[1],
                    item[0].due_date is not None,
                    item[0].due_date or date.min,
                    item[0].created_at,
                )
            )
            return [task for task, _ in matched[:limit]]

    return _backlog_fallback(open_tasks, limit)
