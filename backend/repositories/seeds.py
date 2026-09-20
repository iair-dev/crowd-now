import json
from pathlib import Path

from psycopg import Connection
from psycopg.types.json import Jsonb

from backend.config import ROOT
from backend.domain.models import PlaceSeed, RegionSeed


def load_seed(path: Path | None = None) -> tuple[RegionSeed, list[PlaceSeed]]:
    source = path or ROOT / "backend" / "providers" / "seoul" / "places.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    region = payload["region"]
    center = region["center"]
    region_seed = RegionSeed(
        code=region["code"],
        name=region["name"],
        name_en=region.get("name_en"),
        center_lat=float(center["lat"]),
        center_lng=float(center["lng"]),
        default_zoom=int(region["zoom"]),
        capabilities=tuple(region["capabilities"]),
        attribution=region["attribution"],
    )
    places = [PlaceSeed(**item) for item in payload["places"]]
    return region_seed, places


def seed_places(connection: Connection, path: Path | None = None) -> int:
    region, places = load_seed(path)
    connection.execute(
        """INSERT INTO crowd_now.regions
               (code, name, name_en, provider, center_lat, center_lng, default_zoom,
                capabilities, attribution)
           VALUES (%s, %s, %s, 'seoul_citydata', %s, %s, %s, %s, %s)
           ON CONFLICT (code) DO UPDATE SET
               name = EXCLUDED.name, name_en = EXCLUDED.name_en, provider = EXCLUDED.provider,
               center_lat = EXCLUDED.center_lat, center_lng = EXCLUDED.center_lng,
               default_zoom = EXCLUDED.default_zoom, capabilities = EXCLUDED.capabilities,
               attribution = EXCLUDED.attribution, updated_at = now()""",
        (
            region.code,
            region.name,
            region.name_en,
            region.center_lat,
            region.center_lng,
            region.default_zoom,
            Jsonb(list(region.capabilities)),
            region.attribution,
        ),
    )
    for place in places:
        connection.execute(
            """INSERT INTO crowd_now.places
                   (region_code, external_code, name, name_en, category, lat, lng, tier)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (region_code, external_code) DO UPDATE SET
                   name = EXCLUDED.name, name_en = EXCLUDED.name_en, category = EXCLUDED.category,
                   lat = EXCLUDED.lat, lng = EXCLUDED.lng, tier = EXCLUDED.tier, updated_at = now()""",
            (
                region.code,
                place.external_code,
                place.name,
                place.name_en,
                place.category,
                place.lat,
                place.lng,
                place.tier,
            ),
        )
    return len(places)
