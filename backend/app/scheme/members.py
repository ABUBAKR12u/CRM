from datetime import datetime

from pydantic import Field

from app.model.memberships import Role
from app.scheme.base import Response, Schema


class MemberUpdate(Schema):
    role: Role | None = None
    branch_id: int | None = None
    department_id: int | None = None
    manager_id: int | None = None
    is_active: bool | None = None


class MemberResponse(Response):
    id: int = Field(validation_alias="user_id")
    membership_id: int = Field(validation_alias="id")
    name: str
    email: str
    role: Role
    branch_id: int | None
    department_id: int | None
    dept: str
    manager_id: int | None
    is_active: bool
    created_at: datetime


class TeamMemberResponse(MemberResponse):
    open: int = 0
    review: int = 0
    done: int = 0
