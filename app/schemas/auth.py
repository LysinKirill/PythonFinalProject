from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    """Payload for user registration."""

    email: EmailStr
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    # Store only the hash; 8 characters is the minimum acceptable length.
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    """Payload for the login endpoint."""

    email: EmailStr
    password: str


class PasswordChange(BaseModel):
    """Payload for changing the current user's password."""

    current_password: str = Field(min_length=1, max_length=128)
    # Same policy as registration: only the hash is stored.
    new_password: str = Field(min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    """Payload for the token refresh endpoint."""

    refresh_token: str


class UserBrief(BaseModel):
    """Short user card for search results (adding members, assignees)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    first_name: str
    last_name: str


class UserRead(BaseModel):
    """User representation returned by the API (never includes the password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    first_name: str
    last_name: str
    created_at: datetime


class Token(BaseModel):
    """JWT token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
