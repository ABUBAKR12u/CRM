from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select

from app.database.Base import MyDb
from app.model.branches import Branch
from app.model.memberships import Membership, Role
from app.scheme.branches import BranchAdd, BranchResponse, BranchUpdate
from app.utils.checker import check_tenant, normalize_name
from app.utils.security import CurrentMember, require_role

router = APIRouter(tags=["Branches"], prefix="/branches")


async def check_branch_name(db, organization_id: int, name: str, branch_id: int | None = None) -> str:
    name = normalize_name(name)
    query = select(Branch.id).where(Branch.organization_id == organization_id, func.lower(Branch.name) == name.lower())
    if branch_id is not None:
        query = query.where(Branch.id != branch_id)
    if await db.scalar(query) is not None:
        raise HTTPException(409, "nameTaken")
    return name


@router.post("/", response_model=BranchResponse, status_code=status.HTTP_201_CREATED)
async def add_branch(branch: BranchAdd, db: MyDb, current_member=Depends(require_role(Role.admin))):
    organization_id = current_member.organization_id
    obj = Branch(**branch.model_dump(), organization_id=organization_id)
    obj.name = await check_branch_name(db, organization_id, branch.name)
    db.add(obj)
    await db.commit()
    return obj


@router.get("/", response_model=list[BranchResponse])
async def list_branches(db: MyDb, current_member: CurrentMember, name: str | None = None):
    query = select(Branch).where(Branch.organization_id == current_member.organization_id)
    if name:
        query = query.where(Branch.name.ilike(f"%{name}%"))
    result = await db.execute(query.order_by(Branch.name))
    return result.scalars().all()


@router.get("/{branch_id}", response_model=BranchResponse)
async def get_branch(branch_id: int, db: MyDb, current_member: CurrentMember):
    return await check_tenant(db, Branch, branch_id, current_member.organization_id)


@router.put("/{branch_id}", response_model=BranchResponse)
async def update_branch(
    branch_id: int, branch: BranchUpdate, db: MyDb, current_member=Depends(require_role(Role.admin))
):
    obj = await check_tenant(db, Branch, branch_id, current_member.organization_id)
    data = branch.model_dump()
    data["name"] = await check_branch_name(db, obj.organization_id, branch.name, branch_id)
    for field, value in data.items():
        setattr(obj, field, value)
    await db.commit()
    return obj


@router.delete("/{branch_id}")
async def delete_branch(branch_id: int, db: MyDb, current_member=Depends(require_role(Role.admin))):
    obj = await check_tenant(db, Branch, branch_id, current_member.organization_id)
    in_use = await db.scalar(
        select(Membership.id).where(Membership.branch_id == branch_id, Membership.is_active).limit(1)
    )
    if in_use is not None:
        raise HTTPException(409, "inUse")
    await db.delete(obj)
    await db.commit()
    return {"msg": "Branch deleted successfully"}
