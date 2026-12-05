from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.database.Base import Base
from app.database.connection import get_db
from app.main import app
from app.model.memberships import Membership, Role
from app.model.organizations import Organization
from app.model.users import User
from app.utils.config import settings
from app.utils.rate_limiting import limiter_by_ip_address
from app.utils.security import pwd_context

PASSWORD = "Parol#2026"
PASSWORD_HASH = pwd_context.hash(PASSWORD)
TEST_URL = settings.database_url("mysql+pymysql", settings.TEST_DB_NAME)


@pytest.fixture(scope="session")
def database():
    server = create_engine(TEST_URL.set(database=""), poolclass=NullPool)
    with server.begin() as conn:
        conn.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{TEST_URL.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        )
    server.dispose()
    engine = create_engine(TEST_URL, poolclass=NullPool)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest_asyncio.fixture
async def session_maker(database):
    engine = create_async_engine(settings.database_url(name=settings.TEST_DB_NAME), poolclass=NullPool)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()
    with database.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for table in Base.metadata.sorted_tables:
            conn.execute(text(f"TRUNCATE TABLE `{table.name}`"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


@pytest_asyncio.fixture
async def db(session_maker):
    async with session_maker() as session:
        yield session


def make_client(session_maker, ip: str = "127.0.0.1") -> AsyncClient:
    async def override_get_db():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return AsyncClient(transport=ASGITransport(app=app, client=(ip, 50000)), base_url="http://test")


@pytest_asyncio.fixture
async def client(session_maker):
    limiter_by_ip_address.reset()
    async with make_client(session_maker) as ac:
        yield ac
    app.dependency_overrides.clear()


async def make_user(db, email: str, name: str | None = None, is_active: bool = True) -> User:
    user = User(name=name or email.split("@")[0].title(), email=email, password=PASSWORD_HASH, is_active=is_active)
    db.add(user)
    await db.flush()
    return user


async def make_org(db, name: str) -> Organization:
    organization = Organization(name=name, slug=name.lower())
    db.add(organization)
    await db.flush()
    return organization


async def add_member(db, organization, user, role: Role, manager=None, is_active: bool = True) -> Membership:
    member = Membership(
        organization_id=organization.id,
        user_id=user.id,
        role=role,
        manager_id=manager.id if manager else None,
        is_active=is_active,
    )
    db.add(member)
    await db.flush()
    return member


async def tokens(client, email: str, password: str = PASSWORD) -> dict:
    response = await client.post("/api/v1/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


async def login(client, email: str, password: str = PASSWORD) -> dict:
    return {"Authorization": f"Bearer {(await tokens(client, email, password))['access_token']}"}


@pytest_asyncio.fixture
async def company(db):
    alfa = await make_org(db, "Alfa")
    beta = await make_org(db, "Beta")
    admin = await make_user(db, "admin@alfa.uz", "Ali Admin")
    manager = await make_user(db, "manager@alfa.uz", "Malika Rahbar")
    employee = await make_user(db, "employee@alfa.uz", "Elyor Xodim")
    other = await make_user(db, "other@alfa.uz", "Olim Boshqa")
    admin_b = await make_user(db, "admin@beta.uz", "Bobur Admin")
    employee_b = await make_user(db, "employee@beta.uz", "Barno Xodim")
    await add_member(db, alfa, admin, Role.admin)
    await add_member(db, alfa, manager, Role.manager)
    await add_member(db, alfa, employee, Role.employee, manager=manager)
    await add_member(db, alfa, other, Role.employee)
    await add_member(db, beta, admin_b, Role.admin)
    await add_member(db, beta, employee_b, Role.employee)
    await db.commit()
    return SimpleNamespace(
        alfa=alfa.id,
        beta=beta.id,
        admin=admin.id,
        manager=manager.id,
        employee=employee.id,
        other=other.id,
        admin_b=admin_b.id,
        employee_b=employee_b.id,
    )
