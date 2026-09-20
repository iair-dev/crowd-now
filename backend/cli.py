import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from backend.config import Settings
from backend.db import from_settings
from backend.main import create_app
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
    output = json.dumps(create_app().openapi(), ensure_ascii=False, indent=2)
    if path:
        path.write_text(output + "\n", encoding="utf-8")
        print(path)
    else:
        print(output)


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


if __name__ == "__main__":
    main()
