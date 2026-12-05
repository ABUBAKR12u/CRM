from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.database.Base import MyDb, utcnow
from app.model.memberships import Membership
from app.model.organizations import Organization
from app.model.password_resets import PasswordReset
from app.model.user_sessions import UserSession
from app.model.users import User
from app.routers.organizations import create_organization, my_organizations
from app.scheme.auth import (
    ForgotPassword,
    ForgotPasswordResponse,
    MeResponse,
    MyMembership,
    RefreshToken,
    Register,
    ResetPassword,
    SessionResponse,
    SwitchOrganization,
    TokenResponse,
)
from app.utils.checker import get_member, normalize_name
from app.utils.config import settings
from app.utils.devices import client_ip
from app.utils.email import send_reset_email
from app.utils.rate_limiting import (
    check_login_limit,
    clear_login_failures,
    limiter_by_ip_address,
    record_login_failure,
)
from app.utils.security import (
    CurrentSession,
    CurrentUser,
    create_new_token,
    hash_password,
    hash_token,
    new_token,
    open_session,
    revoke_sessions,
    token_pair,
    verify_password,
)

router = APIRouter(tags=["Auth"], prefix="/auth")


async def first_organization(db, user_id: int) -> int | None:
    return await db.scalar(
        select(Membership.organization_id)
        .join(Organization)
        .where(Membership.user_id == user_id, Membership.is_active, Organization.is_active)
        .order_by(Membership.id)
        .limit(1)
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter_by_ip_address.limit("5/hour")
async def register(request: Request, data: Register, db: MyDb):
    if await db.scalar(select(User.id).where(User.email == data.email)):
        raise HTTPException(409, "emailTaken")
    user = User(name=normalize_name(data.name), email=data.email, password=await hash_password(data.password))
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "emailTaken") from None
    organization = await create_organization(db, user, data.organization_name)
    session = await open_session(db, request, user, organization.id)
    await db.commit()
    return token_pair(session)


@router.post("/login", response_model=TokenResponse)
async def login(request: Request, db: MyDb, user_data: OAuth2PasswordRequestForm = Depends()):
    email = user_data.username.strip().lower()
    ip = client_ip(request)
    check_login_limit(ip, email)

    user = await db.scalar(select(User).where(User.email == email))
    if not await verify_password(user_data.password, user.password if user else None):
        record_login_failure(ip, email)
        raise HTTPException(401, "invalidCredentials")
    if not user.is_active:
        raise HTTPException(403, "blocked")

    clear_login_failures(email)
    session = await open_session(db, request, user, await first_organization(db, user.id))
    await db.commit()
    return token_pair(session)


@router.post("/refresh", response_model=TokenResponse)
@limiter_by_ip_address.limit("30/minute")
async def refresh_token(request: Request, token: RefreshToken, db: MyDb):
    return await create_new_token(token.refresh_token, db)


@router.post("/logout")
async def logout(db: MyDb, session: CurrentSession):
    session.revoked_at = utcnow()
    await db.commit()
    return {"msg": "Logged out"}


@router.post("/logout-all")
async def logout_all(db: MyDb, session: CurrentSession):
    await revoke_sessions(db, session.user_id)
    await db.commit()
    return {"msg": "All sessions closed"}


@router.get("/me", response_model=MeResponse)
async def me(db: MyDb, session: CurrentSession):
    organizations = await my_organizations(db, session.user_id)
    current = next((org for org in organizations if org["id"] == session.organization_id), None)
    membership = None
    if current:
        member = await get_member(db, current["id"], session.user_id)
        membership = MyMembership.model_validate(member)
        if member.manager_id:
            membership.manager_name = await db.scalar(select(User.name).where(User.id == member.manager_id))
    return {"user": session.user, "organization": current, "organizations": organizations, "membership": membership}


@router.post("/switch-organization", response_model=MeResponse)
async def switch_organization(data: SwitchOrganization, db: MyDb, session: CurrentSession):
    member = await get_member(db, data.organization_id, session.user_id)
    if not member or not member.is_active or not member.organization.is_active:
        raise HTTPException(404, "notFound")
    session.organization_id = member.organization_id
    await db.commit()
    return await me(db, session)


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(db: MyDb, session: CurrentSession):
    result = await db.execute(
        select(UserSession)
        .where(
            UserSession.user_id == session.user_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > utcnow(),
        )
        .order_by(UserSession.last_used_at.desc(), UserSession.id.desc())
    )
    return [
        {**SessionResponse.model_validate(row).model_dump(), "current": row.id == session.id}
        for row in result.scalars()
    ]


@router.delete("/sessions/{session_id}")
async def revoke_session(session_id: int, db: MyDb, current_user: CurrentUser):
    obj = await db.get(UserSession, session_id)
    if not obj or obj.user_id != current_user.id:
        raise HTTPException(404, "notFound")
    obj.revoked_at = obj.revoked_at or utcnow()
    await db.commit()
    return {"msg": "Session closed"}


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
@limiter_by_ip_address.limit("5/15 minutes")
async def forgot_password(request: Request, data: ForgotPassword, db: MyDb, background: BackgroundTasks):
    response = {"msg": "If the account exists, a reset link has been sent"}
    user = await db.scalar(select(User).where(User.email == data.email, User.is_active))
    if not user:
        return response

    await db.execute(
        update(PasswordReset)
        .where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None))
        .values(used_at=utcnow())
    )
    token = new_token()
    db.add(
        PasswordReset(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=utcnow() + timedelta(minutes=settings.RESET_TOKEN_MINUTES),
        )
    )
    await db.commit()
    background.add_task(send_reset_email, user.email, token, data.locale)
    if not settings.is_production:
        response["reset_token"] = token
    return response


@router.post("/reset-password")
@limiter_by_ip_address.limit("10/15 minutes")
async def reset_password(request: Request, data: ResetPassword, db: MyDb):
    reset = await db.scalar(
        select(PasswordReset).where(PasswordReset.token_hash == hash_token(data.token)).with_for_update()
    )
    if not reset or reset.used_at is not None or reset.expires_at <= utcnow() or not reset.user.is_active:
        raise HTTPException(400, "invalidToken")
    reset.used_at = utcnow()
    reset.user.password = await hash_password(data.password)
    await revoke_sessions(db, reset.user_id)
    await db.commit()
    return {"msg": "Password updated successfully"}
