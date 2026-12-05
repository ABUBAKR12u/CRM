from fastapi import HTTPException
from sqlalchemy import select

from app.model.branches import Branch
from app.model.departments import Department
from app.model.memberships import Membership, Role


async def check_ident(db, model, ident):
    obj = await db.get(model, ident)
    if not obj:
        raise HTTPException(404, "notFound")
    return obj


async def check_tenant(db, model, ident, organization_id):
    obj = await db.get(model, ident)
    if not obj or obj.organization_id != organization_id:
        raise HTTPException(404, "notFound")
    return obj


def normalize_name(name: str) -> str:
    for ch in ("‘", "’", "ʻ", "`", "´"):
        name = name.replace(ch, "'")
    return " ".join(name.split())


async def get_member(db, organization_id: int, user_id: int) -> Membership | None:
    return await db.scalar(
        select(Membership).where(Membership.organization_id == organization_id, Membership.user_id == user_id)
    )


async def check_member(db, organization_id: int, user_id: int) -> Membership:
    member = await get_member(db, organization_id, user_id)
    if not member:
        raise HTTPException(404, "notFound")
    return member


async def check_manager(db, organization_id: int, manager_id: int) -> Membership:
    manager = await get_member(db, organization_id, manager_id)
    if not manager or manager.role is not Role.manager or not manager.is_active:
        raise HTTPException(400, "invalidManager")
    return manager


async def check_structure(db, organization_id: int, branch_id: int | None, department_id: int | None) -> None:
    if branch_id is not None:
        branch = await db.get(Branch, branch_id)
        if not branch or branch.organization_id != organization_id:
            raise HTTPException(400, "invalidBranch")
    if department_id is not None:
        department = await db.get(Department, department_id)
        if not department or department.organization_id != organization_id:
            raise HTTPException(400, "invalidDepartment")


async def active_admins(db, organization_id: int) -> int:
    result = await db.execute(
        select(Membership.id).where(
            Membership.organization_id == organization_id,
            Membership.role == Role.admin,
            Membership.is_active,
        )
    )
    return len(result.all())
