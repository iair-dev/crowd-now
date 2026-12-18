from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    database_url: SecretStr = SecretStr("")
    seoul_openapi_key: SecretStr = SecretStr("")
    # 실시간 지하철 오픈API 전용 키. 비우면 도착 정보는 수집된 값으로만 보여 준다.
    # 이 API만 인증키당 하루 1,000회 제한이 있어 저장하지 않고 조회 시점에만 부른다.
    seoul_metroapi_key: SecretStr = SecretStr("")
    seoul_metro_daily_budget: int = Field(default=900, ge=0)
    seoul_metro_cache_seconds: float = Field(default=20, ge=0, le=300)
    # 0은 무제한이다. 실시간 도시데이터는 일반 오픈API라 호출 횟수 제한이 없다.
    # 일 1,000회 제한은 실시간 지하철 오픈API 한정이다. 06-data-sources.md 참고.
    seoul_daily_quota: int = Field(default=0, ge=0)
    seoul_active_place_limit: int = Field(default=0, ge=0)
    seoul_rate_limit_per_sec: float = Field(default=1, gt=0, le=10)
    # 서울시 문화행사 정보 동기화 주기(시간). 0이면 끈다. 인증키가 없으면 돌지 않는다.
    seoul_culture_interval_hours: int = Field(default=6, ge=0)
    # 티어 1·2·3의 분 단위 주기. full은 응답이 수백 KB라 light보다 드물게 받는다.
    seoul_light_interval_min: Annotated[tuple[int, int, int], NoDecode] = (5, 10, 15)
    seoul_full_interval_min: Annotated[tuple[int, int, int], NoDecode] = (10, 30, 60)
    snapshot_retention_days: int = Field(default=90, ge=1)
    collector_tick_seconds: int = Field(default=30, ge=5)
    store_raw: bool = False

    admin_secret: SecretStr = SecretStr("")
    public_host: str = ""
    kakao_map_app_key: str = ""
    log_level: str = "INFO"
    tz: str = "Asia/Seoul"

    @field_validator("seoul_light_interval_min", "seoul_full_interval_min", mode="before")
    @classmethod
    def parse_tier_intervals(cls, value: object) -> object:
        if isinstance(value, str):
            parts = [int(part.strip()) for part in value.split(",") if part.strip()]
            if len(parts) != 3:
                raise ValueError("티어 주기는 쉼표로 구분한 값 3개여야 합니다")
            return tuple(parts)
        return value

    @property
    def database_dsn(self) -> str:
        return self.database_url.get_secret_value().strip()

    @property
    def seoul_api_key(self) -> str:
        return self.seoul_openapi_key.get_secret_value().strip() or "sample"

    @property
    def metro_api_key(self) -> str:
        return self.seoul_metroapi_key.get_secret_value().strip()

    @property
    def sample_mode(self) -> bool:
        return not self.seoul_openapi_key.get_secret_value().strip()
