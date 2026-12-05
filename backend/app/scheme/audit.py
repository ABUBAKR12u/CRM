from datetime import datetime

from app.model.audit_logs import AuditAction
from app.scheme.base import Response


class AuditResponse(Response):
    id: int
    actor_id: int | None
    actor_name: str
    action: AuditAction
    target: str
    created_at: datetime
