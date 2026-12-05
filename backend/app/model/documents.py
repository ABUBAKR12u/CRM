import enum
from datetime import datetime

from sqlalchemy import Boolean, Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.Base import Base, UTCDateTime, utcnow
from app.model.users import User


class DocCategory(enum.StrEnum):
    contract = "contract"
    report = "report"
    policy = "policy"
    other = "other"


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (Index("ix_documents_organization_owner", "organization_id", "owner_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    category: Mapped[DocCategory] = mapped_column(Enum(DocCategory))
    description: Mapped[str] = mapped_column(String(600), default="")
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    shared: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    owner: Mapped[User] = relationship(lazy="selectin")

    @property
    def owner_name(self) -> str:
        return self.owner.name
