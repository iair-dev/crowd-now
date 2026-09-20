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
    seoul_daily_quota: int = Field(default=1000, ge=0)
    seoul_active_place_limit: int = Field(default=20, ge=0)
    seoul_rate_limit_per_sec: float = Field(default=1, gt=0, le=10)
    seoul_light_interval_min: Annotated[tuple[int, int, int], NoDecode] = (30, 30, 30)
    seoul_full_interval_min: Annotated[tuple[int, int, int], NoDecode] = (0, 0, 0)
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
    def sample_mode(self) -> bool:
        return not self.seoul_openapi_key.get_secret_value().strip()
