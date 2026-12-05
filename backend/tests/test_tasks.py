import pytest

from tests.conftest import login

pytestmark = pytest.mark.asyncio
API = "/api/v1"


def task_data(assignee_id, **extra):
    return {"title": "Oylik hisobot", "assignee_id": assignee_id, "priority": "high", "due": "2030-01-10", **extra}


async def create_task(client, headers, assignee_id, **extra):
    response = await client.post(f"{API}/tasks/", json=task_data(assignee_id, **extra), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_who_can_create_and_assign(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")

    assert (await client.post(f"{API}/tasks/", json=task_data(company.employee), headers=employee)).status_code == 403
    not_team = await client.post(f"{API}/tasks/", json=task_data(company.other), headers=manager)
    assert not_team.status_code == 400 and not_team.json()["detail"] == "invalidAssignee"
    foreign = await client.post(f"{API}/tasks/", json=task_data(company.employee_b), headers=admin)
    assert foreign.status_code == 400 and foreign.json()["detail"] == "invalidAssignee"

    task = await create_task(client, manager, company.employee, description="Yanvar")
    assert task["creator_name"] == "Malika Rahbar" and task["assignee_name"] == "Elyor Xodim"
    assert task["status"] == "todo" and task["can"] == {"manage": True, "advance": []}
    assignees = (await client.get(f"{API}/tasks/assignees", headers=admin)).json()
    assert {row["id"] for row in assignees} == {company.manager, company.employee, company.other}


async def test_visibility_by_role_and_organization(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    other = await login(client, "other@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    team_task = await create_task(client, manager, company.employee)
    await create_task(client, admin, company.other)
    beta_task = await create_task(client, admin_b, company.employee_b)

    def titles(page):
        return sorted(row["id"] for row in page.json()["items"])

    assert len(titles(await client.get(f"{API}/tasks/", headers=admin))) == 2
    assert titles(await client.get(f"{API}/tasks/", headers=manager)) == [team_task["id"]]
    assert titles(await client.get(f"{API}/tasks/", headers=employee)) == [team_task["id"]]
    assert titles(await client.get(f"{API}/tasks/", headers=admin_b)) == [beta_task["id"]]
    assert (await client.get(f"{API}/tasks/{team_task['id']}", headers=other)).status_code == 404
    assert (await client.get(f"{API}/tasks/{team_task['id']}", headers=admin_b)).status_code == 404
    assert (await client.delete(f"{API}/tasks/{team_task['id']}", headers=admin_b)).status_code == 404
    assert (await client.get(f"{API}/tasks/{beta_task['id']}", headers=admin)).status_code == 404


async def test_status_flow(client, company):
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    task = await create_task(client, manager, company.employee)
    url = f"{API}/tasks/{task['id']}/status"

    jump = await client.patch(url, json={"status": "review"}, headers=employee)
    assert jump.status_code == 409 and jump.json()["detail"] == "invalidTransition"
    started = await client.patch(url, json={"status": "in_progress"}, headers=employee)
    assert started.json()["can"]["advance"] == ["todo", "review"]
    await client.patch(url, json={"status": "review"}, headers=employee)
    assert (await client.patch(url, json={"status": "done"}, headers=employee)).status_code == 403

    no_note = await client.patch(url, json={"status": "in_progress", "note": "ok"}, headers=manager)
    assert no_note.status_code == 400 and no_note.json()["detail"] == "noteRequired"
    returned = await client.patch(url, json={"status": "in_progress", "note": "Raqamlarni tekshiring"}, headers=manager)
    assert returned.json()["note"] == "Raqamlarni tekshiring"

    await client.patch(url, json={"status": "review"}, headers=employee)
    done = await client.patch(url, json={"status": "done"}, headers=manager)
    assert done.json()["status"] == "done" and done.json()["note"] is None


async def test_update_and_delete(client, company):
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    task = await create_task(client, manager, company.employee)
    url = f"{API}/tasks/{task['id']}"

    assert (await client.patch(url, json={"title": "Boshqa"}, headers=employee)).status_code == 403
    assert (await client.patch(url, json={}, headers=manager)).status_code == 400
    assert (await client.patch(url, json={"assignee_id": company.other}, headers=manager)).status_code == 400
    updated = await client.patch(url, json={"title": "Choraklik hisobot", "priority": "low"}, headers=manager)
    assert updated.json()["title"] == "Choraklik hisobot" and updated.json()["priority"] == "low"

    assert (await client.delete(url, headers=employee)).status_code == 403
    assert (await client.delete(url, headers=manager)).status_code == 200
    assert (await client.get(url, headers=manager)).status_code == 404


async def test_team_and_dashboard(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    first = await create_task(client, manager, company.employee, due="2020-01-01")
    await create_task(client, manager, company.employee)
    await client.patch(f"{API}/tasks/{first['id']}/status", json={"status": "in_progress"}, headers=employee)
    await client.patch(f"{API}/tasks/{first['id']}/status", json={"status": "review"}, headers=employee)

    assert (await client.get(f"{API}/team/", headers=admin)).status_code == 403
    team = (await client.get(f"{API}/team/", headers=manager)).json()
    assert [(row["name"], row["open"], row["review"], row["done"]) for row in team] == [("Elyor Xodim", 1, 1, 0)]

    stats = (await client.get(f"{API}/dashboard/stats", headers=manager)).json()
    empty = {"done": 0, "done_week": 0, "team_rate": 0, "my_rate": 0}
    assert stats == {"users": 4, "team_tasks": 2, "pending": 1, "late": 1, "my_tasks": 0, "sessions": 3, **empty}
    mine = (await client.get(f"{API}/dashboard/stats", headers=employee)).json()
    assert mine["my_tasks"] == 2 and mine["pending"] == 0

    await client.patch(f"{API}/tasks/{first['id']}/status", json={"status": "done"}, headers=manager)
    stats = (await client.get(f"{API}/dashboard/stats", headers=manager)).json()
    assert stats["team_tasks"] == 1 and stats["late"] == 0 and stats["team_rate"] == 50
    mine = (await client.get(f"{API}/dashboard/stats", headers=employee)).json()
    assert (mine["my_tasks"], mine["done"], mine["done_week"], mine["my_rate"]) == (1, 1, 1, 50)
    beta = (await client.get(f"{API}/dashboard/stats", headers=await login(client, "admin@beta.uz"))).json()
    assert beta == {"users": 2, "team_tasks": 0, "pending": 0, "late": 0, "my_tasks": 0, "sessions": 1, **empty}
