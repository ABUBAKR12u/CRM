import pytest

from tests.conftest import login

pytestmark = pytest.mark.asyncio
API = "/api/v1"


async def test_branch_crud(client, company):
    admin = await login(client, "admin@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    data = {"name": "Bosh ofis", "address": "Toshkent"}
    assert (await client.post(f"{API}/branches/", json=data, headers=employee)).status_code == 403

    created = await client.post(f"{API}/branches/", json=data, headers=admin)
    assert created.status_code == 201
    branch_id = created.json()["id"]
    assert (await client.post(f"{API}/branches/", json={"name": "bosh  OFIS"}, headers=admin)).status_code == 409

    listed = (await client.get(f"{API}/branches/", headers=employee)).json()
    assert [row["name"] for row in listed] == ["Bosh ofis"]

    update = {"name": "Markaziy ofis", "address": "Toshkent", "is_active": False}
    updated = await client.put(f"{API}/branches/{branch_id}", json=update, headers=admin)
    assert updated.status_code == 200 and updated.json() == {**updated.json(), **update}
    assert (await client.delete(f"{API}/branches/{branch_id}", headers=admin)).status_code == 200
    assert (await client.get(f"{API}/branches/{branch_id}", headers=admin)).status_code == 404


async def test_branch_in_use_cannot_be_deleted(client, company):
    admin = await login(client, "admin@alfa.uz")
    branch_id = (await client.post(f"{API}/branches/", json={"name": "Filial"}, headers=admin)).json()["id"]
    await client.patch(f"{API}/members/{company.employee}", json={"branch_id": branch_id}, headers=admin)
    response = await client.delete(f"{API}/branches/{branch_id}", headers=admin)
    assert response.status_code == 409 and response.json()["detail"] == "inUse"


async def test_department_crud_and_branch_check(client, company):
    admin = await login(client, "admin@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    branch_id = (await client.post(f"{API}/branches/", json={"name": "Ofis"}, headers=admin)).json()["id"]
    foreign_branch = (await client.post(f"{API}/branches/", json={"name": "Ofis"}, headers=admin_b)).json()["id"]

    bad = await client.post(f"{API}/departments/", json={"name": "Savdo", "branch_id": foreign_branch}, headers=admin)
    assert bad.status_code == 400 and bad.json()["detail"] == "invalidBranch"

    created = await client.post(f"{API}/departments/", json={"name": "Savdo", "branch_id": branch_id}, headers=admin)
    assert created.status_code == 201
    department_id = created.json()["id"]
    assert (await client.post(f"{API}/departments/", json={"name": "SAVDO"}, headers=admin)).status_code == 409
    assert (await client.get(f"{API}/departments/", params={"branch_id": branch_id}, headers=admin)).json()[0][
        "name"
    ] == "Savdo"

    renamed = await client.put(f"{API}/departments/{department_id}", json={"name": "Sotuv"}, headers=admin)
    assert renamed.status_code == 200 and renamed.json()["branch_id"] is None

    await client.patch(f"{API}/members/{company.employee}", json={"department_id": department_id}, headers=admin)
    members = (await client.get(f"{API}/members/", params={"search": "Elyor"}, headers=admin)).json()["items"]
    assert members[0]["dept"] == "Sotuv"
    assert (await client.delete(f"{API}/departments/{department_id}", headers=admin)).status_code == 409


async def test_structure_of_other_organization_is_hidden(client, company):
    admin = await login(client, "admin@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    branch_id = (await client.post(f"{API}/branches/", json={"name": "Beta ofis"}, headers=admin_b)).json()["id"]
    department_id = (await client.post(f"{API}/departments/", json={"name": "Beta IT"}, headers=admin_b)).json()["id"]

    assert (await client.get(f"{API}/branches/", headers=admin)).json() == []
    assert (await client.get(f"{API}/departments/", headers=admin)).json() == []
    assert (await client.get(f"{API}/branches/{branch_id}", headers=admin)).status_code == 404
    update = {"name": "Buzildi", "address": "", "is_active": True}
    assert (await client.put(f"{API}/branches/{branch_id}", json=update, headers=admin)).status_code == 404
    assert (await client.delete(f"{API}/branches/{branch_id}", headers=admin)).status_code == 404
    assert (
        await client.put(f"{API}/departments/{department_id}", json={"name": "X1"}, headers=admin)
    ).status_code == 404
    assert (await client.delete(f"{API}/departments/{department_id}", headers=admin)).status_code == 404

    assert (await client.post(f"{API}/branches/", json={"name": "Beta ofis"}, headers=admin)).status_code == 201
