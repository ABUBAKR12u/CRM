from fastapi import APIRouter, HTTPException

from app.database.Base import MyDb
from app.model.audit_logs import AuditAction
from app.scheme.auth import UserShort
from app.scheme.profile import PasswordChange, ProfileUpdate
from app.utils.audit import log_audit
from app.utils.checker import normalize_name
from app.utils.security import CurrentSession, hash_password, revoke_sessions, verify_password

router = APIRouter(tags=["Profile"], prefix="/profile")


@router.patch("/", response_model=UserShort)
async def update_profile(data: ProfileUpdate, db: MyDb, session: CurrentSession):
    session.user.name = normalize_name(data.name)
    log_audit(db, session.organization_id, session.user, AuditAction.profile_update, session.user.name)
    await db.commit()
    return session.user


@router.post("/password")
async def change_password(data: PasswordChange, db: MyDb, session: CurrentSession):
    if not await verify_password(data.current, session.user.password):
        raise HTTPException(400, "wrongPassword")
    session.user.password = await hash_password(data.password)
    await revoke_sessions(db, session.user_id, keep_id=session.id)
    log_audit(db, session.organization_id, session.user, AuditAction.password_change, session.user.name)
    await db.commit()
    return {"msg": "Password changed successfully"}
