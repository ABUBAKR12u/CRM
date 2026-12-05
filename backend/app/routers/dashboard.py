from datetime import date

from fastapi import APIRouter
from sqlalchemy import func, select

from app.database.Base import MyDb
from app.model.memberships import Membership
from app.model.tasks import TaskStatus
from app.scheme.tasks import DashboardStats
from app.utils.permissions import can_manage, visible_tasks
from app.utils.security import CurrentMember

router = APIRouter(tags=["Dashboard"], prefix="/dashboard")


@router.get("/stats", response_model=DashboardStats)
async def get_stats(db: MyDb, current_member: CurrentMember):
    tasks = (await db.execute(visible_tasks(current_member))).scalars().all()
    users = await db.scalar(
        select(func.count(Membership.id)).where(
            Membership.organization_id == current_member.organization_id, Membership.is_active
        )
    )
    today = date.today()
    open_tasks = [task for task in tasks if task.status is not TaskStatus.done]
    mine = [task for task in tasks if task.assignee_id == current_member.user_id]
    return {
        "users": users,
        "team_tasks": len(open_tasks),
        "pending": sum(task.status is TaskStatus.review and can_manage(current_member, task) for task in tasks),
        "late": sum(task.due < today for task in open_tasks),
        "my_tasks": sum(task.status is not TaskStatus.done for task in mine),
        "done": sum(task.status is TaskStatus.done for task in mine),
    }
