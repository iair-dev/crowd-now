"""통합 테스트용 공용 픽스처.

`TEST_DATABASE_URL`이 있을 때만 실제 PostgreSQL에 붙는 테스트를 실행한다.
값이 없으면 해당 테스트는 건너뛴다. CI나 DB가 없는 환경에서도 단위 테스트는 그대로 돈다.

스키마는 매 세션 한 번 `crowd_now`를 지우고 마이그레이션을 다시 적용한다.
테스트용 DB를 가리켜야 하며, 운영/개발 DB를 넣으면 데이터가 사라진다.
"""

import os

import pytest

from backend.db import Database
from backend.repositories.migrations import migrate

TEST_DSN = os.environ.get("TEST_DATABASE_URL", "").strip()
requires_db = pytest.mark.skipif(not TEST_DSN, reason="TEST_DATABASE_URL이 없습니다")


@pytest.fixture(scope="session")
def database():
    if not TEST_DSN:
        pytest.skip("TEST_DATABASE_URL이 없습니다")
    value = Database(TEST_DSN, min_size=1, max_size=3)
    value.open()
    with value.connection() as connection:
        connection.execute("DROP SCHEMA IF EXISTS crowd_now CASCADE")
        connection.commit()
        migrate(connection)
        connection.commit()
    yield value
    value.close()


@pytest.fixture
def clean_database(database):
    """각 테스트 전에 도메인 테이블을 비운다. 스키마는 유지한다."""
    with database.connection() as connection:
        connection.execute(
            """TRUNCATE crowd_now.place_latest, crowd_now.place_snapshots,
                        crowd_now.place_forecasts, crowd_now.place_forecast_history, crowd_now.events,
                        crowd_now.place_hourly_baseline, crowd_now.culture_events, crowd_now.places,
                        crowd_now.regions, crowd_now.collect_runs,
                        crowd_now.provider_quota RESTART IDENTITY CASCADE"""
        )
        connection.commit()
    return database


@pytest.fixture
def seeded_place(clean_database):
    """지역 1개와 장소 1개를 넣고 place_id를 돌려준다."""
    with clean_database.connection() as connection:
        connection.execute(
            """INSERT INTO crowd_now.regions
                 (code, name, name_en, provider, center_lat, center_lng, capabilities, attribution)
               VALUES ('seoul', '서울', 'Seoul', 'seoul_citydata', 37.5665, 126.978,
                       '["crowd","forecast","demographics","traffic","parking","transit","bike","weather","air","events"]',
                       '서울 열린데이터광장')"""
        )
        row = connection.execute(
            """INSERT INTO crowd_now.places
                 (region_code, external_code, name, name_en, category, lat, lng, tier)
               VALUES ('seoul', 'POI009', '광화문·덕수궁', 'Gwanghwamun', 'heritage', 37.5723, 126.9769, 1)
               RETURNING id"""
        ).fetchone()
        connection.commit()
    return row["id"]
