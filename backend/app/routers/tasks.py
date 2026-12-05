from fastapi import APIRouter, Depends, HTTPException, status
from fastapi_pagination import Page
from fastapi_pagination.ext.sqlalchemy import apaginate

from app.database.Base import MyDb
from app.model.audit_logs import AuditAction
from app.model.memberships import Membership, Role
from app.model.tasks import Task, TaskStatus
from app.model.users import User
from app.scheme.auth import UserShort
from app.scheme.tasks import TaskAdd, TaskResponse, TaskStatusUpdate, TaskUpdate
from app.utils.audit import log_audit
from app.utils.permissions import allowed_moves, assignable_users, can_manage, visible_tasks
from app.utils.security import CurrentMember, require_role

router = APIRouter(tags=["Tasks"], prefix="/tasks")


def task_response(member: Membership, task: Task) -> dict:
    data = {field: getattr(task, field) for field in TaskResponse.model_fields if field != "can"}
    data["can"] = {"manage": can_manage(member, task), "advance": allowed_moves(member, task)}
    return data


async def check_task(db, member: Membership, task_id: int) -> Task:
    task = await db.scalar(visible_tasks(member).where(Task.id == task_id))
    if not task:
        raise HTTPException(404, "notFound")
    return task


async def check_assignee(db, member: Membership, assignee_id: int) -> None:
    if not await db.scalar(assignable_users(member).where(User.id == assignee_id)):
        raise HTTPException(400, "invalidAssignee")


@router.get("/", response_model=Page[TaskResponse])
async def list_tasks(db: MyDb, current_member: CurrentMember, status: TaskStatus | None = None):
    query = visible_tasks(current_member)
    if status is not None:
        query = query.where(Task.status == status)
    return await apaginate(
        db,
        query.order_by(Task.due, Task.id),
        transformer=lambda tasks: [task_response(current_member, task) for task in tasks],
    )


@router.get("/assignees", response_model=list[UserShort])
async def list_assignees(db: MyDb, current_member: CurrentMember):
    result = await db.execute(assignable_users(current_member).order_by(User.name))
    return result.scalars().all()


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: int, db: MyDb, current_member: CurrentMember):
    return task_response(current_member, await check_task(db, current_member, task_id))


@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def add_task(task: TaskAdd, db: MyDb, current_member=Depends(require_role(Role.admin, Role.manager))):
    await check_assignee(db, current_member, task.assignee_id)
    obj = Task(**task.model_dump(), organization_id=current_member.organization_id, creator_id=current_member.user_id)
    db.add(obj)
    log_audit(db, current_member.organization_id, current_member.user, AuditAction.task_create, obj.title)
    await db.commit()
    await db.refresh(obj, ["assignee", "creator"])
    return task_response(current_member, obj)


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(task_id: int, task: TaskUpdate, db: MyDb, current_member: CurrentMember):
    obj = await check_task(db, current_member, task_id)
    if not can_manage(current_member, obj):
        raise HTTPException(403, "forbidden")
    data = {field: value for field, value in task.model_dump(exclude_unset=True).items() if value is not None}
    if not data:
        raise HTTPException(400, "empty")
    if data.get("assignee_id", obj.assignee_id) != obj.assignee_id:
        await check_assignee(db, current_member, data["assignee_id"])

    for field, value in data.items():
        setattr(obj, field, value)
    log_audit(db, current_member.organization_id, current_member.user, AuditAction.task_update, obj.title)
    await db.commit()
    await db.refresh(obj, ["assignee", "creator"])
    return task_response(current_member, obj)


@router.patch("/{task_id}/status", response_model=TaskResponse)
async def change_task_status(task_id: int, task: TaskStatusUpdate, db: MyDb, current_member: CurrentMember):
    obj = await check_task(db, current_member, task_id)
    if task.status not in allowed_moves(current_member, obj):
        if obj.assignee_id == current_member.user_id and task.status is TaskStatus.done:
            raise HTTPException(403, "forbidden")
        raise HTTPException(409, "invalidTransition")

    returning = obj.status is TaskStatus.review and task.status is TaskStatus.in_progress
    if returning and len(task.note or "") < 3:
        raise HTTPException(400, "noteRequired")
    obj.status = task.status
    obj.note = task.note if returning else None
    log_audit(db, current_member.organization_id, current_member.user, AuditAction.task_update, obj.title)
    await db.commit()
    await db.refresh(obj, ["assignee", "creator"])
    return task_response(current_member, obj)


@router.delete("/{task_id}")
async def delete_task(task_id: int, db: MyDb, current_member: CurrentMember):
    obj = await check_task(db, current_member, task_id)
    if not can_manage(current_member, obj):
        raise HTTPException(403, "forbidden")
    log_audit(db, current_member.organization_id, current_member.user, AuditAction.task_delete, obj.title)
    await db.delete(obj)
    await db.commit()
    return {"msg": "Task deleted successfully"}
