from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.database.Base import utcnow
from app.model.password_resets import PasswordReset
from app.model.users import User
from tests.conftest import PASSWORD, login, make_user, tokens

pytestmark = pytest.mark.asyncio
API = "/api/v1"
NEW_PASSWORD = "Yangi#Parol9"


async def test_register_creates_organization_and_admin(client):
    data = {"name": "Nodir Egasi", "email": "Owner@Firma.uz", "password": PASSWORD, "organization_name": "Firma"}
    response = await client.post(f"{API}/auth/register", json=data)
    assert response.status_code == 201, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    me = (await client.get(f"{API}/auth/me", headers=headers)).json()
    assert me["user"]["email"] == "owner@firma.uz"
    assert me["organization"]["name"] == "Firma" and me["organization"]["role"] == "admin"

    assert (await client.post(f"{API}/auth/register", json=data)).status_code == 409
    weak = {**data, "email": "new@firma.uz", "password": "weakpass"}
    assert (await client.post(f"{API}/auth/register", json=weak)).status_code == 422


async def test_login_returns_access_and_refresh_tokens(client, company):
    body = await tokens(client, "ADMIN@alfa.uz ")
    assert body["token_type"] == "bearer" and body["access_token"] and body["refresh_token"]
    assert body["expires_in"] == 15 * 60

    wrong = await client.post(f"{API}/auth/login", data={"username": "admin@alfa.uz", "password": "xato"})
    assert wrong.status_code == 401 and wrong.json()["detail"] == "invalidCredentials"
    unknown = await client.post(f"{API}/auth/login", data={"username": "yoq@alfa.uz", "password": PASSWORD})
    assert unknown.status_code == 401 and unknown.json()["detail"] == "invalidCredentials"


async def test_blocked_user_cannot_login_and_loses_session(client, db, company):
    headers = await login(client, "employee@alfa.uz")
    await db.execute(update(User).where(User.id == company.employee).values(is_active=False))
    await db.commit()
    assert (await client.get(f"{API}/auth/me", headers=headers)).status_code == 401
    response = await client.post(f"{API}/auth/login", data={"username": "employee@alfa.uz", "password": PASSWORD})
    assert response.status_code == 403 and response.json()["detail"] == "blocked"


async def test_failed_logins_are_limited_per_account(client, company):
    for _ in range(5):
        response = await client.post(f"{API}/auth/login", data={"username": "admin@alfa.uz", "password": "xato"})
        assert response.status_code == 401
    blocked = await client.post(f"{API}/auth/login", data={"username": "admin@alfa.uz", "password": PASSWORD})
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0
    assert (
        await client.post(f"{API}/auth/login", data={"username": "manager@alfa.uz", "password": PASSWORD})
    ).is_success


async def test_logout_revokes_tokens_immediately(client, company):
    pair = await tokens(client, "admin@alfa.uz")
    headers = {"Authorization": f"Bearer {pair['access_token']}"}
    assert (await client.get(f"{API}/auth/me", headers=headers)).status_code == 200

    assert (await client.post(f"{API}/auth/logout", headers=headers)).status_code == 200
    assert (await client.get(f"{API}/auth/me", headers=headers)).status_code == 401
    refresh = await client.post(f"{API}/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refresh.status_code == 401


async def test_refresh_rotates_and_detects_reuse(client, company):
    first = await tokens(client, "admin@alfa.uz")
    second = (await client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]})).json()
    assert second["refresh_token"] != first["refresh_token"]
    new_headers = {"Authorization": f"Bearer {second['access_token']}"}
    assert (await client.get(f"{API}/auth/me", headers=new_headers)).status_code == 200

    reused = await client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert reused.status_code == 401 and reused.json()["detail"] == "tokenReused"
    assert (await client.get(f"{API}/auth/me", headers=new_headers)).status_code == 401
    late = await client.post(f"{API}/auth/refresh", json={"refresh_token": second["refresh_token"]})
    assert late.status_code == 401


