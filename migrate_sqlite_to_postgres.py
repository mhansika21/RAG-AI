"""Import the legacy SQLite database into an empty PostgreSQL database."""
import argparse
import sqlite3
from pathlib import Path

from psycopg import sql
from database import get_connection, init_db

TABLES = ("users", "sessions", "documents", "chat_sessions", "queries",
          "retrievals", "feedback", "document_outline")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to the legacy logs.db")
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    init_db()
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as old, get_connection() as new:
        old.row_factory = sqlite3.Row
        available = {r[0] for r in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in TABLES:
            count = new.execute(sql.SQL("SELECT COUNT(*) AS n FROM {}").format(sql.Identifier(table))).fetchone()["n"]
            if count:
                raise RuntimeError(f"Target table {table} is not empty. Use a new database.")
        for table in TABLES:
            if table not in available:
                continue
            columns = [r["column_name"] for r in new.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = %s",
                (table,),
            )]
            old_columns = {r["name"] for r in old.execute(f'PRAGMA table_info("{table}")')}
            columns = [c for c in columns if c in old_columns]
            if not columns:
                continue
            rows = old.execute(f'SELECT * FROM "{table}"').fetchall()
            statement = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)),
                sql.SQL(", ").join(sql.Placeholder() for _ in columns),
            )
            with new.cursor() as cursor:
                cursor.executemany(statement, [tuple(row[c] for c in columns) for row in rows])
            if rows:
                new.execute(
                    sql.SQL("SELECT setval(pg_get_serial_sequence(%s, 'id'), (SELECT MAX(id) FROM {}), true)").format(sql.Identifier(table)),
                    (table,),
                )
            print(f"{table}: {len(rows)} rows")
    print("Import complete. The SQLite file was left unchanged.")


if __name__ == "__main__":
    main()
