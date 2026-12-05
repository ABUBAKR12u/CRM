from datetime import datetime

from pydantic import Field

from app.scheme.base import Response, Schema


class OrganizationAdd(Schema):
    name: str = Field(min_length=2, max_length=120)


class OrganizationUpdate(OrganizationAdd):
    ai_enabled: bool | None = None
    email_notifications: bool | None = None


class OrganizationResponse(Response):
    id: int
    name: str
    slug: str
    is_active: bool
    ai_enabled: bool
    email_notifications: bool
    created_at: datetime
