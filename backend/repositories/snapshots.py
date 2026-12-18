from dataclasses import dataclass
from datetime import UTC, datetime

from psycopg.types.json import Jsonb

from backend.db import Database
from backend.domain.models import PlaceObservation
from backend.scheduling.planner import CollectionTask


@dataclass(frozen=True, slots=True)
class SaveResult:
    snapshot_id: int
    inserted: bool


def build_summary(observation: PlaceObservation) -> dict:
    parking = observation.parking or {}
    capacity = parking.get("total_capacity")
    occupied = parking.get("total_occupied")
    parking_free = None
    if parking.get("realtime_count", 0) > 0 and capacity is not None and occupied is not None:
        parking_free = max(0, capacity - occupied)
    return {
        "temp": (observation.weather or {}).get("temp"),
        "sensible_temp": (observation.weather or {}).get("sensible_temp"),
        "pm10_level": (observation.air or {}).get("pm10_level"),
        "traffic_level": (observation.traffic or {}).get("level"),
        "parking_free": parking_free,
        "event_count": len(observation.events),
    }


class SnapshotRepository:
    def __init__(self, database: Database):
        self.database = database

    def save(
        self,
        place_id: int,
        kind: str,
        observation: PlaceObservation,
        *,
        collected_at: datetime | None = None,
    ) -> SaveResult:
        collected_at = collected_at or datetime.now(UTC)
        with self.database.connection() as connection:
            with connection.transaction():
                # Separate light and full requests may finish in either order.
                connection.execute(
                    "SELECT id FROM crowd_now.places WHERE id = %s FOR NO KEY UPDATE",
                    (place_id,),
                )
                row = connection.execute(
                    """INSERT INTO crowd_now.place_snapshots (
                         place_id, observed_at, collected_at, kind, crowd_level, crowd_label,
                         crowd_message, ppltn_min, ppltn_max, demographics, traffic, weather,
                         air, parking, transit, bike, commercial, raw
                       ) VALUES (
                         %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                       ) ON CONFLICT (place_id, observed_at, kind) DO NOTHING
                       RETURNING id""",
                    (
                        place_id,
                        observation.observed_at,
                        collected_at,
                        kind,
                        observation.crowd_level,
                        observation.crowd_label,
                        observation.crowd_message,
                        observation.ppltn_min,
                        observation.ppltn_max,
                        self._json(observation.demographics),
                        self._json(observation.traffic),
                        self._json(observation.weather),
                        self._json(observation.air),
                        self._json(observation.parking),
                        self._json(observation.transit),
                        self._json(observation.bike),
                        self._json(observation.commercial),
                        self._json(observation.raw),
                    ),
                ).fetchone()
                inserted = row is not None
                if row is None:
                    row = connection.execute(
                        """SELECT id FROM crowd_now.place_snapshots
                           WHERE place_id = %s AND observed_at = %s AND kind = %s""",
                        (place_id, observation.observed_at, kind),
                    ).fetchone()
                snapshot_id = row["id"]
                if inserted:
                    self._upsert_latest(
                        connection,
                        place_id,
                        snapshot_id,
                        kind,
                        observation,
                        collected_at,
                    )
                else:
                    connection.execute(
                        """UPDATE crowd_now.place_latest
                           SET collected_at = GREATEST(collected_at, %s), updated_at = now()
                           WHERE place_id = %s AND observed_at = %s""",
                        (collected_at, place_id, observation.observed_at),
                    )
                latest = connection.execute(
                    """SELECT l.observed_at, l.collected_at,
                              f.observed_at AS full_observed_at, f.collected_at AS full_collected_at
                       FROM crowd_now.place_latest l
                       LEFT JOIN crowd_now.place_snapshots f ON f.id = l.full_snapshot_id
                       WHERE l.place_id = %s""",
                    (place_id,),
                ).fetchone()
                self._record_forecasts(connection, place_id, observation, collected_at)
                if (observation.observed_at, collected_at) >= (latest["observed_at"], latest["collected_at"]):
                    self._replace_forecasts(connection, place_id, observation, collected_at)
                if kind == "full" and (
                    latest["full_observed_at"] is None
                    or (observation.observed_at, collected_at)
                    > (latest["full_observed_at"], latest["full_collected_at"])
                    or (inserted and observation.observed_at == latest["full_observed_at"])
                ):
                    self._update_full(connection, place_id, snapshot_id, observation, collected_at)
        return SaveResult(snapshot_id=snapshot_id, inserted=inserted)

    def save_task(self, task: CollectionTask, observation: PlaceObservation) -> SaveResult:
        return self.save(task.place.id, task.kind, observation)

    @staticmethod
    def _json(value: object) -> Jsonb | None:
        return Jsonb(value) if value is not None else None

    @staticmethod
    def _upsert_latest(
        connection,
        place_id: int,
        snapshot_id: int,
        kind: str,
        observation: PlaceObservation,
        collected_at: datetime,
    ) -> None:
        is_full = kind == "full"
        connection.execute(
            """INSERT INTO crowd_now.place_latest AS current (
                 place_id, snapshot_id, observed_at, collected_at, crowd_level, crowd_label,
                 ppltn_min, ppltn_max, summary, full_snapshot_id
               ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (place_id) DO UPDATE SET
                 snapshot_id = CASE WHEN EXCLUDED.observed_at > current.observed_at
                   OR (EXCLUDED.observed_at = current.observed_at
                       AND (EXCLUDED.full_snapshot_id IS NOT NULL
                            OR current.snapshot_id IS DISTINCT FROM current.full_snapshot_id))
                   THEN EXCLUDED.snapshot_id ELSE current.snapshot_id END,
                 observed_at = GREATEST(EXCLUDED.observed_at, current.observed_at),
                 collected_at = CASE WHEN EXCLUDED.observed_at > current.observed_at
                   THEN EXCLUDED.collected_at
                   WHEN EXCLUDED.observed_at = current.observed_at
                   THEN GREATEST(EXCLUDED.collected_at, current.collected_at)
                   ELSE current.collected_at END,
                 crowd_level = CASE WHEN EXCLUDED.observed_at > current.observed_at
                   OR (EXCLUDED.observed_at = current.observed_at
                       AND (EXCLUDED.full_snapshot_id IS NOT NULL
                            OR current.snapshot_id IS DISTINCT FROM current.full_snapshot_id))
                   THEN EXCLUDED.crowd_level ELSE current.crowd_level END,
                 crowd_label = CASE WHEN EXCLUDED.observed_at > current.observed_at
                   OR (EXCLUDED.observed_at = current.observed_at
                       AND (EXCLUDED.full_snapshot_id IS NOT NULL
                            OR current.snapshot_id IS DISTINCT FROM current.full_snapshot_id))
                   THEN EXCLUDED.crowd_label ELSE current.crowd_label END,
                 ppltn_min = CASE WHEN EXCLUDED.observed_at > current.observed_at
                   OR (EXCLUDED.observed_at = current.observed_at
                       AND (EXCLUDED.full_snapshot_id IS NOT NULL
                            OR current.snapshot_id IS DISTINCT FROM current.full_snapshot_id))
                   THEN EXCLUDED.ppltn_min ELSE current.ppltn_min END,
                 ppltn_max = CASE WHEN EXCLUDED.observed_at > current.observed_at
                   OR (EXCLUDED.observed_at = current.observed_at
                       AND (EXCLUDED.full_snapshot_id IS NOT NULL
                            OR current.snapshot_id IS DISTINCT FROM current.full_snapshot_id))
                   THEN EXCLUDED.ppltn_max ELSE current.ppltn_max END,
                 updated_at = now()""",
            (
                place_id,
                snapshot_id,
                observation.observed_at,
                collected_at,
                observation.crowd_level,
                observation.crowd_label,
                observation.ppltn_min,
                observation.ppltn_max,
                Jsonb(build_summary(observation)),
                snapshot_id if is_full else None,
            ),
        )

    def _update_full(
        self,
        connection,
        place_id: int,
        snapshot_id: int,
        observation: PlaceObservation,
        collected_at: datetime,
    ) -> None:
        connection.execute(
            """UPDATE crowd_now.place_snapshots
               SET collected_at = %s, traffic = %s, weather = %s, air = %s,
                   parking = %s, transit = %s, bike = %s, commercial = %s
               WHERE id = %s AND collected_at < %s""",
            (
                collected_at,
                self._json(observation.traffic),
                self._json(observation.weather),
                self._json(observation.air),
                self._json(observation.parking),
                self._json(observation.transit),
                self._json(observation.bike),
                self._json(observation.commercial),
                snapshot_id,
                collected_at,
            ),
        )
        connection.execute(
            """UPDATE crowd_now.place_latest
               SET full_snapshot_id = %s, summary = %s
               WHERE place_id = %s""",
            (snapshot_id, Jsonb(build_summary(observation)), place_id),
        )
        if observation.events_available:
            self._upsert_events(connection, place_id, observation, collected_at)
            connection.execute(
                "UPDATE crowd_now.place_latest SET events_collected_at = %s WHERE place_id = %s",
                (collected_at, place_id),
            )

    @staticmethod
    def _record_forecasts(
        connection, place_id: int, observation: PlaceObservation, collected_at: datetime
    ) -> None:
        if observation.forecasts:
            connection.cursor().executemany(
                """INSERT INTO crowd_now.place_forecast_history
                     (place_id, source_observed_at, collected_at, forecast_at, crowd_level)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT DO NOTHING""",
                [
                    (place_id, observation.observed_at, collected_at, point.forecast_at, point.crowd_level)
                    for point in observation.forecasts
                ],
            )

    @staticmethod
    def _replace_forecasts(
        connection, place_id: int, observation: PlaceObservation, issued_at: datetime
    ) -> None:
        connection.execute("DELETE FROM crowd_now.place_forecasts WHERE place_id = %s", (place_id,))
        if observation.forecasts:
            # psycopg의 executemany는 Cursor에만 있다. Connection에는 없으므로 커서를 연다.
            connection.cursor().executemany(
                """INSERT INTO crowd_now.place_forecasts (
                     place_id, forecast_at, crowd_level, crowd_label, ppltn_min, ppltn_max, issued_at
                   ) VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                [
                    (
                        place_id,
                        item.forecast_at,
                        item.crowd_level,
                        item.crowd_label,
                        item.ppltn_min,
                        item.ppltn_max,
                        issued_at,
                    )
                    for item in observation.forecasts
                ],
            )

    @staticmethod
    def _upsert_events(connection, place_id: int, observation: PlaceObservation, seen_at: datetime) -> None:
        if not observation.events:
            return
        connection.cursor().executemany(
            """INSERT INTO crowd_now.events (
                 place_id, external_key, name, period_text, starts_on, ends_on, venue,
                 lat, lng, is_free, url, thumbnail_url, extra, first_seen_at, last_seen_at
               ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (place_id, external_key) DO UPDATE SET
                 name = EXCLUDED.name, period_text = EXCLUDED.period_text,
                 starts_on = EXCLUDED.starts_on, ends_on = EXCLUDED.ends_on,
                 venue = EXCLUDED.venue, lat = EXCLUDED.lat, lng = EXCLUDED.lng,
                 is_free = EXCLUDED.is_free, url = EXCLUDED.url,
                 thumbnail_url = EXCLUDED.thumbnail_url, extra = EXCLUDED.extra,
                 last_seen_at = EXCLUDED.last_seen_at""",
            [
                (
                    place_id,
                    item.external_key,
                    item.name,
                    item.period_text,
                    item.starts_on,
                    item.ends_on,
                    item.venue,
                    item.lat,
                    item.lng,
                    item.is_free,
                    item.url,
                    item.thumbnail_url,
                    Jsonb(item.extra) if item.extra is not None else None,
                    seen_at,
                    seen_at,
                )
                for item in observation.events
            ],
        )


class ObservationStore:
    def __init__(self, repository: SnapshotRepository):
        self.repository = repository

    def save(self, task: CollectionTask, observation: PlaceObservation) -> None:
        self.repository.save_task(task, observation)
