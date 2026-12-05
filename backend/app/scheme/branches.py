from datetime import datetime

from pydantic import Field

from app.scheme.base import Response, Schema


class BranchBase(Schema):
    name: str = Field(min_length=2, max_length=120)
    address: str = Field(default="", max_length=255)


class BranchAdd(BranchBase):
    pass


class BranchUpdate(BranchBase):
    is_active: bool = True


class BranchResponse(Response):
    id: int
    name: str
    address: str
    is_active: bool
    created_at: datetime
