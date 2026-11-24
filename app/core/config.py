"""Application settings loaded from environment variables (.env is supported)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime settings of the service with sane defaults."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Async SQLAlchemy connection string. PostgreSQL in docker-compose,
    # SQLite is used for local runs and the test suite.
    database_url: str = "postgresql+asyncpg://kanban:kanban@localhost:5432/kanban"

    # JWT settings for the authentication layer.
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # Default pagination limits for list endpoints.
    default_page_size: int = 20
    max_page_size: int = 100


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance so env vars are parsed only once."""
    return Settings()
