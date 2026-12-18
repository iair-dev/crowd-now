SET search_path TO crowd_now, public;

ALTER TABLE place_latest ADD COLUMN events_collected_at timestamptz;

-- Older collectors could ignore full snapshots if the population was already newer.
WITH latest_full AS (
  SELECT l.place_id, f.id
  FROM place_latest l
  CROSS JOIN LATERAL (
    SELECT id FROM place_snapshots
    WHERE place_id = l.place_id AND kind = 'full'
    ORDER BY observed_at DESC LIMIT 1
  ) f
)
UPDATE place_latest l
SET full_snapshot_id = f.id
FROM latest_full f
WHERE l.place_id = f.place_id AND l.full_snapshot_id IS DISTINCT FROM f.id;

CREATE TABLE place_forecast_history (
  place_id integer NOT NULL REFERENCES places(id),
  source_observed_at timestamptz NOT NULL,
  collected_at timestamptz NOT NULL,
  forecast_at timestamptz NOT NULL,
  crowd_level smallint,
  PRIMARY KEY (place_id, collected_at, source_observed_at, forecast_at)
);
CREATE INDEX place_forecast_history_collected ON place_forecast_history (collected_at);
