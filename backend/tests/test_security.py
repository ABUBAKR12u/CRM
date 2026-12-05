import pytest
from sqlalchemy import select

from app.main import app
from app.model.user_sessions import UserSession
from app.utils.rate_limiting import limiter_by_ip_address
from tests.conftest import PASSWORD, make_client

pytestmark = pytest.mark.asyncio
API = "/api/v1"
SPOOFED = {"X-Forwarded-For": "203.0.113.9"}


async def test_api_is_versioned(client, company):
    assert (
        await client.post("/auth/login", data={"username": "admin@alfa.uz", "password": PASSWORD})
    ).status_code == 404
    assert (await client.get(f"{API}/openapi.json")).status_code == 200


async def test_security_headers(client):
    response = await client.get(f"{API}/auth/me")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_cors_only_for_known_frontend(client):
    headers = {"Access-Control-Request-Method": "POST"}
    allowed = await client.options(f"{API}/auth/login", headers={**headers, "Origin": "http://localhost:3000"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    denied = await client.options(f"{API}/auth/login", headers={**headers, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


async def test_public_endpoints_are_rate_limited(client):
    for _ in range(5):
        assert (await client.post(f"{API}/auth/forgot-password", json={"email": "x@alfa.uz"})).status_code == 200
    limited = await client.post(f"{API}/auth/forgot-password", json={"email": "x@alfa.uz"})
    assert limited.status_code == 429 and limited.json() == {"detail": "rate_limited"}
    assert int(limited.headers["Retry-After"]) == 15 * 60


async def session_ip(db) -> str:
    await db.rollback()
    return await db.scalar(select(UserSession.ip).order_by(UserSession.id.desc()).limit(1))


async def test_forwarded_header_trusted_only_from_proxy(session_maker, db, company):
    limiter_by_ip_address.reset()
    login = {"username": "admin@alfa.uz", "password": PASSWORD}
    try:
        async with make_client(session_maker, ip="127.0.0.1") as proxy:
            assert (await proxy.post(f"{API}/auth/login", data=login, headers=SPOOFED)).status_code == 200
        assert await session_ip(db) == "203.0.113.9"

        async with make_client(session_maker, ip="198.51.100.7") as direct:
            assert (await direct.post(f"{API}/auth/login", data=login, headers=SPOOFED)).status_code == 200
        assert await session_ip(db) == "198.51.100.7"
    finally:
        app.dependency_overrides.clear()


async def test_spoofed_forwarded_header_does_not_bypass_ip_limit(session_maker, company):
    limiter_by_ip_address.reset()
    try:
        async with make_client(session_maker, ip="198.51.100.7") as attacker:
            for number in range(20):
                headers = {"X-Forwarded-For": f"10.0.0.{number}"}
                data = {"username": f"user{number}@alfa.uz", "password": "xato"}
                assert (await attacker.post(f"{API}/auth/login", data=data, headers=headers)).status_code == 401
            data = {"username": "admin@alfa.uz", "password": PASSWORD}
            blocked = await attacker.post(f"{API}/auth/login", data=data, headers={"X-Forwarded-For": "10.9.9.9"})
            assert blocked.status_code == 429
    finally:
        app.dependency_overrides.clear()
