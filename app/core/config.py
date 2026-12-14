import logging
import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Service settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    database_url: str = "postgresql+asyncpg://kanban:kanban@localhost:5432/kanban"

    # The secret must be provided via the JWT_SECRET variable; see get_settings().
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    # Access tokens are short-lived; refresh tokens let clients get a new pair
    # without asking the user to log in again.
    refresh_token_expire_days: int = 7

    # Default pagination limits for list endpoints.
    default_page_size: int = 20
    max_page_size: int = 100


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance so env vars are parsed only once."""
    settings = Settings()
    if not settings.jwt_secret:
        # A hardcoded fallback secret would be a security hole, so a random
        # one-time value is generated instead. Tokens simply stop working
        # after a restart, which is acceptable only for demo runs.
        logger.error(
            "JWT_SECRET environment variable is not set. "
            "Using a random one-time secret for demo purposes; "
            "issued tokens will not survive a restart. "
            "Set JWT_SECRET for real usage."
        )
        settings.jwt_secret = secrets.token_hex(32)
    return settings
