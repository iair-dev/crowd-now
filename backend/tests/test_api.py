from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app


def test_prototype_health_and_config():
    settings = Settings(_env_file=None, kakao_map_app_key="public-key")
    with TestClient(create_app(settings)) as client:
        health = client.get("/api/v1/health")
        config = client.get("/api/v1/config")

    assert health.status_code == 200
    assert health.json()["providers"]["seoul_citydata"]["mode"] == "sample"
    assert config.json()["map"] == {"provider": "kakao", "app_key": "public-key"}
