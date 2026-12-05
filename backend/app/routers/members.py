from fastapi import APIRouter, Depends, HTTPException
from fastapi_pagination import Page
from fastapi_pagination.ext.sqlalchemy import apaginate
from sqlalchemy import delete, select, update

from app.database.Base import MyDb
from app.model.audit_logs import AuditAction
from app.model.memberships import Membership, Role
from app.model.tasks import Task, TaskStatus
from app.model.user_sessions import UserSession
from app.model.users import User
from app.scheme.members import MemberResponse, MemberUpdate
from app.utils.audit import log_audit
from app.utils.checker import active_admins, check_manager, check_member, check_structure
from app.utils.security import require_role

router = APIRouter(tags=["Members"], prefix="/members")


@router.get("/", response_model=Page[MemberResponse])
async def list_members(
    db: MyDb,
    role: Role | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    current_member=Depends(require_role(Role.admin)),
):
    query = (select(Membership).join(User, Membership.user_id == User.id)).where(
        Membership.organization_id == current_member.organization_id
    )
    if role is not None:
        query = query.where(Membership.role == role)
    if is_active is not None:
        query = query.where(Membership.is_active == is_active)
    if search:
        query = query.where(User.name.ilike(f"%{search}%") | User.email.ilike(f"%{search}%"))
    return await apaginate(db, query.order_by(User.name, Membership.id))


@router.get("/managers", response_model=list[MemberResponse])
async def list_managers(db: MyDb, current_member=Depends(require_role(Role.admin))):
    result = await db.execute(
        select(Membership).where(
            Membership.organization_id == current_member.organization_id,
            Membership.role == Role.manager,
            Membership.is_active,
        )
    )
    return sorted(result.scalars(), key=lambda member: member.name)


@router.get("/{user_id}", response_model=MemberResponse)
async def get_member(user_id: int, db: MyDb, current_member=Depends(require_role(Role.admin))):
    return await check_member(db, current_member.organization_id, user_id)


@router.patch("/{user_id}", response_model=MemberResponse)
async def update_member(user_id: int, member: MemberUpdate, db: MyDb, current_member=Depends(require_role(Role.admin))):
    organization_id = current_member.organization_id
    obj = await check_member(db, organization_id, user_id)
    data = member.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(400, "empty")

    role = data.pop("role", None) or obj.role
    active = data.pop("is_active", None)
    active = obj.is_active if active is None else active
    if obj.user_id == current_member.user_id and (role != obj.role or not active):
        raise HTTPException(409, "selfAction")
    keeps_admin = role is Role.admin and active
    if obj.role is Role.admin and obj.is_active and not keeps_admin and await active_admins(db, organization_id) <= 1:
        raise HTTPException(409, "lastAdmin")

    await check_structure(db, organization_id, data.get("branch_id"), data.get("department_id"))
    manager_id = data.pop("manager_id", obj.manager_id) if role is Role.employee else None
    data.pop("manager_id", None)
    if manager_id is not None:
        if manager_id == obj.user_id:
            raise HTTPException(400, "invalidManager")
        await check_manager(db, organization_id, manager_id)

    if obj.role is Role.manager and (role is not Role.manager or not active):
        await db.execute(
            update(Membership)
            .where(Membership.organization_id == organization_id, Membership.manager_id == obj.user_id)
            .values(manager_id=None)
        )

    for field, value in data.items():
        setattr(obj, field, value)
    obj.role, obj.is_active, obj.manager_id = role, active, manager_id
    log_audit(db, organization_id, current_member.user, AuditAction.user_update, obj.name)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/{user_id}")
async def delete_member(user_id: int, db: MyDb, current_member=Depends(require_role(Role.admin))):
    organization_id = current_member.organization_id
    obj = await check_member(db, organization_id, user_id)
    if obj.user_id == current_member.user_id:
        raise HTTPException(409, "selfAction")
    if obj.role is Role.admin and obj.is_active and await active_admins(db, organization_id) <= 1:
        raise HTTPException(409, "lastAdmin")
    open_task = await db.scalar(
        select(Task.id)
        .where(Task.organization_id == organization_id, Task.assignee_id == user_id, Task.status != TaskStatus.done)
        .limit(1)
    )
    if open_task is not None:
        raise HTTPException(409, "hasOpenTasks")

    await db.execute(delete(Task).where(Task.organization_id == organization_id, Task.assignee_id == user_id))
    await db.execute(
        update(Membership)
        .where(Membership.organization_id == organization_id, Membership.manager_id == user_id)
        .values(manager_id=None)
    )
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.organization_id == organization_id)
        .values(organization_id=None)
    )
    log_audit(db, organization_id, current_member.user, AuditAction.user_delete, obj.name)
    await db.delete(obj)
    await db.commit()
    return {"msg": "Member removed successfully"}
