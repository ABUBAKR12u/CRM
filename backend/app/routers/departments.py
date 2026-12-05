from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select

from app.database.Base import MyDb
from app.model.departments import Department
from app.model.memberships import Membership, Role
from app.scheme.departments import DepartmentAdd, DepartmentResponse, DepartmentUpdate
from app.utils.checker import check_structure, check_tenant, normalize_name
from app.utils.security import CurrentMember, require_role

router = APIRouter(tags=["Departments"], prefix="/departments")


async def validate_department(db, organization_id: int, data, department_id: int | None = None) -> str:
    await check_structure(db, organization_id, data.branch_id, None)
    name = normalize_name(data.name)
    query = select(Department.id).where(
        Department.organization_id == organization_id, func.lower(Department.name) == name.lower()
    )
    if department_id is not None:
        query = query.where(Department.id != department_id)
    if await db.scalar(query) is not None:
        raise HTTPException(409, "nameTaken")
    return name


@router.post("/", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def add_department(department: DepartmentAdd, db: MyDb, current_member=Depends(require_role(Role.admin))):
    organization_id = current_member.organization_id
    obj = Department(**department.model_dump(), organization_id=organization_id)
    obj.name = await validate_department(db, organization_id, department)
    db.add(obj)
    await db.commit()
    return obj


@router.get("/", response_model=list[DepartmentResponse])
async def list_departments(db: MyDb, current_member: CurrentMember, branch_id: int | None = None):
    query = select(Department).where(Department.organization_id == current_member.organization_id)
    if branch_id is not None:
        query = query.where(Department.branch_id == branch_id)
    result = await db.execute(query.order_by(Department.name))
    return result.scalars().all()


@router.put("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: int, department: DepartmentUpdate, db: MyDb, current_member=Depends(require_role(Role.admin))
):
    obj = await check_tenant(db, Department, department_id, current_member.organization_id)
    data = department.model_dump()
    data["name"] = await validate_department(db, obj.organization_id, department, department_id)
    for field, value in data.items():
        setattr(obj, field, value)
    await db.commit()
    return obj


@router.delete("/{department_id}")
async def delete_department(department_id: int, db: MyDb, current_member=Depends(require_role(Role.admin))):
    obj = await check_tenant(db, Department, department_id, current_member.organization_id)
    in_use = await db.scalar(
        select(Membership.id).where(Membership.department_id == department_id, Membership.is_active).limit(1)
    )
    if in_use is not None:
        raise HTTPException(409, "inUse")
    await db.delete(obj)
    await db.commit()
    return {"msg": "Department deleted successfully"}
