from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User

# A literal %, _ or backslash in the query must not act as a LIKE wildcard.
_LIKE_ESCAPE = "\\"


def _escape_like(value: str) -> str:
    return (
        value.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2)
        .replace("%", f"{_LIKE_ESCAPE}%")
        .replace("_", f"{_LIKE_ESCAPE}_")
    )


async def search_users(session: AsyncSession, query: str, limit: int = 10) -> list[User]:
    """Find users whose email or name contains the query (case-insensitive)."""
    pattern = f"%{_escape_like(query.strip())}%"
    result = await session.scalars(
        select(User)
        .where(
            or_(
                User.email.ilike(pattern, escape=_LIKE_ESCAPE),
                User.first_name.ilike(pattern, escape=_LIKE_ESCAPE),
                User.last_name.ilike(pattern, escape=_LIKE_ESCAPE),
            )
        )
        .order_by(User.last_name, User.first_name)
        .limit(limit)
    )
    return list(result)
