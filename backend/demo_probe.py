"""A real transaction that fails on purpose, so a visitor can watch a rollback instead of reading about one.

The probe inserts a product row, raises immediately after the insert, rolls back, and reports the row
count before and after. If the rollback had not worked, the two numbers would differ.
"""
from db import connect

PROBE = ("demo probe", "demo probe", 1, 1)


def rollback_probe(path):
    conn = connect(path)
    try:
        def count():
            return conn.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]

        before = count()
        failed = None
        try:
            conn.execute("BEGIN")
            conn.execute(
                "INSERT INTO products (user_id, name, category, price, cost) VALUES (?, ?, ?, ?, ?)",
                (1, PROBE[0], PROBE[1], PROBE[2], PROBE[3]),
            )
            raise RuntimeError("the demo fails on purpose, right after the insert")
        except RuntimeError as exc:
            failed = str(exc)
            conn.execute("ROLLBACK")
        after = count()
        return {
            "table": "products",
            "before": before,
            "after": after,
            "inserted": False,
            "error": failed,
            "note": "a real transaction: the insert ran, then failed, then rolled back",
        }
    finally:
        conn.close()
