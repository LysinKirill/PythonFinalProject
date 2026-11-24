"""Async engine and session factory for the application."""

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(settings.database_url, echo=False)

# expire_on_commit=False keeps ORM objects usable after commit,
# which is convenient for request handlers that return them.
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)
