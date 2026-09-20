from backend.db import Database


class RegionRepository:
    def __init__(self, database: Database):
        self.database = database

    def list_regions(self) -> list[dict]:
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT r.code, r.name, r.name_en, r.center_lat, r.center_lng,
                          r.default_zoom, r.capabilities, r.attribution, r.provider,
                          count(p.id)::int AS place_count,
                          max(l.observed_at) AS latest_observed_at,
                          max(l.collected_at) AS latest_collected_at
                   FROM crowd_now.regions r
                   LEFT JOIN crowd_now.places p ON p.region_code = r.code AND p.enabled
                   LEFT JOIN crowd_now.place_latest l ON l.place_id = p.id
                   WHERE r.enabled
                   GROUP BY r.code
                   ORDER BY r.name"""
            ).fetchall()

    def get(self, code: str) -> dict | None:
        with self.database.connection() as connection:
            return connection.execute(
                """SELECT code, name, name_en, center_lat, center_lng, default_zoom,
                          capabilities, attribution, provider
                   FROM crowd_now.regions WHERE code = %s AND enabled""",
                (code,),
            ).fetchone()
