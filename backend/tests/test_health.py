import pytest
from sqlalchemy.exc import OperationalError

from app.database.connection import get_db
from app.main import app

pytestmark = pytest.mark.asyncio


async def test_live_and_ready(client):
    assert (await client.get("/health/live")).json() == {"status": "ok"}
    assert (await client.get("/health/ready")).json() == {"status": "ok"}


async def test_ready_reports_database_failure(client):
    class BrokenSession:
        async def execute(self, *args):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    async def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    response = await client.get("/health/ready")
    assert response.status_code == 503 and response.json() == {"status": "unavailable"}
