from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    """Notification representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    text: str
    task_id: int | None
    is_read: bool
    created_at: datetime
