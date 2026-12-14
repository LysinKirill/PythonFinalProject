from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.board import Board, BoardMember
from app.models.enums import MemberRole, TaskStatus
from app.models.task import Task
from app.models.user import User
from app.schemas.board import (
    BoardCreate,
    BoardMemberAdd,
    BoardMemberRead,
    BoardStats,
    BoardUpdate,
)
from app.services.exceptions import (
    AlreadyMemberError,
    MemberNotFoundError,
    NotFoundError,
    PermissionDeniedError,
)


async def _get_membership(session: AsyncSession, board_id: int, user_id: int) -> BoardMember | None:
    """Return the membership record for a user on a board, if any."""
    return await session.get(BoardMember, (board_id, user_id))


async def _get_board_or_raise(session: AsyncSession, board_id: int) -> Board:
    """Fetch a board by id or raise NotFoundError."""
    board = await session.get(Board, board_id)
    if board is None:
        raise NotFoundError("Board not found")
    return board


def _require_membership(membership: BoardMember | None) -> BoardMember:
    """Ensure the user belongs to the board, otherwise deny access."""
    if membership is None:
        raise PermissionDeniedError("You are not a member of this board")
    return membership


def _require_admin(membership: BoardMember) -> None:
    """Ensure the membership role allows management operations."""
    if membership.role != MemberRole.ADMIN:
        raise PermissionDeniedError("Only board admins can perform this action")


async def create_board(session: AsyncSession, owner: User, data: BoardCreate) -> Board:
    """Create a board; the creator becomes its first admin member."""
    board = Board(
        title=data.title,
        description=data.description,
        owner_id=owner.id,
    )
    board.members.append(BoardMember(user_id=owner.id, role=MemberRole.ADMIN))
    session.add(board)
    await session.commit()
    await session.refresh(board)
    return board


async def list_boards_for_user(session: AsyncSession, user: User) -> list[Board]:
    """Return all boards the user owns or participates in."""
    result = await session.scalars(
        select(Board)
        .join(BoardMember, BoardMember.board_id == Board.id)
        .where(BoardMember.user_id == user.id)
        .order_by(Board.created_at.desc())
    )
    return list(result)


async def get_board_for_user(
    session: AsyncSession, user: User, board_id: int
) -> tuple[Board, list[BoardMemberRead]]:
    """Return a board with its member list, checking the user has access."""
    board = await _get_board_or_raise(session, board_id)
    _require_membership(await _get_membership(session, board_id, user.id))

    result = await session.execute(
        select(User, BoardMember.role, BoardMember.joined_at)
        .join(BoardMember, BoardMember.user_id == User.id)
        .where(BoardMember.board_id == board_id)
        .order_by(BoardMember.joined_at)
    )
    members = [
        BoardMemberRead(
            user_id=row_user.id,
            role=role,
            first_name=row_user.first_name,
            last_name=row_user.last_name,
            joined_at=joined,
        )
        for row_user, role, joined in result.all()
    ]
    return board, members


async def update_board(
    session: AsyncSession, user: User, board_id: int, data: BoardUpdate
) -> Board:
    """Update board attributes; requires the admin role."""
    board = await _get_board_or_raise(session, board_id)
    _require_admin(_require_membership(await _get_membership(session, board_id, user.id)))

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(board, field, value)
    await session.commit()
    await session.refresh(board)
    return board


async def delete_board(session: AsyncSession, user: User, board_id: int) -> None:
    """Delete the board together with its tasks and members; requires the admin role."""
    board = await _get_board_or_raise(session, board_id)
    _require_admin(_require_membership(await _get_membership(session, board_id, user.id)))

    await session.delete(board)
    await session.commit()


async def add_member(
    session: AsyncSession, actor: User, board_id: int, data: BoardMemberAdd
) -> BoardMemberRead:
    """Add an existing user to the board; requires the admin role."""
    board = await _get_board_or_raise(session, board_id)
    _require_admin(_require_membership(await _get_membership(session, board_id, actor.id)))

    target = await session.get(User, data.user_id)
    if target is None:
        raise NotFoundError("User not found")
    if await _get_membership(session, board_id, data.user_id) is not None:
        raise AlreadyMemberError("User is already a member of this board")

    membership = BoardMember(board_id=board.id, user_id=data.user_id, role=data.role)
    session.add(membership)
    await session.commit()
    return BoardMemberRead(
        user_id=target.id,
        role=data.role,
        first_name=target.first_name,
        last_name=target.last_name,
        joined_at=membership.joined_at,
    )


async def remove_member(session: AsyncSession, actor: User, board_id: int, user_id: int) -> None:
    """Remove a user from the board; requires the admin role."""
    board = await _get_board_or_raise(session, board_id)
    _require_admin(_require_membership(await _get_membership(session, board_id, actor.id)))

    membership = await _get_membership(session, board_id, user_id)
    if membership is None:
        raise MemberNotFoundError("User is not a member of this board")
    if membership.user_id == board.owner_id:
        raise PermissionDeniedError("The board owner cannot be removed")

    await session.execute(
        delete(BoardMember).where(BoardMember.board_id == board_id, BoardMember.user_id == user_id)
    )
    await session.commit()


async def get_board_stats(session: AsyncSession, user: User, board_id: int) -> BoardStats:
    """Aggregate task counters for the board, including overdue tasks."""
    board = await _get_board_or_raise(session, board_id)
    _require_membership(await _get_membership(session, board_id, user.id))

    status_rows = await session.execute(
        select(Task.status, func.count()).where(Task.board_id == board.id).group_by(Task.status)
    )
    status_counts = {status: count for status, count in status_rows.all()}

    today = datetime.now(UTC).date()
    overdue = await session.scalar(
        select(func.count()).where(
            Task.board_id == board.id,
            Task.status != TaskStatus.DONE,
            Task.due_date < today,
        )
    )

    return BoardStats(
        total=sum(status_counts.values()),
        todo=status_counts.get(TaskStatus.TODO, 0),
        in_progress=status_counts.get(TaskStatus.IN_PROGRESS, 0),
        done=status_counts.get(TaskStatus.DONE, 0),
        overdue=overdue or 0,
    )
