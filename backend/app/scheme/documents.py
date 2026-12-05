from datetime import datetime

from pydantic import Field

from app.model.documents import DocCategory
from app.scheme.base import Response, Schema


class DocumentAdd(Schema):
    title: str = Field(min_length=3, max_length=120)
    category: DocCategory
    description: str = Field(default="", max_length=600)
    shared: bool = False


class DocumentResponse(Response):
    id: int
    title: str
    category: DocCategory
    description: str
    owner_id: int
    owner_name: str
    shared: bool
    created_at: datetime
    updated_at: datetime
    can_delete: bool
