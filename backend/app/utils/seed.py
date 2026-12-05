import asyncio
from datetime import date, timedelta

from sqlalchemy import select

from app.database.connection import SessionLocal, engine
from app.model.branches import Branch
from app.model.departments import Department
from app.model.documents import DocCategory, Document
from app.model.memberships import Membership, Role
from app.model.organizations import Organization
from app.model.tasks import Priority, Task, TaskStatus
from app.model.users import User
from app.utils.security import hash_password

COMPANIES = [
    {
        "name": "AI Ops",
        "slug": "ai-ops",
        "branch": "Bosh ofis",
        "people": [
            ("Aziza Karimova", "admin@aiops.uz", "Admin#2026", Role.admin, "Boshqaruv", None),
            ("Jasur Toshmatov", "manager@aiops.uz", "Manager#2026", Role.manager, "Savdo", None),
            ("Dilnoza Rahimova", "employee@aiops.uz", "Employee#2026", Role.employee, "Savdo", "manager@aiops.uz"),
            ("Bekzod Aliyev", "bekzod@aiops.uz", "Employee#2026", Role.employee, "Savdo", "manager@aiops.uz"),
        ],
        "tasks": [
            ("Mijozlar bazasini yangilash", "employee@aiops.uz", TaskStatus.in_progress, Priority.high, 2),
            ("Oylik savdo hisoboti", "employee@aiops.uz", TaskStatus.review, Priority.medium, 1),
            ("Yangi narxlar ro'yxati", "bekzod@aiops.uz", TaskStatus.todo, Priority.low, 7),
        ],
        "documents": [
            ("Ichki tartib qoidalari", "admin@aiops.uz", DocCategory.policy, True, "Barcha xodimlar uchun"),
            ("Yetkazib beruvchi bilan shartnoma", "manager@aiops.uz", DocCategory.contract, False, ""),
            ("Noyabr savdo hisoboti", "employee@aiops.uz", DocCategory.report, False, "Mijozlar kesimida"),
        ],
    },
    {
        "name": "Beta Savdo",
        "slug": "beta-savdo",
        "branch": "Chilonzor",
        "people": [
            ("Bobur Qodirov", "admin@beta.uz", "Admin#2026", Role.admin, "Boshqaruv", None),
            ("Barno Yusupova", "employee@beta.uz", "Employee#2026", Role.employee, "Ombor", None),
        ],
        "tasks": [("Ombor qoldig'ini sanash", "employee@beta.uz", TaskStatus.todo, Priority.medium, 3)],
        "documents": [("Ombor nizomi", "admin@beta.uz", DocCategory.policy, True, "")],
    },
]


async def seed_company(db, company: dict) -> None:
    if await db.scalar(select(Organization.id).where(Organization.slug == company["slug"])):
        print(f"{company['name']}: allaqachon bor")
        return
    organization = Organization(name=company["name"], slug=company["slug"])
    db.add(organization)
    await db.flush()
    branch = Branch(organization_id=organization.id, name=company["branch"])
    db.add(branch)
    await db.flush()

    users: dict[str, User] = {}
    departments: dict[str, Department] = {}
    for name, email, password, role, dept, manager in company["people"]:
        user = await db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(name=name, email=email, password=await hash_password(password))
            db.add(user)
            await db.flush()
        if dept not in departments:
            departments[dept] = Department(organization_id=organization.id, branch_id=branch.id, name=dept)
            db.add(departments[dept])
            await db.flush()
        users[email] = user
        db.add(
            Membership(
                organization_id=organization.id,
                user_id=user.id,
                role=role,
                branch_id=branch.id,
                department_id=departments[dept].id,
                manager_id=users[manager].id if manager else None,
            )
        )

    creator = users[company["people"][0][1]].id
    for title, email, status, priority, days in company["tasks"]:
        db.add(
            Task(
                organization_id=organization.id,
                title=title,
                assignee_id=users[email].id,
                creator_id=creator,
                status=status,
                priority=priority,
                due=date.today() + timedelta(days=days),
            )
        )
    for title, email, category, shared, description in company["documents"]:
        db.add(
            Document(
                organization_id=organization.id,
                title=title,
                category=category,
                description=description,
                owner_id=users[email].id,
                shared=shared,
            )
        )
    await db.commit()
    print(
        f"{company['name']}: {len(users)} ta foydalanuvchi, {len(company['tasks'])} ta vazifa "
        f"va {len(company['documents'])} ta hujjat qo'shildi"
    )


async def main() -> None:
    async with SessionLocal() as db:
        for company in COMPANIES:
            await seed_company(db, company)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
