from datetime import date, datetime

from pydantic import Field

from app.model.tasks import Priority, TaskStatus
from app.scheme.base import Response, Schema


class TaskAdd(Schema):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=600)
    assignee_id: int
    priority: Priority
    due: date


class TaskUpdate(Schema):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=600)
    assignee_id: int | None = None
    priority: Priority | None = None
    due: date | None = None


class TaskStatusUpdate(Schema):
    status: TaskStatus
    note: str | None = Field(default=None, max_length=300)


class TaskPermissions(Response):
    manage: bool
    advance: list[TaskStatus]


class TaskResponse(Response):
    id: int
    title: str
    description: str
    assignee_id: int
    assignee_name: str
    creator_id: int | None
    creator_name: str | None
    status: TaskStatus
    priority: Priority
    due: date
    note: str | None
    created_at: datetime
    updated_at: datetime
    can: TaskPermissions


class DashboardStats(Response):
    users: int
    team_tasks: int
    pending: int
    late: int
    my_tasks: int
    done: int
