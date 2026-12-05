import pytest

from tests.conftest import login

pytestmark = pytest.mark.asyncio
API = "/api/v1"


async def create_document(client, headers, title, shared=False, category="report"):
    data = {"title": title, "category": category, "description": "", "shared": shared}
    response = await client.post(f"{API}/documents/", json=data, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def titles(response):
    return sorted(row["title"] for row in response.json()["items"])


async def test_visibility_by_role(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    other = await login(client, "other@alfa.uz")
    await create_document(client, admin, "Nizom", shared=True, category="policy")
    await create_document(client, admin, "Admin hisoboti")
    await create_document(client, manager, "Rahbar shartnomasi", category="contract")
    team_doc = await create_document(client, employee, "Xodim hisoboti")
    await create_document(client, other, "Boshqa hisobot")

    assert len(titles(await client.get(f"{API}/documents/", headers=admin))) == 5
    assert titles(await client.get(f"{API}/documents/", headers=manager)) == [
        "Nizom",
        "Rahbar shartnomasi",
        "Xodim hisoboti",
    ]
    assert titles(await client.get(f"{API}/documents/", headers=employee)) == ["Nizom", "Xodim hisoboti"]
    assert titles(await client.get(f"{API}/documents/", headers=other)) == ["Boshqa hisobot", "Nizom"]
    policies = await client.get(f"{API}/documents/", params={"category": "policy"}, headers=other)
    assert titles(policies) == ["Nizom"]
    assert team_doc["owner_name"] == "Elyor Xodim" and team_doc["can_delete"] is True
    assert (await client.get(f"{API}/documents/{team_doc['id']}", headers=other)).status_code == 404


async def test_delete_rules(client, company):
    admin = await login(client, "admin@alfa.uz")
    manager = await login(client, "manager@alfa.uz")
    employee = await login(client, "employee@alfa.uz")
    mine = await create_document(client, employee, "Xodim hisoboti")
    shared = await create_document(client, admin, "Nizom", shared=True)

    seen = (await client.get(f"{API}/documents/{mine['id']}", headers=manager)).json()
    assert seen["can_delete"] is False
    assert (await client.delete(f"{API}/documents/{mine['id']}", headers=manager)).status_code == 403
    assert (await client.delete(f"{API}/documents/{shared['id']}", headers=employee)).status_code == 403
    assert (await client.delete(f"{API}/documents/{mine['id']}", headers=employee)).status_code == 200
    assert (await client.delete(f"{API}/documents/{shared['id']}", headers=admin)).status_code == 200
    assert (await client.get(f"{API}/documents/", headers=admin)).json()["total"] == 0


async def test_documents_of_other_organization_are_hidden(client, company):
    admin = await login(client, "admin@alfa.uz")
    admin_b = await login(client, "admin@beta.uz")
    beta_doc = await create_document(client, admin_b, "Beta nizomi", shared=True)

    assert (await client.get(f"{API}/documents/", headers=admin)).json()["total"] == 0
    assert (await client.get(f"{API}/documents/{beta_doc['id']}", headers=admin)).status_code == 404
    assert (await client.delete(f"{API}/documents/{beta_doc['id']}", headers=admin)).status_code == 404
    bad = {"title": "Xato", "category": "secret", "description": "", "shared": False}
    assert (await client.post(f"{API}/documents/", json=bad, headers=admin)).status_code == 422
