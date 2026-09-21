import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.collector import create_runtime
from backend.config import Settings
from backend.db import from_settings
from backend.providers.registry import get_provider
from backend.repositories.migrations import migrate
from backend.repositories.seeds import seed_places


def migrate_command(settings: Settings) -> None:
    database = from_settings(settings, min_size=1, max_size=1)
    database.open()
    try:
        with database.connection() as connection:
            completed = migrate(connection)
    finally:
        database.close()
    print("적용: " + ", ".join(completed) if completed else "이미 최신 상태입니다.")


def seed_command(settings: Settings, provider_code: str) -> None:
    if provider_code not in {"seoul", "seoul_citydata"}:
        raise SystemExit(f"지원하지 않는 Provider: {provider_code}")
    database = from_settings(settings, min_size=1, max_size=1)
    database.open()
    try:
        with database.connection() as connection:
            count = seed_places(connection)
    finally:
        database.close()
    print(f"서울 장소 {count}개를 반영했습니다.")


async def fetch_command(settings: Settings, place_name: str, full: bool) -> None:
    provider = get_provider("seoul", settings)
    try:
        places = await provider.list_places()
        place = next((item for item in places if item.name == place_name), None)
        if place is None:
            available = ", ".join(item.name for item in places)
            raise SystemExit(f"장소를 찾을 수 없습니다. 현재 대상: {available or '없음'}")
        observation = await (provider.fetch_full(place) if full else provider.fetch_light(place))
        print(json.dumps(asdict(observation), ensure_ascii=False, indent=2, default=str))
    finally:
        await provider.close()


def export_openapi(path: Path | None) -> None:
    from backend.main import create_app

    output = json.dumps(create_app().openapi(), ensure_ascii=False, indent=2)
    if path:
        path.write_text(output + "\n", encoding="utf-8")
        print(path)
    else:
        print(output)


async def collect_once_command(settings: Settings, kind: str, limit: int) -> None:
    runtime = create_runtime(settings)
    try:
        result = await runtime.collector.collect_once(kind=kind, limit=limit)
        print(json.dumps(asdict(result), ensure_ascii=False, default=str))
    finally:
        await runtime.close()


def healthcheck_command(settings: Settings, max_age_min: int, allow_empty: bool = False) -> None:
    from backend.repositories.ops import OpsRepository

    database = from_settings(settings, min_size=1, max_size=1)
    database.open()
    try:
        last_success = OpsRepository(database).last_success_at("seoul_citydata")
    finally:
        database.close()
    if last_success is None:
        # 갓 배포해 수집 이력이 없을 때 실패로 보면 기동 직후 재시작을 반복한다.
        if allow_empty:
            print("아직 수집 이력이 없습니다. 기동 직후로 간주합니다.")
            return
        raise SystemExit("Collector 성공 이력이 없습니다.")
    age = datetime.now(UTC) - last_success.astimezone(UTC)
    if age > timedelta(minutes=max_age_min):
        raise SystemExit(f"Collector 마지막 성공이 {age} 전입니다.")
    print(f"정상: 마지막 성공 {last_success.isoformat()}")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="python -m backend.cli")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="미적용 SQL 마이그레이션 실행")
    seed = commands.add_parser("seed-places", help="지역·장소 시드 UPSERT")
    seed.add_argument("--provider", default="seoul")
    fetch = commands.add_parser("fetch-once", help="장소 한 곳을 조회해 정규화 결과 출력")
    fetch.add_argument("--place", default="광화문·덕수궁")
    fetch.add_argument("--full", action="store_true")
    export = commands.add_parser("export-openapi", help="OpenAPI JSON 내보내기")
    export.add_argument("--output", type=Path)
    collect = commands.add_parser("collect-once", help="대상 장소를 한 번 수집해 DB에 저장")
    collect.add_argument("--kind", choices=("light", "full"), default="light")
    collect.add_argument("--limit", type=int, default=1)
    health = commands.add_parser("healthcheck", help="DB의 최근 Collector 성공 여부 확인")
    health.add_argument("--max-age-min", type=int, default=120)
    health.add_argument(
        "--allow-empty",
        action="store_true",
        help="수집 이력이 없어도 정상으로 본다. 기동 직후 프로브용",
    )
    return root


def main() -> None:
    args = parser().parse_args()
    settings = Settings()
    if args.command == "migrate":
        migrate_command(settings)
    elif args.command == "seed-places":
        seed_command(settings, args.provider)
    elif args.command == "fetch-once":
        asyncio.run(fetch_command(settings, args.place, args.full))
    elif args.command == "export-openapi":
        export_openapi(args.output)
    elif args.command == "collect-once":
        if args.limit < 1:
            raise SystemExit("--limit은 1 이상이어야 합니다.")
        asyncio.run(collect_once_command(settings, args.kind, args.limit))
    elif args.command == "healthcheck":
        healthcheck_command(settings, args.max_age_min, args.allow_empty)


if __name__ == "__main__":
    main()
