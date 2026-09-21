#!/usr/bin/env python3
"""서울 121장소 시드(places.json)를 만든다.

두 공개 소스를 합친다.
  1. 열린데이터광장 데이터셋 첨부 "서울시 주요 121장소 목록.xlsx" — AREA_CD, 한글·영문 이름, 분류
  2. 서울시 실시간 도시데이터 웹서비스의 장소 목록 API — 장소 중심 좌표

엑셀에는 좌표가 없고 API에는 장소 코드가 없어 이름으로 맞춘다. 이름 표기(가운뎃점·괄호)가
소스마다 달라 정규화한 뒤 비교하며, 하나라도 못 맞추면 실패로 끝낸다.

    uv run --with openpyxl python scripts/build-seed.py
    uv run --with openpyxl python scripts/build-seed.py --xlsx 목록.xlsx --coords 좌표.json
"""

import argparse
import json
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

DATASET_ID = "OA-21778"
XLSX_URL = "https://datafile.seoul.go.kr/bigfile/iot/inf/nio_download.do?&useCache=false"
XLSX_FORM = {"infId": DATASET_ID, "seq": "15", "infSeq": "2", "seqNo": ""}
XLSX_REFERER = f"https://data.seoul.go.kr/dataList/{DATASET_ID}/A/1/datasetView.do"
COORDS_URL = "https://data.seoul.go.kr/SeoulRtd/api/hotspot-category"
COORDS_REFERER = "https://data.seoul.go.kr/SeoulRtd/"

CATEGORY = {
    "관광특구": "tourist_zone",
    "고궁·문화유산": "heritage",
    "인구밀집지역": "dense_area",
    "발달상권": "commercial",
    "공원": "park",
}

# 티어는 수집 주기를 정한다. 일일 호출 한도가 풀리기 전에는 티어1 상위 20곳만 수집하므로
# (SEOUL_ACTIVE_PLACE_LIMIT) 방문 수요가 가장 큰 곳으로 정확히 20곳을 고른다.
TIER_1 = {
    "POI001", "POI002", "POI003", "POI004", "POI005", "POI006", "POI007",  # 관광특구 전체
    "POI014", "POI033", "POI017", "POI040", "POI055", "POI119",  # 강남·서울·고속터미널·신촌·홍대입구·잠실역
    "POI068", "POI073", "POI072", "POI120",  # 성수카페거리·연남동·여의도·롯데타워
    "POI105", "POI095", "POI101",  # 여의도·반포한강공원, 서울숲
}
# 방문 목적지로 덜 찾거나 면적이 좁아 혼잡도 변화가 작은 곳
TIER_3 = {
    "POI008", "POI009", "POI010", "POI011", "POI012",  # 고궁·문화유산
    # 아차산·응봉산·청계산·안양천·여의서로·홍제폭포
    "POI102", "POI107", "POI112", "POI125", "POI126", "POI128",
    "POI016", "POI021", "POI023", "POI049", "POI056", "POI070", "POI117",  # 외곽·소규모 역
    "POI130",  # 시의회 앞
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


def normalize(name: object) -> str:
    """소스마다 다른 이름 표기를 비교 가능한 형태로 만든다."""
    text = unicodedata.normalize("NFC", str(name or "")).strip()
    for char in ("·", "・", "ㆍ", "(", ")", " ", " "):
        text = text.replace(char, "")
    return text


def fetch(url: str, *, referer: str, data: bytes | None = None) -> bytes:
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Referer": referer, "User-Agent": "crowd-now-seed/1.0"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        return response.read()


def load_places(path: Path | None) -> list[dict]:
    from openpyxl import load_workbook

    if path is None:
        path = Path("/tmp/crowd-now-places.xlsx")
        body = urllib.parse.urlencode(XLSX_FORM).encode()
        path.write_bytes(fetch(XLSX_URL, referer=XLSX_REFERER, data=body))
        print(f"장소 목록 내려받음: {path}")

    sheet = load_workbook(path, read_only=True, data_only=True)["장소목록"]
    places = []
    for category, _no, code, name, name_en in (
        row[:5] for row in sheet.iter_rows(values_only=True)
    ):
        if not code or not str(code).startswith("POI"):
            continue
        places.append(
            {
                "code": str(code).strip(),
                "name": str(name).strip(),
                "name_en": str(name_en).strip() if name_en else None,
                "category": str(category).strip(),
            }
        )
    return places


def load_coordinates(path: Path | None) -> dict[str, tuple[float, float]]:
    if path is None:
        query = urllib.parse.urlencode(
            {"page": 1, "category": "전체보기", "count": 300, "sort": ""}
        )
        payload = json.loads(fetch(f"{COORDS_URL}?{query}", referer=COORDS_REFERER))
        print(f"좌표 내려받음: {len(payload.get('row', []))}곳")
    else:
        payload = json.loads(path.read_text(encoding="utf-8"))

    # 이 API는 x가 위도, y가 경도다. 이름과 반대라 여기서 바로잡는다.
    return {
        normalize(row["area_nm"]): (float(row["x"]), float(row["y"]))
        for row in payload["row"]
    }


def tier_of(code: str, category: str) -> int:
    if code in TIER_1:
        return 1
    if code in TIER_3:
        return 3
    return 2


def build(xlsx: Path | None, coords: Path | None) -> dict:
    places = load_places(xlsx)
    coordinates = load_coordinates(coords)

    result, missing, unknown = [], [], []
    for place in places:
        category = CATEGORY.get(place["category"])
        if category is None:
            unknown.append(place["category"])
            continue
        point = coordinates.get(normalize(place["name"]))
        if point is None:
            missing.append(f"{place['code']} {place['name']}")
            continue
        lat, lng = point
        result.append(
            {
                "external_code": place["code"],
                "name": place["name"],
                "name_en": place["name_en"],
                "category": category,
                "lat": round(lat, 6),
                "lng": round(lng, 6),
                "tier": tier_of(place["code"], category),
            }
        )

    if unknown:
        raise SystemExit(f"알 수 없는 분류: {sorted(set(unknown))}")
    if missing:
        raise SystemExit(
            f"좌표를 찾지 못한 장소 {len(missing)}곳: {', '.join(missing[:5])}"
            " — 이름 표기가 바뀌었는지 확인하세요."
        )

    result.sort(key=lambda item: item["external_code"])
    return {"prototype": False, "region": REGION, "places": result}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, help="공식 장소 목록 엑셀. 생략하면 내려받는다")
    parser.add_argument("--coords", type=Path, help="좌표 JSON. 생략하면 API를 호출한다")
    parser.add_argument(
        "--output", type=Path, default=Path("backend/providers/seoul/places.json")
    )
    args = parser.parse_args()

    payload = build(args.xlsx, args.coords)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    tiers = {1: 0, 2: 0, 3: 0}
    for place in payload["places"]:
        tiers[place["tier"]] += 1
    print(f"저장: {args.output} ({len(payload['places'])}곳)")
    print(f"티어 1/2/3 = {tiers[1]}/{tiers[2]}/{tiers[3]}")
    if tiers[1] != 20:
        print(f"경고: 티어1이 20곳이 아닙니다({tiers[1]}곳). 국면 A 수집 대상과 어긋납니다.", file=sys.stderr)


if __name__ == "__main__":
    main()
