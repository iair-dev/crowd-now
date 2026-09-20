import httpx

from backend.config import Settings
from backend.main import create_app


async def test_prototype_health_and_config():
    settings = Settings(_env_file=None, kakao_map_app_key="public-key")
    transport = httpx.ASGITransport(app=create_app(settings))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/api/v1/health")
        config = await client.get("/api/v1/config")

    assert health.status_code == 200
    assert health.json()["providers"]["seoul_citydata"]["mode"] == "sample"
    assert config.json()["map"] == {"provider": "kakao", "app_key": "public-key"}
