CREATE SCHEMA IF NOT EXISTS crowd_now;
SET search_path TO crowd_now, public;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version text PRIMARY KEY,
  applied_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS regions (
  code text PRIMARY KEY,
  name text NOT NULL,
  name_en text,
  provider text NOT NULL,
  center_lat double precision NOT NULL,
  center_lng double precision NOT NULL,
  default_zoom smallint NOT NULL DEFAULT 11,
  timezone text NOT NULL DEFAULT 'Asia/Seoul',
  capabilities jsonb NOT NULL DEFAULT '[]',
  attribution text NOT NULL,
  enabled boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS places (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  region_code text NOT NULL REFERENCES regions(code),
  external_code text NOT NULL,
  name text NOT NULL,
  name_en text,
  category text NOT NULL,
  lat double precision NOT NULL,
  lng double precision NOT NULL,
  tier smallint NOT NULL DEFAULT 2 CHECK (tier BETWEEN 1 AND 3),
  enabled boolean NOT NULL DEFAULT true,
  next_light_at timestamptz NOT NULL DEFAULT now(),
  next_full_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (region_code, external_code)
);
CREATE INDEX IF NOT EXISTS places_due_light ON places (enabled, next_light_at);
CREATE INDEX IF NOT EXISTS places_due_full ON places (enabled, next_full_at);

CREATE TABLE IF NOT EXISTS place_snapshots (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  place_id integer NOT NULL REFERENCES places(id),
  observed_at timestamptz NOT NULL,
  collected_at timestamptz NOT NULL DEFAULT now(),
  kind text NOT NULL CHECK (kind IN ('light', 'full')),
  crowd_level smallint CHECK (crowd_level BETWEEN 1 AND 4),
  crowd_label text,
  crowd_message text,
  ppltn_min integer,
  ppltn_max integer,
  demographics jsonb,
  traffic jsonb,
  weather jsonb,
  air jsonb,
  parking jsonb,
  transit jsonb,
  bike jsonb,
  commercial jsonb,
  raw jsonb,
  UNIQUE (place_id, observed_at, kind)
);
CREATE INDEX IF NOT EXISTS place_snapshots_place_time ON place_snapshots (place_id, observed_at DESC);
CREATE INDEX IF NOT EXISTS place_snapshots_collected ON place_snapshots (collected_at);

CREATE TABLE IF NOT EXISTS place_latest (
  place_id integer PRIMARY KEY REFERENCES places(id),
  snapshot_id bigint NOT NULL REFERENCES place_snapshots(id),
  observed_at timestamptz NOT NULL,
  collected_at timestamptz NOT NULL,
  crowd_level smallint,
  crowd_label text,
  ppltn_min integer,
  ppltn_max integer,
  summary jsonb NOT NULL DEFAULT '{}',
  full_snapshot_id bigint REFERENCES place_snapshots(id),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS place_forecasts (
  place_id integer NOT NULL REFERENCES places(id),
  forecast_at timestamptz NOT NULL,
  crowd_level smallint,
  crowd_label text,
  ppltn_min integer,
  ppltn_max integer,
  issued_at timestamptz NOT NULL,
  PRIMARY KEY (place_id, forecast_at)
);

CREATE TABLE IF NOT EXISTS events (
  id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  place_id integer NOT NULL REFERENCES places(id),
  external_key text NOT NULL,
  name text NOT NULL,
  period_text text,
  starts_on date,
  ends_on date,
  venue text,
  lat double precision,
  lng double precision,
  is_free boolean,
  url text,
  thumbnail_url text,
  extra jsonb,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (place_id, external_key)
);
CREATE INDEX IF NOT EXISTS events_place_seen ON events (place_id, last_seen_at DESC);

CREATE TABLE IF NOT EXISTS place_hourly_baseline (
  place_id integer NOT NULL REFERENCES places(id),
  dow smallint NOT NULL CHECK (dow BETWEEN 0 AND 6),
  hour smallint NOT NULL CHECK (hour BETWEEN 0 AND 23),
  avg_level numeric(3,2),
  median_ppltn integer,
  sample_count integer NOT NULL,
  computed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (place_id, dow, hour)
);

CREATE TABLE IF NOT EXISTS collect_runs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider text NOT NULL,
  kind text NOT NULL,
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  requested integer NOT NULL DEFAULT 0,
  succeeded integer NOT NULL DEFAULT 0,
  failed integer NOT NULL DEFAULT 0,
  quota_used_today integer,
  error text
);
CREATE INDEX IF NOT EXISTS collect_runs_provider_started ON collect_runs (provider, started_at DESC);

CREATE TABLE IF NOT EXISTS provider_quota (
  provider text NOT NULL,
  hour_start timestamptz NOT NULL,
  used integer NOT NULL DEFAULT 0 CHECK (used >= 0),
  PRIMARY KEY (provider, hour_start)
);
