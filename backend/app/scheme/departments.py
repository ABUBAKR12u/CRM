from datetime import datetime

from pydantic import Field

from app.scheme.base import Response, Schema


class DepartmentBase(Schema):
    name: str = Field(min_length=2, max_length=80)
    branch_id: int | None = None


class DepartmentAdd(DepartmentBase):
    pass


class DepartmentUpdate(DepartmentBase):
    pass


class DepartmentResponse(Response):
    id: int
    name: str
    branch_id: int | None
    created_at: datetime
