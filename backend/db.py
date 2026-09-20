from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from backend.config import Settings


class DatabaseNotConfigured(RuntimeError):
    pass


class Database:
    def __init__(self, dsn: str, *, min_size: int = 1, max_size: int = 5):
        if not dsn:
            raise DatabaseNotConfigured("DATABASE_URL을 설정해 주세요")
        self.pool = ConnectionPool(
            conninfo=dsn,
            min_size=min_size,
            max_size=max_size,
            open=False,
            kwargs={"row_factory": dict_row},
            configure=self._configure,
        )

    @staticmethod
    def _configure(connection: Connection) -> None:
        connection.execute("SET search_path TO crowd_now, public")
        connection.commit()

    def open(self) -> None:
        self.pool.open(wait=True)

    def close(self) -> None:
        self.pool.close()

    @contextmanager
    def connection(self) -> Iterator[Connection]:
        with self.pool.connection() as connection:
            yield connection


def from_settings(settings: Settings | None = None, **kwargs: int) -> Database:
    return Database((settings or Settings()).database_dsn, **kwargs)
