from pathlib import Path

from psycopg import Connection

from backend.config import ROOT

MIGRATIONS = ROOT / "backend" / "migrations"


def migrate(connection: Connection, directory: Path = MIGRATIONS) -> list[str]:
    connection.execute("CREATE SCHEMA IF NOT EXISTS crowd_now")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS crowd_now.schema_migrations (
               version text PRIMARY KEY,
               applied_at timestamptz NOT NULL DEFAULT now()
           )"""
    )
    applied = {
        row["version"]
        for row in connection.execute("SELECT version FROM crowd_now.schema_migrations").fetchall()
    }
    completed: list[str] = []
    for path in sorted(directory.glob("[0-9][0-9][0-9][0-9]_*.sql")):
        if path.stem in applied:
            continue
        connection.execute(path.read_text(encoding="utf-8"))
        connection.execute(
            "INSERT INTO crowd_now.schema_migrations (version) VALUES (%s)",
            (path.stem,),
        )
        completed.append(path.stem)
    return completed
