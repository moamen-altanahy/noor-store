"""Copy a Noor Store SQLite database into Postgres, schema and rows, and say how many rows moved.

Run it where the SQLite file lives (the PythonAnywhere console) with DATABASE_URL set:

    DATABASE_URL=postgres://... python3 scripts/migrate_to_postgres.py instance/noor.db

It is idempotent for an empty target and refuses to run into a target that already has rows,
so a half-run migration cannot double every product. The row counts it prints are the evidence
the status page quotes: a migrated database is a number, not a claim.
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import db as dbm  # noqa: E402

# Parent tables first: the foreign keys are real, so order is not cosmetic.
TABLES = ["users", "products", "customers", "orders", "order_items", "journal_entries",
          "journal_lines", "counters"]


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("NOOR_DB", "instance/noor.db")
    if not dbm.using_postgres():
        raise SystemExit("DATABASE_URL is not set to a postgres:// URL, so there is nothing to migrate into")
    src = sqlite3.connect(source)
    src.row_factory = sqlite3.Row

    target = dbm.connect()
    try:
        dbm.init_db()
        counts = {}
        for table in TABLES:
            existing = target.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]
            if existing:
                raise SystemExit(f"{table} already has {existing} rows in the target; refusing to duplicate them")
        for table in TABLES:
            rows = src.execute(f"SELECT * FROM {table}").fetchall()
            if not rows:
                counts[table] = 0
                continue
            cols = rows[0].keys()
            placeholders = ",".join(["?"] * len(cols))
            sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})"
            for r in rows:
                target.execute(sql, tuple(r[c] for c in cols))
            counts[table] = len(rows)
        total = sum(counts.values())
        print("migrated rows:", total)
        for t, n in counts.items():
            print(f"  {t}: {n}")
    finally:
        target.close()
        src.close()


if __name__ == "__main__":
    main()
