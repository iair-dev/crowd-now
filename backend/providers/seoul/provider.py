from datetime import timedelta

from backend.config import Settings
from backend.domain.models import PlaceObservation, PlaceSeed, RegionSeed
from backend.providers.seoul.client import SeoulApiClient
from backend.providers.seoul.mapper import map_response
from backend.repositories.seeds import load_seed


class SeoulCitydataProvider:
    code = "seoul_citydata"

    def __init__(self, settings: Settings | None = None, client: SeoulApiClient | None = None):
        self.settings = settings or Settings()
        self.region, self._places = load_seed()
        self.client = client or SeoulApiClient(self.settings.seoul_api_key)
        self.light_interval = {
            tier: timedelta(minutes=value)
            for tier, value in enumerate(self.settings.seoul_light_interval_min, start=1)
        }
        self.full_interval = {
            tier: timedelta(minutes=value)
            for tier, value in enumerate(self.settings.seoul_full_interval_min, start=1)
        }

    async def list_places(self) -> list[PlaceSeed]:
        places = sorted(self._places, key=lambda place: (place.tier, place.name))
        if self.settings.sample_mode:
            return [place for place in places if place.name == "광화문·덕수궁"][:1]
        limit = self.settings.seoul_active_place_limit
        return places[:limit] if limit else places

    async def fetch_light(self, place: PlaceSeed) -> PlaceObservation:
        return map_response(
            await self.client.fetch(place.external_code, full=False),
            include_raw=self.settings.store_raw,
            expected_external_code=place.external_code,
        )

    async def fetch_full(self, place: PlaceSeed) -> PlaceObservation:
        return map_response(
            await self.client.fetch(place.external_code, full=True),
            include_raw=self.settings.store_raw,
            expected_external_code=place.external_code,
        )

    async def close(self) -> None:
        await self.client.close()

    @property
    def last_request_attempts(self) -> int:
        return self.client.last_request_attempts


def region(provider: SeoulCitydataProvider) -> RegionSeed:
    return provider.region
