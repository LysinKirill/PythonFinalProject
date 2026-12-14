from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def search_users(session: AsyncSession, query: str, limit: int = 10) -> list[User]:
    """Find users whose email or name contains the query (case-insensitive)."""
    pattern = f"%{query.strip()}%"
    result = await session.scalars(
        select(User)
        .where(
            or_(
                User.email.ilike(pattern),
                User.first_name.ilike(pattern),
                User.last_name.ilike(pattern),
            )
        )
        .order_by(User.last_name, User.first_name)
        .limit(limit)
    )
    return list(result)
