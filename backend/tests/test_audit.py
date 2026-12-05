import pytest

from tests.conftest import PASSWORD, login

pytestmark = pytest.mark.asyncio
API = "/api/v1"


async def test_actions_are_logged_per_organization(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    task = {"title": "Hisobot", "assignee_id": company.employee, "priority": "high", "due": "2030-01-10"}
    task_id = (await client.post(f"{API}/tasks/", json=task, headers=manager)).json()["id"]
    await client.patch(f"{API}/tasks/{task_id}", json={"priority": "low"}, headers=manager)
    await client.post(f"{API}/documents/", json={"title": "Nizom", "category": "policy"}, headers=admin)
    await client.post(f"{API}/invitations/", json={"email": "yangi@alfa.uz"}, headers=admin)
    await client.patch(f"{API}/members/{company.other}", json={"is_active": False}, headers=admin)
    await client.patch(f"{API}/profile/", json={"name": "Ali Adminov"}, headers=admin)
    password = {"current": PASSWORD, "password": "Yangi#2026", "confirm": "Yangi#2026"}
    assert (await client.post(f"{API}/profile/password", json=password, headers=manager)).status_code == 200
    await client.post(f"{API}/documents/", json={"title": "Beta", "category": "other"}, headers=admin_b)

    page = (await client.get(f"{API}/audit/", headers=admin)).json()
    rows = [(row["action"], row["actor_name"], row["target"]) for row in page["items"]]
    assert rows == [
        ("password_change", "Malika Rahbar", "Malika Rahbar"),
        ("profile_update", "Ali Adminov", "Ali Adminov"),
        ("user_update", "Ali Admin", "Olim Boshqa"),
        ("user_create", "Ali Admin", "yangi@alfa.uz"),
        ("doc_create", "Ali Admin", "Nizom"),
        ("task_update", "Malika Rahbar", "Hisobot"),
        ("task_create", "Malika Rahbar", "Hisobot"),
    ]
    filtered = await client.get(f"{API}/audit/", params={"action": "doc_create"}, headers=admin)
    assert [row["target"] for row in filtered.json()["items"]] == ["Nizom"]
    assert [row["target"] for row in (await client.get(f"{API}/audit/", headers=admin_b)).json()["items"]] == ["Beta"]
    assert (await client.get(f"{API}/audit/", headers=manager)).status_code == 403


async def test_organization_settings(client, company):
    admin = await login(client, "admin@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    current = (await client.get(f"{API}/organizations/current", headers=employee)).json()
    assert current["ai_enabled"] is True and current["email_notifications"] is True

    data = {"name": "Alfa Group", "ai_enabled": False, "email_notifications": False}
    assert (await client.put(f"{API}/organizations/current", json=data, headers=employee)).status_code == 403
    updated = await client.put(f"{API}/organizations/current", json=data, headers=admin)
    assert updated.status_code == 200 and updated.json() == {**updated.json(), **data}
    renamed = await client.put(f"{API}/organizations/current", json={"name": "Alfa"}, headers=admin)
    assert renamed.json()["ai_enabled"] is False
    me = (await client.get(f"{API}/auth/me", headers=employee)).json()
    assert me["organization"]["name"] == "Alfa"


async def test_analytics(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    for title, due in (("Eski", "2020-01-01"), ("Yangi", "2030-01-01")):
        task = {"title": title, "assignee_id": company.employee, "priority": "high", "due": due}
        await client.post(f"{API}/tasks/", json=task, headers=manager)
    beta_task = {"title": "Beta", "assignee_id": company.employee_b, "priority": "low", "due": "2030-01-01"}
    await client.post(f"{API}/tasks/", json=beta_task, headers=admin_b)

    assert (await client.get(f"{API}/dashboard/analytics", headers=employee)).status_code == 403
    data = (await client.get(f"{API}/dashboard/analytics", headers=admin)).json()
    assert data["totals"] == {"tasks": 2, "done": 0, "open": 2, "late": 1, "rate": 0}
    assert {row["status"]: row["count"] for row in data["by_status"]} == {
        "todo": 2,
        "in_progress": 0,
        "review": 0,
        "done": 0,
    }
    assert data["by_dept"] == [{"dept": "-", "open": 2, "done": 0}]
    assert data["by_person"] == [{"id": company.employee, "name": "Elyor Xodim", "open": 2, "done": 0, "late": 1}]
    assert (await client.get(f"{API}/dashboard/analytics", headers=manager)).json()["totals"]["tasks"] == 2
