from fastapi import APIRouter, Depends
from fastapi_pagination import Page
from fastapi_pagination.ext.sqlalchemy import apaginate
from sqlalchemy import select

from app.database.Base import MyDb
from app.model.audit_logs import AuditAction, AuditLog
from app.model.memberships import Role
from app.scheme.audit import AuditResponse
from app.utils.security import require_role

router = APIRouter(tags=["Audit"], prefix="/audit")


@router.get("/", response_model=Page[AuditResponse])
async def list_audit(db: MyDb, action: AuditAction | None = None, current_member=Depends(require_role(Role.admin))):
    query = select(AuditLog).where(AuditLog.organization_id == current_member.organization_id)
    if action is not None:
        query = query.where(AuditLog.action == action)
    return await apaginate(db, query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()))
