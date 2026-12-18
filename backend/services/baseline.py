"""현재 관측을 같은 요일·시간대의 평소와 비교한다.

추정 인구는 범위로 오므로 한산은 범위의 위쪽, 붐빔은 아래쪽이 평소에서 충분히 벗어날 때만 판정한다.
출처의 범위는 계단처럼 끊긴다(예: 1,000~1,500명). 한 칸 내려가면 비율이 정확히 80%가 되므로
경계는 포함하지 않는다. 소규모 장소에서 수백 명 차이로 판정이 바뀌지 않도록 최소 인원 차이도 둔다.
"""

from datetime import datetime

from backend.api.schemas import Baseline
from backend.domain.holidays import is_holiday
from backend.domain.time import KST

MIN_WEEKS = 4
QUIETER_AT = 0.8
BUSIER_AT = 1.2
MIN_GAP = 500
#: 주별 대표값의 사분위 범위가 중앙값의 이 비율을 넘으면 특별한 주의 영향이 크다고 보고 보류한다.
MAX_SPREAD = 0.5


def compare(row: dict, observed_at: datetime | None, *, available: bool) -> Baseline | None:
    """`row`에는 관측(`ppltn_min`, `ppltn_max`)과 기준선(`baseline_*`) 열이 함께 있다."""
    median = row.get("baseline_median_ppltn")
    weeks = row.get("baseline_weeks") or 0
    if not available or observed_at is None or not median or weeks < MIN_WEEKS:
        return None
    if is_holiday(observed_at.astimezone(KST).date()):
        return None
    p25, p75 = row.get("baseline_p25_ppltn"), row.get("baseline_p75_ppltn")
    if p25 is None or p75 is None or p75 - p25 > MAX_SPREAD * median:
        return None
    low, high = row.get("ppltn_min"), row.get("ppltn_max")
    if low is None or high is None:
        return None
    if high < QUIETER_AT * median and median - high >= MIN_GAP:
        relative = "quieter"
    elif low > BUSIER_AT * median and low - median >= MIN_GAP:
        relative = "busier"
    else:
        relative = "similar"
    level = row.get("baseline_avg_level")
    return Baseline(
        avg_level=float(level) if level is not None else None,
        median_ppltn=median,
        relative=relative,
        sample_count=weeks,
    )
