#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

from openpyxl import load_workbook

CATEGORY = {
    "관광특구": "tourist_zone",
    "고궁·문화유산": "heritage",
    "고궁문화유산": "heritage",
    "인구밀집지역": "dense_area",
    "발달상권": "commercial",
    "공원": "park",
}

REGION = {
    "code": "seoul",
    "name": "서울",
    "name_en": "Seoul",
    "center": {"lat": 37.5665, "lng": 126.978},
    "zoom": 11,
    "capabilities": [
        "crowd",
        "forecast",
        "demographics",
        "traffic",
        "parking",
        "transit",
        "bike",
        "weather",
        "air",
        "events",
    ],
    "attribution": "서울 열린데이터광장 · 서울시 실시간 도시데이터",
}


def normalized(value: object) -> str:
    return str(value or "").strip().replace(" ", "").upper()


def find(headers: list[object], *names: str) -> int | None:
    choices = {normalized(name) for name in names}
    return next((index for index, value in enumerate(headers) if normalized(value) in choices), None)


def value(row: tuple[object, ...], index: int | None) -> object | None:
    return row[index] if index is not None and index < len(row) else None


def tier(category: str, name: str) -> int:
    if category == "tourist_zone" or any(
        hot in name for hot in ("강남역", "홍대", "잠실역", "성수", "여의도")
    ):
        return 1
    if category == "heritage":
        return 3
    return 2


def convert(source: Path) -> dict:
    sheet = load_workbook(source, read_only=True, data_only=True).active
    rows = sheet.iter_rows(values_only=True)
    headers = list(next(rows))
    code_i = find(headers, "AREA_CD", "장소코드", "지역코드")
    name_i = find(headers, "AREA_NM", "장소명", "지역명")
    category_i = find(headers, "CATEGORY", "분류", "카테고리")
    lat_i = find(headers, "LAT", "위도")
    lng_i = find(headers, "LNG", "경도", "LON")
    if code_i is None or name_i is None or category_i is None:
        raise ValueError(f"필수 열(AREA_CD, AREA_NM, 분류)을 찾지 못했습니다: {headers}")

    places = []
    missing_coordinates = []
    for row in rows:
        code = str(value(row, code_i) or "").strip()
        name = str(value(row, name_i) or "").strip()
        if not code or not name:
            continue
        raw_category = str(value(row, category_i) or "").strip()
        category = CATEGORY.get(raw_category.replace(" ", ""))
        if not category:
            raise ValueError(f"알 수 없는 분류: {raw_category} ({name})")
        lat = value(row, lat_i)
        lng = value(row, lng_i)
        if lat in (None, "") or lng in (None, ""):
            missing_coordinates.append(name)
            continue
        places.append(
            {
                "external_code": code,
                "name": name,
                "name_en": None,
                "category": category,
                "lat": float(lat),
                "lng": float(lng),
                "tier": tier(category, name),
            }
        )
    if missing_coordinates:
        preview = ", ".join(missing_coordinates[:5])
        raise ValueError(
            f"좌표가 없는 장소 {len(missing_coordinates)}개: {preview}. 먼저 좌표 열을 채워 주세요."
        )
    return {"prototype": False, "region": REGION, "places": places}


def main() -> None:
    parser = argparse.ArgumentParser(description="서울시 주요 장소 엑셀을 places.json으로 변환")
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("backend/providers/seoul/places.json"),
    )
    args = parser.parse_args()
    payload = convert(args.source)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"저장: {args.output} ({len(payload['places'])}개)")


if __name__ == "__main__":
    main()
