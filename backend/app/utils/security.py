import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy import select, update

from app.database.Base import MyDb, utcnow
from app.model.memberships import Membership, Role
from app.model.user_sessions import UserSession
from app.model.users import User
from app.utils.config import settings
from app.utils.devices import client_ip, describe_device

pwd_context = PasswordHash.recommended()
DUMMY_HASH = pwd_context.hash("dummy-password-for-timing")

bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def hash_password(password: str) -> str:
    return await run_in_threadpool(pwd_context.hash, password)


async def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    matches = await run_in_threadpool(pwd_context.verify, plain_password, hashed_password or DUMMY_HASH)
    return matches and hashed_password is not None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(payload: dict, expires_at) -> str:
    return jwt.encode(
        {**payload, "exp": expires_at}, settings.SECRET_KEY.get_secret_value(), algorithm=settings.ALGORITHM
    )


def decode_token(token: str, token_type: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY.get_secret_value(),
            algorithms=[settings.ALGORITHM],
            options={"require": ["exp", "sub", "sid", "type"]},
        )
    except jwt.InvalidTokenError:
        return None
    return payload if payload.get("type") == token_type else None


def create_access_token(session: UserSession) -> str:
    expires_at = utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_MINUTES)
    return create_token({"sub": str(session.user_id), "sid": session.id, "type": "access"}, expires_at)


def create_refresh_token(session: UserSession) -> str:
    payload = {"sub": str(session.user_id), "sid": session.id, "jti": session.refresh_jti, "type": "refresh"}
    return create_token(payload, session.expires_at)


def token_pair(session: UserSession) -> dict:
    return {
        "access_token": create_access_token(session),
        "refresh_token": create_refresh_token(session),
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
    }


async def open_session(db, request: Request, user: User, organization_id: int | None) -> UserSession:
    user_agent = request.headers.get("user-agent", "")
    session = UserSession(
        user_id=user.id,
        organization_id=organization_id,
        refresh_jti=new_token(),
        ip=client_ip(request),
        user_agent=user_agent[:400],
        expires_at=utcnow() + timedelta(days=settings.REFRESH_TOKEN_DAYS),
        **describe_device(user_agent),
    )
    db.add(session)
    await db.flush()
    return session


async def revoke_sessions(db, user_id: int, keep_id: int | None = None) -> None:
    query = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if keep_id is not None:
        query = query.where(UserSession.id != keep_id)
    await db.execute(query.values(revoked_at=utcnow()))


def session_is_alive(session: UserSession | None, user_id: str) -> bool:
    return (
        session is not None
        and str(session.user_id) == user_id
        and session.revoked_at is None
        and session.expires_at > utcnow()
        and session.user.is_active
    )


async def create_new_token(token: str, db) -> dict:
    payload = decode_token(token, "refresh")
    if not payload or "jti" not in payload:
        raise HTTPException(401, "invalidToken")
    session = await db.scalar(select(UserSession).where(UserSession.id == payload["sid"]).with_for_update())
    if not session_is_alive(session, payload["sub"]):
        raise HTTPException(401, "invalidToken")
    if not hmac.compare_digest(payload["jti"], session.refresh_jti):
        session.revoked_at = utcnow()
        await db.commit()
        raise HTTPException(401, "tokenReused")
    session.refresh_jti = new_token()
    session.last_used_at = utcnow()
    await db.commit()
    return token_pair(session)


async def get_current_session(db: MyDb, token: str = Depends(bearer)) -> UserSession:
    payload = decode_token(token, "access")
    session = await db.get(UserSession, payload["sid"]) if payload else None
    if not session_is_alive(session, payload["sub"] if payload else ""):
        raise HTTPException(401, "unauthorized", headers={"WWW-Authenticate": "Bearer"})
    return session


CurrentSession = Annotated[UserSession, Depends(get_current_session)]


async def get_current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_member(db: MyDb, session: CurrentSession) -> Membership:
    if session.organization_id is None:
        raise HTTPException(403, "noOrganization")
    member = await db.scalar(
        select(Membership).where(
            Membership.organization_id == session.organization_id, Membership.user_id == session.user_id
        )
    )
    if not member or not member.is_active or not member.organization.is_active:
        raise HTTPException(403, "forbidden")
    return member


CurrentMember = Annotated[Membership, Depends(get_current_member)]


def require_role(*allow_roles: Role):
    async def checker(member: CurrentMember) -> Membership:
        if member.role not in allow_roles:
            raise HTTPException(403, "forbidden")
        return member

    return checker
