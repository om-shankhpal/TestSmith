
import asyncio

import httpx

from app.main import app


async def make_request(path: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        return await client.get(path)


def test_health_check():
    response = asyncio.run(make_request("/api/health"))

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "testsmith-api",
    }


def test_openapi_documentation():
    response = asyncio.run(make_request("/openapi.json"))

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "TestSmith API"
