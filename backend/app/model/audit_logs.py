import enum
from datetime import datetime

from sqlalchemy import Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.Base import Base, UTCDateTime, utcnow


class AuditAction(enum.StrEnum):
    user_create = "user_create"
    user_update = "user_update"
    user_delete = "user_delete"
    task_create = "task_create"
    task_update = "task_update"
    task_delete = "task_delete"
    doc_create = "doc_create"
    doc_delete = "doc_delete"
    settings_update = "settings_update"
    profile_update = "profile_update"
    password_change = "password_change"


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_organization_created", "organization_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_name: Mapped[str] = mapped_column(String(80))
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction))
    target: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
