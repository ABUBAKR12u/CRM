from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.database.Base import MyDb, utcnow
from app.model.memberships import Membership, Role
from app.model.tasks import Task, TaskStatus
from app.model.user_sessions import UserSession
from app.scheme.tasks import Analytics, DashboardStats
from app.utils.permissions import can_manage, visible_tasks
from app.utils.security import CurrentMember, require_role

router = APIRouter(tags=["Dashboard"], prefix="/dashboard")


def percent(part: int, whole: int) -> int:
    return round(part * 100 / whole) if whole else 0


@router.get("/stats", response_model=DashboardStats)
async def get_stats(db: MyDb, current_member: CurrentMember):
    tasks = (await db.execute(visible_tasks(current_member))).scalars().all()
    users = await db.scalar(
        select(func.count(Membership.id)).where(
            Membership.organization_id == current_member.organization_id, Membership.is_active
        )
    )
    now = utcnow()
    sessions = await db.scalar(
        select(func.count(UserSession.id)).where(
            UserSession.organization_id == current_member.organization_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )
    today = date.today()
    open_tasks = [task for task in tasks if task.status is not TaskStatus.done]
    mine = [task for task in tasks if task.assignee_id == current_member.user_id]
    mine_done = [task for task in mine if task.status is TaskStatus.done]
    return {
        "users": users,
        "team_tasks": len(open_tasks),
        "pending": sum(task.status is TaskStatus.review and can_manage(current_member, task) for task in tasks),
        "late": sum(task.due < today for task in open_tasks),
        "my_tasks": len(mine) - len(mine_done),
        "done": len(mine_done),
        "done_week": sum(task.updated_at >= now - timedelta(days=7) for task in mine_done),
        "sessions": sessions,
        "team_rate": percent(len(tasks) - len(open_tasks), len(tasks)),
        "my_rate": percent(len(mine_done), len(mine)),
    }


@router.get("/analytics", response_model=Analytics)
async def get_analytics(db: MyDb, current_member=Depends(require_role(Role.admin, Role.manager))):
    organization_id = current_member.organization_id
    tasks = (await db.execute(select(Task).where(Task.organization_id == organization_id))).scalars().all()
    members = {
        member.user_id: member
        for member in (await db.execute(select(Membership).where(Membership.organization_id == organization_id)))
        .scalars()
        .all()
    }
    today = date.today()
    done = sum(task.status is TaskStatus.done for task in tasks)
    late = sum(task.status is not TaskStatus.done and task.due < today for task in tasks)

    departments: dict[str, dict[str, int]] = {}
    people: dict[int, dict] = {}
    for task in tasks:
        member = members.get(task.assignee_id)
        finished = task.status is TaskStatus.done
        dept = departments.setdefault((member.dept if member else "") or "-", {"open": 0, "done": 0})
        dept["done" if finished else "open"] += 1
        if member and member.is_active:
            row = people.setdefault(
                member.user_id, {"id": member.user_id, "name": member.name, "open": 0, "done": 0, "late": 0}
            )
            row["done" if finished else "open"] += 1
            row["late"] += not finished and task.due < today

    return {
        "totals": {
            "tasks": len(tasks),
            "done": done,
            "open": len(tasks) - done,
            "late": late,
            "rate": percent(done, len(tasks)),
        },
        "by_status": [
            {"status": task_status, "count": sum(task.status is task_status for task in tasks)}
            for task_status in TaskStatus
        ],
        "by_dept": sorted(
            ({"dept": name, **counts} for name, counts in departments.items()),
            key=lambda row: -(row["open"] + row["done"]),
        ),
        "by_person": sorted(people.values(), key=lambda row: (-row["open"], row["name"])),
    }
