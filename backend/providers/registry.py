from backend.config import Settings
from backend.providers.base import Provider
from backend.providers.seoul.provider import SeoulCitydataProvider


def get_provider(code: str, settings: Settings | None = None) -> Provider:
    if code in {"seoul", "seoul_citydata"}:
        return SeoulCitydataProvider(settings)
    raise KeyError(f"알 수 없는 Provider: {code}")
