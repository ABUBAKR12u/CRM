from datetime import datetime

from pydantic import ConfigDict, Field

from app.model.memberships import Role
from app.scheme.auth import Locale
from app.scheme.base import Email, Name, Response, Schema


class InvitationAdd(Schema):
    email: Email
    role: Role = Role.employee
    branch_id: int | None = None
    department_id: int | None = None
    manager_id: int | None = None
    locale: Locale = "uz"


class InvitationResponse(Response):
    id: int
    email: str
    role: Role
    branch_id: int | None
    department_id: int | None
    manager_id: int | None
    expires_at: datetime
    created_at: datetime
    token: str | None = None


class InvitationPreview(Response):
    organization_name: str
    email: str
    role: Role
    user_exists: bool


class InvitationAccept(Schema):
    model_config = ConfigDict(str_strip_whitespace=False)

    token: str = Field(min_length=10, max_length=256)
    name: Name | None = None
    password: str = Field(min_length=1, max_length=128)
