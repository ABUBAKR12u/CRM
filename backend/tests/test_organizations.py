import pytest

from tests.conftest import login

pytestmark = pytest.mark.asyncio
API = "/api/v1"


async def test_member_can_own_several_organizations_and_switch(client, company):
    headers = await login(client, "admin@alfa.uz")
    created = await client.post(f"{API}/organizations/", json={"name": "Alfa"}, headers=headers)
    assert created.status_code == 201 and created.json()["slug"] == "alfa-2"

    me = (await client.get(f"{API}/auth/me", headers=headers)).json()
    assert [org["name"] for org in me["organizations"]] == ["Alfa", "Alfa"]
    assert me["organization"]["id"] == company.alfa

    switched = await client.post(
        f"{API}/auth/switch-organization", json={"organization_id": created.json()["id"]}, headers=headers
    )
    assert switched.status_code == 200 and switched.json()["organization"]["slug"] == "alfa-2"
    members = (await client.get(f"{API}/members/", headers=headers)).json()
    assert members["total"] == 1


async def test_cannot_switch_to_foreign_organization(client, company):
    headers = await login(client, "admin@alfa.uz")
    response = await client.post(
        f"{API}/auth/switch-organization", json={"organization_id": company.beta}, headers=headers
    )
    assert response.status_code == 404


async def test_only_admin_renames_organization(client, company):
    admin = await login(client, "admin@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    assert (
        await client.put(f"{API}/organizations/current", json={"name": "Alfa MCHJ"}, headers=employee)
    ).status_code == 403
    response = await client.put(f"{API}/organizations/current", json={"name": "Alfa  MCHJ"}, headers=admin)
    assert response.status_code == 200 and response.json()["name"] == "Alfa MCHJ"
    current = (await client.get(f"{API}/organizations/current", headers=employee)).json()
    assert current["name"] == "Alfa MCHJ"