async def test_token_types_are_not_interchangeable(client, company):
    pair = await tokens(client, "admin@alfa.uz")
    as_refresh = await client.post(f"{API}/auth/refresh", json={"refresh_token": pair["access_token"]})
    assert as_refresh.status_code == 401
    as_access = {"Authorization": f"Bearer {pair['refresh_token']}"}
    assert (await client.get(f"{API}/auth/me", headers=as_access)).status_code == 401
    assert (await client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"})).status_code == 401
    assert (await client.get(f"{API}/auth/me")).status_code == 401


async def test_logout_all_and_session_management(client, company):
    laptop = await login(client, "admin@alfa.uz")
    phone = await login(client, "admin@alfa.uz")
    sessions = (await client.get(f"{API}/auth/sessions", headers=laptop)).json()
    assert len(sessions) == 2 and sum(row["current"] for row in sessions) == 1

    other_id = next(row["id"] for row in sessions if not row["current"])
    assert (await client.delete(f"{API}/auth/sessions/{other_id}", headers=laptop)).status_code == 200
    assert (await client.get(f"{API}/auth/me", headers=phone)).status_code == 401
    assert (await client.get(f"{API}/auth/me", headers=laptop)).status_code == 200

    stranger = await login(client, "manager@alfa.uz")
    current_id = (await client.get(f"{API}/auth/sessions", headers=laptop)).json()[0]["id"]
    assert (await client.delete(f"{API}/auth/sessions/{current_id}", headers=stranger)).status_code == 404

    phone = await login(client, "admin@alfa.uz")
    assert (await client.post(f"{API}/auth/logout-all", headers=laptop)).status_code == 200
    assert (await client.get(f"{API}/auth/me", headers=laptop)).status_code == 401
    assert (await client.get(f"{API}/auth/me", headers=phone)).status_code == 401
    assert (await client.get(f"{API}/auth/me", headers=stranger)).status_code == 200


async def test_forgot_and_reset_password(client, db, company):
    old = await login(client, "employee@alfa.uz")
    unknown = (await client.post(f"{API}/auth/forgot-password", json={"email": "yoq@alfa.uz"})).json()
    assert "reset_token" not in unknown or unknown["reset_token"] is None

    first = (await client.post(f"{API}/auth/forgot-password", json={"email": "employee@alfa.uz"})).json()["reset_token"]
    token = (await client.post(f"{API}/auth/forgot-password", json={"email": "employee@alfa.uz"})).json()["reset_token"]
    reset = {"token": token, "password": NEW_PASSWORD, "confirm": NEW_PASSWORD}

    assert (await client.post(f"{API}/auth/reset-password", json={**reset, "confirm": "Boshqa#123"})).status_code == 422
    assert (await client.post(f"{API}/auth/reset-password", json={**reset, "token": first})).status_code == 400
    assert (await client.post(f"{API}/auth/reset-password", json=reset)).status_code == 200

    assert (await client.get(f"{API}/auth/me", headers=old)).status_code == 401
    assert (await client.post(f"{API}/auth/reset-password", json=reset)).status_code == 400
    await login(client, "employee@alfa.uz", NEW_PASSWORD)


async def test_expired_reset_token_is_rejected(client, db, company):
    token = (await client.post(f"{API}/auth/forgot-password", json={"email": "admin@alfa.uz"})).json()["reset_token"]
    await db.execute(update(PasswordReset).values(expires_at=utcnow() - timedelta(minutes=1)))
    await db.commit()
    response = await client.post(
        f"{API}/auth/reset-password", json={"token": token, "password": NEW_PASSWORD, "confirm": NEW_PASSWORD}
    )
    assert response.status_code == 400 and response.json()["detail"] == "invalidToken"
    stored = await db.scalar(select(PasswordReset.token_hash))
    assert stored != token and len(stored) == 64


async def test_change_password_keeps_current_session_only(client, company):
    current = await login(client, "manager@alfa.uz")
    other = await login(client, "manager@alfa.uz")
    wrong = {"current": "xato", "password": NEW_PASSWORD, "confirm": NEW_PASSWORD}
    response = await client.post(f"{API}/profile/password", json=wrong, headers=current)
    assert response.status_code == 400 and response.json()["detail"] == "wrongPassword"

    data = {"current": PASSWORD, "password": NEW_PASSWORD, "confirm": NEW_PASSWORD}
    assert (await client.post(f"{API}/profile/password", json=data, headers=current)).status_code == 200
    assert (await client.get(f"{API}/auth/me", headers=current)).status_code == 200
    assert (await client.get(f"{API}/auth/me", headers=other)).status_code == 401
    await login(client, "manager@alfa.uz", NEW_PASSWORD)


async def test_update_profile_name(client, company):
    headers = await login(client, "employee@alfa.uz")
    response = await client.patch(f"{API}/profile/", json={"name": "  Elyor   Yangi "}, headers=headers)
    assert response.status_code == 200 and response.json()["name"] == "Elyor Yangi"
    assert (await client.patch(f"{API}/profile/", json={"name": "E"}, headers=headers)).status_code == 422


async def test_user_without_organization_can_create_one(client, db):
    await make_user(db, "solo@mail.uz")
    await db.commit()
    headers = await login(client, "solo@mail.uz")
    me = (await client.get(f"{API}/auth/me", headers=headers)).json()
    assert me["organization"] is None and me["organizations"] == []
    response = await client.get(f"{API}/organizations/current", headers=headers)
    assert response.status_code == 403 and response.json()["detail"] == "noOrganization"

    assert (
        await client.post(f"{API}/organizations/", json={"name": "Yangi Firma"}, headers=headers)
    ).status_code == 201
    current = (await client.get(f"{API}/organizations/current", headers=headers)).json()
    assert current["name"] == "Yangi Firma" and current["slug"] == "yangi-firma"
