"""Shared FastAPI dependencies (database session, current user)."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a request-scoped database session, closing it afterwards."""
    async with async_session_factory() as session:
        yield session
