from datetime import timedelta
from typing import Protocol

from backend.domain.models import PlaceObservation, PlaceSeed, RegionSeed


class Provider(Protocol):
    code: str
    region: RegionSeed
    light_interval: dict[int, timedelta]
    full_interval: dict[int, timedelta]

    async def list_places(self) -> list[PlaceSeed]: ...

    async def fetch_light(self, place: PlaceSeed) -> PlaceObservation: ...

    async def fetch_full(self, place: PlaceSeed) -> PlaceObservation: ...

    async def close(self) -> None: ...
