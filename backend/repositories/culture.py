from dataclasses import astuple
from datetime import datetime

from backend.db import Database
from backend.providers.seoul.culture import CultureEvent

_COLUMNS = (
    "cultcode, title, category, district, place, target, fee, is_free, hours, period_text, "
    "starts_on, ends_on, lat, lng, org_url, image_url"
)


class CultureRepository:
    def __init__(self, database: Database):
        self.database = database

    def replace(self, events: list[CultureEvent], fetched_at: datetime) -> int:
        """한 번에 받은 전체 목록으로 바꾼다. 실패하면 이전 목록이 그대로 남는다."""
        unique = {event.cultcode: event for event in events}
        with self.database.connection() as connection, connection.transaction():
            connection.execute("DELETE FROM crowd_now.culture_events")
            with connection.cursor() as cursor:
                cursor.executemany(
                    f"""INSERT INTO crowd_now.culture_events ({_COLUMNS}, fetched_at)
                        VALUES ({", ".join(["%s"] * 17)})""",
                    [(*astuple(event), fetched_at) for event in unique.values()],
                )
        return len(unique)
