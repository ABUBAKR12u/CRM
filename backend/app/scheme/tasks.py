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
    done_week: int
    sessions: int
    team_rate: int
    my_rate: int


class AnalyticsTotals(Response):
    tasks: int
    done: int
    open: int
    late: int
    rate: int


class StatusCount(Response):
    status: TaskStatus
    count: int


class DepartmentStats(Response):
    dept: str
    open: int
    done: int


class PersonStats(Response):
    id: int
    name: str
    open: int
    done: int
    late: int


class Analytics(Response):
    totals: AnalyticsTotals
    by_status: list[StatusCount]
    by_dept: list[DepartmentStats]
    by_person: list[PersonStats]
