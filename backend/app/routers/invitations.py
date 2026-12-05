from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import select, update

from app.database.Base import MyDb, utcnow
from app.model.audit_logs import AuditAction
from app.model.invitations import Invitation
from app.model.memberships import Membership, Role
from app.model.users import User
from app.scheme.auth import TokenResponse
from app.scheme.base import is_strong_password
from app.scheme.invitations import InvitationAccept, InvitationAdd, InvitationPreview, InvitationResponse
from app.utils.audit import log_audit
from app.utils.checker import check_manager, check_structure, check_tenant, get_member, normalize_name
from app.utils.config import settings
from app.utils.email import send_invite_email
from app.utils.rate_limiting import limiter_by_ip_address
from app.utils.security import (
    hash_password,
    hash_token,
    new_token,
    open_session,
    require_role,
    token_pair,
    verify_password,
)

router = APIRouter(tags=["Invitations"], prefix="/invitations")


def pending(query):
    return query.where(
        Invitation.accepted_at.is_(None), Invitation.revoked_at.is_(None), Invitation.expires_at > utcnow()
    )


async def check_invitation(db, token: str) -> Invitation:
    invitation = await db.scalar(
        pending(select(Invitation).where(Invitation.token_hash == hash_token(token))).with_for_update()
    )
    if not invitation or not invitation.organization.is_active:
        raise HTTPException(400, "invalidToken")
    return invitation


@router.post("/", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def add_invitation(
    invitation: InvitationAdd,
    db: MyDb,
    background: BackgroundTasks,
    current_member=Depends(require_role(Role.admin)),
):
    organization_id = current_member.organization_id
    existing = await db.scalar(select(User.id).where(User.email == invitation.email))
    if existing and await get_member(db, organization_id, existing):
        raise HTTPException(409, "alreadyMember")
    await check_structure(db, organization_id, invitation.branch_id, invitation.department_id)
    manager_id = invitation.manager_id if invitation.role is Role.employee else None
    if manager_id is not None:
        await check_manager(db, organization_id, manager_id)

    await db.execute(
        pending(update(Invitation))
        .where(Invitation.organization_id == organization_id, Invitation.email == invitation.email)
        .values(revoked_at=utcnow())
    )
    token = new_token()
    obj = Invitation(
        **invitation.model_dump(exclude={"locale", "manager_id"}),
        manager_id=manager_id,
        organization_id=organization_id,
        token_hash=hash_token(token),
        invited_by=current_member.user_id,
        expires_at=utcnow() + timedelta(days=settings.INVITE_DAYS),
    )
    db.add(obj)
    log_audit(db, organization_id, current_member.user, AuditAction.user_create, obj.email)
    await db.commit()
    background.add_task(send_invite_email, obj.email, token, current_member.organization.name, invitation.locale)
    response = InvitationResponse.model_validate(obj)
    if not settings.is_production:
        response.token = token
    return response


@router.get("/", response_model=list[InvitationResponse])
async def list_invitations(db: MyDb, current_member=Depends(require_role(Role.admin))):
    result = await db.execute(
        pending(select(Invitation))
        .where(Invitation.organization_id == current_member.organization_id)
        .order_by(Invitation.created_at.desc())
    )
    return result.scalars().all()


@router.delete("/{invitation_id}")
async def revoke_invitation(invitation_id: int, db: MyDb, current_member=Depends(require_role(Role.admin))):
    obj = await check_tenant(db, Invitation, invitation_id, current_member.organization_id)
    obj.revoked_at = obj.revoked_at or utcnow()
    await db.commit()
    return {"msg": "Invitation revoked successfully"}


@router.get("/preview", response_model=InvitationPreview)
@limiter_by_ip_address.limit("30/15 minutes")
async def preview_invitation(request: Request, token: str, db: MyDb):
    invitation = await check_invitation(db, token)
    user_exists = await db.scalar(select(User.id).where(User.email == invitation.email)) is not None
    return {
        "organization_name": invitation.organization.name,
        "email": invitation.email,
        "role": invitation.role,
        "user_exists": user_exists,
    }


@router.post("/accept", response_model=TokenResponse)
@limiter_by_ip_address.limit("10/15 minutes")
async def accept_invitation(request: Request, data: InvitationAccept, db: MyDb):
    invitation = await check_invitation(db, data.token)
    user = await db.scalar(select(User).where(User.email == invitation.email))
    if user:
        if not await verify_password(data.password, user.password):
            raise HTTPException(400, "wrongPassword")
        if not user.is_active:
            raise HTTPException(403, "blocked")
    else:
        if not data.name:
            raise HTTPException(400, "nameRequired")
        if not is_strong_password(data.password):
            raise HTTPException(400, "passwordWeak")
        user = User(name=normalize_name(data.name), email=invitation.email, password=await hash_password(data.password))
        db.add(user)
        await db.flush()

    if await get_member(db, invitation.organization_id, user.id):
        raise HTTPException(409, "alreadyMember")
    manager_id = invitation.manager_id
    if manager_id is not None:
        manager = await get_member(db, invitation.organization_id, manager_id)
        if not manager or manager.role is not Role.manager or not manager.is_active:
            manager_id = None
    db.add(
        Membership(
            organization_id=invitation.organization_id,
            user_id=user.id,
            role=invitation.role,
            branch_id=invitation.branch_id,
            department_id=invitation.department_id,
            manager_id=manager_id,
        )
    )
    invitation.accepted_at = utcnow()
    session = await open_session(db, request, user, invitation.organization_id)
    await db.commit()
    return token_pair(session)
