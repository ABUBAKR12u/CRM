import re

from fastapi import APIRouter, Depends, status
from sqlalchemy import select

from app.database.Base import MyDb
from app.model.audit_logs import AuditAction
from app.model.memberships import Membership, Role
from app.model.organizations import Organization
from app.scheme.auth import MyOrganization
from app.scheme.organizations import OrganizationAdd, OrganizationResponse, OrganizationUpdate
from app.utils.audit import log_audit
from app.utils.checker import normalize_name
from app.utils.security import CurrentMember, CurrentSession, require_role

router = APIRouter(tags=["Organizations"], prefix="/organizations")


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "org"


async def unique_slug(db, name: str) -> str:
    base = slugify(name)
    slug, number = base, 2
    while await db.scalar(select(Organization.id).where(Organization.slug == slug)):
        slug, number = f"{base}-{number}", number + 1
    return slug


async def create_organization(db, user, name: str) -> Organization:
    name = normalize_name(name)
    organization = Organization(name=name, slug=await unique_slug(db, name))
    db.add(organization)
    await db.flush()
    db.add(Membership(organization_id=organization.id, user_id=user.id, role=Role.admin))
    await db.flush()
    return organization


async def my_organizations(db, user_id: int) -> list[dict]:
    result = await db.execute(
        select(Membership)
        .join(Organization)
        .where(Membership.user_id == user_id, Membership.is_active, Organization.is_active)
        .order_by(Membership.id)
    )
    return [
        {"id": m.organization.id, "name": m.organization.name, "slug": m.organization.slug, "role": m.role}
        for m in result.scalars()
    ]


@router.post("/", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
async def add_organization(data: OrganizationAdd, db: MyDb, session: CurrentSession):
    organization = await create_organization(db, session.user, data.name)
    if session.organization_id is None:
        session.organization_id = organization.id
    await db.commit()
    return organization


@router.get("/", response_model=list[MyOrganization])
async def list_organizations(db: MyDb, session: CurrentSession):
    return await my_organizations(db, session.user_id)


@router.get("/current", response_model=OrganizationResponse)
async def get_current_organization(current_member: CurrentMember):
    return current_member.organization


@router.put("/current", response_model=OrganizationResponse)
async def update_current_organization(
    data: OrganizationUpdate, db: MyDb, current_member=Depends(require_role(Role.admin))
):
    organization = current_member.organization
    organization.name = normalize_name(data.name)
    for field in ("ai_enabled", "email_notifications"):
        if getattr(data, field) is not None:
            setattr(organization, field, getattr(data, field))
    log_audit(db, organization.id, current_member.user, AuditAction.settings_update, organization.name)
    await db.commit()
    return current_member.organization
