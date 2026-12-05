import enum
from datetime import date, datetime

from sqlalchemy import Date, Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.Base import Base, UTCDateTime, utcnow
from app.model.users import User


class TaskStatus(enum.StrEnum):
    todo = "todo"
    in_progress = "in_progress"
    review = "review"
    done = "done"


class Priority(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_organization_assignee", "organization_id", "assignee_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(600), default="")
    assignee_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    creator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), default=TaskStatus.todo)
    priority: Mapped[Priority] = mapped_column(Enum(Priority))
    due: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    assignee: Mapped[User] = relationship(foreign_keys=[assignee_id], lazy="selectin")
    creator: Mapped[User | None] = relationship(foreign_keys=[creator_id], lazy="selectin")

    @property
    def assignee_name(self) -> str:
        return self.assignee.name

    @property
    def creator_name(self) -> str | None:
        return self.creator.name if self.creator else None
