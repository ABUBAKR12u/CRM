from app.model.audit_logs import AuditAction, AuditLog
from app.model.users import User


def log_audit(db, organization_id: int | None, user: User, action: AuditAction, target: str) -> None:
    if organization_id is None:
        return
    db.add(
        AuditLog(
            organization_id=organization_id,
            actor_id=user.id,
            actor_name=user.name[:80],
            action=action,
            target=target[:200],
        )
    )
