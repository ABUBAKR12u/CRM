import pytest

from tests.conftest import login

pytestmark = pytest.mark.asyncio
API = "/api/v1"


async def test_only_admin_lists_members_of_own_organization(client, company):
    admin = await login(client, "admin@alfa.uz")
    assert (await client.get(f"{API}/members/", headers=await login(client, "manager@alfa.uz"))).status_code == 403

    page = (await client.get(f"{API}/members/", headers=admin)).json()
    assert page["total"] == 4
    assert {row["email"] for row in page["items"]} == {
        "admin@alfa.uz",
        "manager@alfa.uz",
        "employee@alfa.uz",
        "other@alfa.uz",
    }
    employee = next(row for row in page["items"] if row["email"] == "employee@alfa.uz")
    assert employee["id"] == company.employee and employee["manager_id"] == company.manager
    managers = (await client.get(f"{API}/members/managers", headers=admin)).json()
    assert [row["id"] for row in managers] == [company.manager]
    assert (await client.get(f"{API}/members/", params={"role": "employee"}, headers=admin)).json()["total"] == 2
    assert (await client.get(f"{API}/members/{company.employee_b}", headers=admin)).status_code == 404


async def test_update_member_rules(client, company):
    admin = await login(client, "admin@alfa.uz")
    url = f"{API}/members/{{}}"

    assert (await client.patch(url.format(company.other), json={}, headers=admin)).status_code == 400
    self_demote = await client.patch(url.format(company.admin), json={"role": "employee"}, headers=admin)
    assert self_demote.status_code == 409 and self_demote.json()["detail"] == "selfAction"
    self_block = await client.patch(url.format(company.admin), json={"is_active": False}, headers=admin)
    assert self_block.status_code == 409

    for manager_id in (company.other, company.admin_b):
        bad = await client.patch(url.format(company.other), json={"manager_id": manager_id}, headers=admin)
        assert bad.status_code == 400 and bad.json()["detail"] == "invalidManager"

    ok = await client.patch(url.format(company.other), json={"manager_id": company.manager}, headers=admin)
    assert ok.status_code == 200 and ok.json()["manager_id"] == company.manager

    demoted = await client.patch(url.format(company.manager), json={"role": "employee"}, headers=admin)
    assert demoted.status_code == 200 and demoted.json()["manager_id"] is None
    team = (await client.get(f"{API}/members/", params={"role": "employee"}, headers=admin)).json()["items"]
    assert all(row["manager_id"] is None for row in team)
    promoted = await client.patch(url.format(company.other), json={"role": "admin", "manager_id": 1}, headers=admin)
    assert promoted.json()["role"] == "admin" and promoted.json()["manager_id"] is None

    assert (
        await client.patch(url.format(company.employee_b), json={"role": "admin"}, headers=admin)
    ).status_code == 404


async def test_blocked_member_loses_access_to_organization(client, company):
    admin = await login(client, "admin@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    assert (await client.get(f"{API}/tasks/", headers=employee)).status_code == 200
    await client.patch(f"{API}/members/{company.employee}", json={"is_active": False}, headers=admin)
    assert (await client.get(f"{API}/tasks/", headers=employee)).status_code == 403
    me = (await client.get(f"{API}/auth/me", headers=employee)).json()
    assert me["organizations"] == []


async def test_delete_member(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    task = {"title": "Hisobot", "assignee_id": company.employee, "priority": "low", "due": "2030-01-01"}
    task_id = (await client.post(f"{API}/tasks/", json=task, headers=manager)).json()["id"]

    assert (await client.delete(f"{API}/members/{company.admin}", headers=admin)).status_code == 409
    assert (await client.delete(f"{API}/members/{company.employee_b}", headers=admin)).status_code == 404
    busy = await client.delete(f"{API}/members/{company.employee}", headers=admin)
    assert busy.status_code == 409 and busy.json()["detail"] == "hasOpenTasks"

    for status in ("in_progress", "review"):
        await client.patch(f"{API}/tasks/{task_id}/status", json={"status": status}, headers=employee)
    await client.patch(f"{API}/tasks/{task_id}/status", json={"status": "done"}, headers=manager)

    assert (await client.delete(f"{API}/members/{company.employee}", headers=admin)).status_code == 200
    assert (await client.get(f"{API}/members/", headers=admin)).json()["total"] == 3
    assert (await client.get(f"{API}/tasks/", headers=employee)).status_code == 403
    me = (await client.get(f"{API}/auth/me", headers=employee)).json()
    assert me["organization"] is None


async def test_me_contains_membership_details(client, company):
    admin = await login(client, "admin@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    department_id = (await client.post(f"{API}/departments/", json={"name": "Savdo"}, headers=admin)).json()["id"]
    await client.patch(f"{API}/members/{company.employee}", json={"department_id": department_id}, headers=admin)

    me = (await client.get(f"{API}/auth/me", headers=employee)).json()
    assert me["organization"]["role"] == "employee"
    assert me["membership"] == {
        "branch_id": None,
        "department_id": department_id,
        "dept": "Savdo",
        "manager_id": company.manager,
        "manager_name": "Malika Rahbar",
    }
    await client.patch(f"{API}/members/{company.employee}", json={"is_active": False}, headers=admin)
    blocked = (await client.get(f"{API}/auth/me", headers=employee)).json()
    assert blocked["organization"] is None and blocked["membership"] is None
