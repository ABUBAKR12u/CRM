from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.database.Base import MyDb
from app.model.memberships import Membership, Role
from app.model.tasks import Task, TaskStatus
from app.scheme.members import TeamMemberResponse
from app.utils.security import require_role

router = APIRouter(tags=["Team"], prefix="/team")


@router.get("/", response_model=list[TeamMemberResponse])
async def list_team(db: MyDb, current_member=Depends(require_role(Role.manager))):
    organization_id = current_member.organization_id
    result = await db.execute(
        select(Membership).where(
            Membership.organization_id == organization_id,
            Membership.manager_id == current_member.user_id,
            Membership.is_active,
        )
    )
    team = sorted(result.scalars(), key=lambda member: member.name)
    counts = await db.execute(
        select(Task.assignee_id, Task.status, func.count(Task.id))
        .where(Task.organization_id == organization_id, Task.assignee_id.in_([m.user_id for m in team]))
        .group_by(Task.assignee_id, Task.status)
    )
    stats: dict[int, dict[TaskStatus, int]] = {}
    for assignee_id, task_status, count in counts:
        stats.setdefault(assignee_id, {})[task_status] = count

    rows = []
    for member in team:
        mine = stats.get(member.user_id, {})
        row = TeamMemberResponse.model_validate(member)
        row.open = mine.get(TaskStatus.todo, 0) + mine.get(TaskStatus.in_progress, 0)
        row.review = mine.get(TaskStatus.review, 0)
        row.done = mine.get(TaskStatus.done, 0)
        rows.append(row)
    return rows
