"""예보 검증 지표.

같은 시점에 볼 수 있었던 '최근 관측을 그대로 쓰는 방법'과 예보를 같은 표본에서 비교한다.
둘 다 있고 대상 시각의 관측도 있는 경우만 정확도 계산에 넣고, 나머지는 누락률로 따로 센다.
"""

from dataclasses import asdict, dataclass

CALM = 1
BUSY_FROM = 3  # '약간 붐빔' 이상


@dataclass(frozen=True, slots=True)
class LeadReport:
    lead_minutes: int
    targets: int
    observed: int
    forecast_missing: int
    persisted_missing: int
    paired: int
    forecast_hits: int
    persisted_hits: int
    forecast_calm: int
    forecast_calm_busy: int
    persisted_calm: int
    persisted_calm_busy: int

    @property
    def observation_missing_rate(self) -> float | None:
        return _rate(self.targets - self.observed, self.targets)

    @property
    def forecast_missing_rate(self) -> float | None:
        return _rate(self.forecast_missing, self.observed)

    @property
    def persisted_missing_rate(self) -> float | None:
        return _rate(self.persisted_missing, self.observed)

    @property
    def forecast_accuracy(self) -> float | None:
        return _rate(self.forecast_hits, self.paired)

    @property
    def persisted_accuracy(self) -> float | None:
        return _rate(self.persisted_hits, self.paired)

    @property
    def forecast_calm_miss_rate(self) -> float | None:
        """'여유'로 안내했는데 실제 '약간 붐빔' 이상이었던 비율."""
        return _rate(self.forecast_calm_busy, self.forecast_calm)

    @property
    def persisted_calm_miss_rate(self) -> float | None:
        return _rate(self.persisted_calm_busy, self.persisted_calm)

    def as_dict(self) -> dict:
        rates = {
            name: getattr(self, name)
            for name in (
                "observation_missing_rate",
                "forecast_missing_rate",
                "persisted_missing_rate",
                "forecast_accuracy",
                "persisted_accuracy",
                "forecast_calm_miss_rate",
                "persisted_calm_miss_rate",
            )
        }
        return asdict(self) | rates


def _rate(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def summarize(rows: list[dict], leads: list[int]) -> list[LeadReport]:
    reports = []
    for lead in leads:
        selected = [row for row in rows if row["lead_minutes"] == lead]
        observed = [row for row in selected if row["actual_level"] is not None]
        paired = [
            row
            for row in observed
            if row["forecast_level"] is not None and row["persisted_level"] is not None
        ]
        forecast_calm = [row for row in paired if row["forecast_level"] == CALM]
        persisted_calm = [row for row in paired if row["persisted_level"] == CALM]
        reports.append(
            LeadReport(
                lead_minutes=lead,
                targets=len(selected),
                observed=len(observed),
                forecast_missing=sum(row["forecast_level"] is None for row in observed),
                persisted_missing=sum(row["persisted_level"] is None for row in observed),
                paired=len(paired),
                forecast_hits=sum(row["forecast_level"] == row["actual_level"] for row in paired),
                persisted_hits=sum(row["persisted_level"] == row["actual_level"] for row in paired),
                forecast_calm=len(forecast_calm),
                forecast_calm_busy=sum(row["actual_level"] >= BUSY_FROM for row in forecast_calm),
                persisted_calm=len(persisted_calm),
                persisted_calm_busy=sum(row["actual_level"] >= BUSY_FROM for row in persisted_calm),
            )
        )
    return reports


def _percent(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:.1f}%"


def format_table(reports: list[LeadReport]) -> str:
    header = (
        "선행  대상  관측누락  예보누락  비교표본  예보일치  관측유지일치  "
        "예보'여유'→붐빔  관측유지'여유'→붐빔"
    )
    lines = [header]
    for item in reports:
        lines.append(
            f"{item.lead_minutes:>3}분 {item.targets:>5} {_percent(item.observation_missing_rate):>8} "
            f"{_percent(item.forecast_missing_rate):>8} {item.paired:>8} "
            f"{_percent(item.forecast_accuracy):>8} {_percent(item.persisted_accuracy):>11} "
            f"{_percent(item.forecast_calm_miss_rate):>8} ({item.forecast_calm_busy}/{item.forecast_calm}) "
            f"{_percent(item.persisted_calm_miss_rate):>8} ({item.persisted_calm_busy}/{item.persisted_calm})"
        )
    return "\n".join(lines)
