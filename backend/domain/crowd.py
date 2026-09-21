from datetime import datetime, timedelta

CROWD_LEVELS = {"여유": 1, "보통": 2, "약간 붐빔": 3, "붐빔": 4}
TRAFFIC_LEVELS = {"원활": 1, "서행": 2, "정체": 3}


def crowd_level(label: str | None) -> int | None:
    return CROWD_LEVELS.get((label or "").strip())


def traffic_level(label: str | None) -> int | None:
    return TRAFFIC_LEVELS.get((label or "").strip())


#: 관측 시각이 이만큼 지나면 값이 있어도 쓸 수 없는 것으로 본다.
UNAVAILABLE_AFTER = timedelta(minutes=120)


def freshness_status(
    observed_at: datetime | None,
    collected_at: datetime | None,
    now: datetime,
    interval: timedelta,
) -> str:
    """신선도는 '우리가 제때 받아왔는가'로 판정한다.

    출처는 인구 추정을 관측 시각보다 30분쯤 지나서 공개한다. 이 지연은 우리가
    얼마나 자주 부르든 줄지 않으므로 관측 시각으로 판정하면, 주기를 짧게 할수록
    모든 장소가 stale이 되는 뒤집힌 결과가 나온다. 관측 시각은 화면에
    "N분 전"으로 그대로 보여 주고, 판정은 수집 시각으로 한다.

    출처가 응답은 하면서 값을 갱신하지 않는 경우는 수집 시각으로 잡히지 않는다.
    그래서 관측 시각이 `UNAVAILABLE_AFTER`를 넘으면 수집과 무관하게 버린다.
    """
    if observed_at is None or now - observed_at > UNAVAILABLE_AFTER:
        return "unavailable"
    if now - (collected_at or observed_at) > interval * 2:
        return "stale"
    return "fresh"
