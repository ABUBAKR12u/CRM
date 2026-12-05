from sqlalchemy import false, or_, select

from app.model.memberships import Membership, Role
from app.model.tasks import Task, TaskStatus
from app.model.users import User

EMPLOYEE_MOVES = {
    TaskStatus.todo: [TaskStatus.in_progress],
    TaskStatus.in_progress: [TaskStatus.todo, TaskStatus.review],
}
REVIEWER_MOVES = {
    TaskStatus.review: [TaskStatus.done, TaskStatus.in_progress],
}


def team_ids(member: Membership):
    return select(Membership.user_id).where(
        Membership.organization_id == member.organization_id, Membership.manager_id == member.user_id
    )


def visible_tasks(member: Membership):
    query = select(Task).where(Task.organization_id == member.organization_id)
    if member.role is Role.admin:
        return query
    if member.role is Role.manager:
        return query.where(
            or_(
                Task.assignee_id == member.user_id,
                Task.creator_id == member.user_id,
                Task.assignee_id.in_(team_ids(member)),
            )
        )
    return query.where(Task.assignee_id == member.user_id)


def assignable_users(member: Membership):
    query = (
        select(User)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.organization_id == member.organization_id, Membership.is_active, User.is_active)
    )
    if member.role is Role.admin:
        return query.where(Membership.role != Role.admin)
    if member.role is Role.manager:
        return query.where(Membership.manager_id == member.user_id)
    return query.where(false())


def can_manage(member: Membership, task: Task) -> bool:
    return task.assignee_id != member.user_id and member.role in (Role.admin, Role.manager)


def allowed_moves(member: Membership, task: Task) -> list[TaskStatus]:
    if task.assignee_id == member.user_id:
        return EMPLOYEE_MOVES.get(task.status, [])
    if can_manage(member, task):
        return REVIEWER_MOVES.get(task.status, [])
    return []
