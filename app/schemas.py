import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict
from fastapi_users import schemas


class PostResponse(BaseModel):
    """Matches what /upload, /feed, and /posts/{id} actually return.
    Using this as a FastAPI response_model gives automatic validation,
    correct OpenAPI docs, and guards against accidentally leaking fields.
    """
    id: uuid.UUID
    user_id: uuid.UUID
    caption: Optional[str] = None
    url: str
    file_id: Optional[str] = None
    file_type: str
    file_name: str
    created_at: datetime
    is_owner: Optional[bool] = None
    email: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class FeedResponse(BaseModel):
    posts: list[PostResponse]


class UserRead(schemas.BaseUser[uuid.UUID]):
    pass


class UserCreate(schemas.BaseUserCreate):
    pass


class UserUpdate(schemas.BaseUserUpdate):
    pass