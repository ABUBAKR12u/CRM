from datetime import timedelta

import pytest
from sqlalchemy import update

from app.database.Base import utcnow
from app.model.invitations import Invitation
from tests.conftest import PASSWORD, login

pytestmark = pytest.mark.asyncio
API = "/api/v1"
NEW_PASSWORD = "Yangi#Xodim1"


async def invite(client, headers, **data):
    response = await client.post(f"{API}/invitations/", json={"email": "new@alfa.uz", **data}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_new_user_accepts_invitation(client, company):
    admin = await login(client, "admin@alfa.uz")
    invitation = await invite(client, admin, email="New@Alfa.uz", role="employee", manager_id=company.manager)
    assert invitation["email"] == "new@alfa.uz" and invitation["token"]

    preview = (await client.get(f"{API}/invitations/preview", params={"token": invitation["token"]})).json()
    assert preview == {"organization_name": "Alfa", "email": "new@alfa.uz", "role": "employee", "user_exists": False}
    assert len((await client.get(f"{API}/invitations/", headers=admin)).json()) == 1

    accept = {"token": invitation["token"], "name": "Nigora Yangi", "password": NEW_PASSWORD}
    accepted = await client.post(f"{API}/invitations/accept", json=accept)
    assert accepted.status_code == 200
    headers = {"Authorization": f"Bearer {accepted.json()['access_token']}"}
    me = (await client.get(f"{API}/auth/me", headers=headers)).json()
    assert me["organization"]["id"] == company.alfa and me["organization"]["role"] == "employee"

    team = (await client.get(f"{API}/team/", headers=await login(client, "manager@alfa.uz"))).json()
    assert "Nigora Yangi" in [row["name"] for row in team]
    assert (await client.get(f"{API}/invitations/", headers=admin)).json() == []
    assert (await client.post(f"{API}/invitations/accept", json=accept)).status_code == 400


async def test_new_user_needs_name_and_strong_password(client, company):
    admin = await login(client, "admin@alfa.uz")
    token = (await invite(client, admin))["token"]
    no_name = await client.post(f"{API}/invitations/accept", json={"token": token, "password": NEW_PASSWORD})
    assert no_name.status_code == 400 and no_name.json()["detail"] == "nameRequired"
    weak = await client.post(f"{API}/invitations/accept", json={"token": token, "name": "Ism", "password": "weakpass1"})
    assert weak.status_code == 400 and weak.json()["detail"] == "passwordWeak"


async def test_existing_user_joins_second_organization(client, company):
    admin = await login(client, "admin@alfa.uz")
    token = (await invite(client, admin, email="admin@beta.uz", role="manager"))["token"]
    preview = (await client.get(f"{API}/invitations/preview", params={"token": token})).json()
    assert preview["user_exists"] is True

    wrong = await client.post(f"{API}/invitations/accept", json={"token": token, "password": "xato"})
    assert wrong.status_code == 400 and wrong.json()["detail"] == "wrongPassword"
    accepted = await client.post(f"{API}/invitations/accept", json={"token": token, "password": PASSWORD})
    assert accepted.status_code == 200

    headers = {"Authorization": f"Bearer {accepted.json()['access_token']}"}
    me = (await client.get(f"{API}/auth/me", headers=headers)).json()
    assert {org["name"]: org["role"] for org in me["organizations"]} == {"Alfa": "manager", "Beta": "admin"}
    assert me["organization"]["id"] == company.alfa


async def test_invitation_rules(client, company):
    admin = await login(client, "admin@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    manager = await login(client, "manager@alfa.uz")

    assert (await client.post(f"{API}/invitations/", json={"email": "x@alfa.uz"}, headers=manager)).status_code == 403
    member = await client.post(f"{API}/invitations/", json={"email": "employee@alfa.uz"}, headers=admin)
    assert member.status_code == 409 and member.json()["detail"] == "alreadyMember"
    foreign_manager = await client.post(
        f"{API}/invitations/", json={"email": "x@alfa.uz", "manager_id": company.admin_b}, headers=admin
    )
    assert foreign_manager.status_code == 400 and foreign_manager.json()["detail"] == "invalidManager"
    foreign_branch = (await client.post(f"{API}/branches/", json={"name": "Beta"}, headers=admin_b)).json()["id"]
    bad_branch = await client.post(
        f"{API}/invitations/", json={"email": "x@alfa.uz", "branch_id": foreign_branch}, headers=admin
    )
    assert bad_branch.status_code == 400 and bad_branch.json()["detail"] == "invalidBranch"


async def test_revoked_reissued_and_expired_invitations(client, db, company):
    admin = await login(client, "admin@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    first = await invite(client, admin)
    second = await invite(client, admin)
    old = await client.get(f"{API}/invitations/preview", params={"token": first["token"]})
    assert old.status_code == 400 and old.json()["detail"] == "invalidToken"

    assert (await client.delete(f"{API}/invitations/{second['id']}", headers=admin_b)).status_code == 404
    assert (await client.delete(f"{API}/invitations/{second['id']}", headers=admin)).status_code == 200
    accept = {"token": second["token"], "name": "Ism Familiya", "password": NEW_PASSWORD}
    assert (await client.post(f"{API}/invitations/accept", json=accept)).status_code == 400

    third = await invite(client, admin)
    await db.execute(update(Invitation).values(expires_at=utcnow() - timedelta(seconds=1)))
    await db.commit()
    assert (await client.post(f"{API}/invitations/accept", json={**accept, "token": third["token"]})).status_code == 400
