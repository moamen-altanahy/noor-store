"""Demo stores: a visitor tries the real app on a throwaway store of their own.

The rule here is a sandbox row, not a sandbox column. Every table in this app is already
scoped by user_id, so a demo visitor is simply a user row created for them: a real store,
with the eleven products and a short trading history seeded in, that nobody else can see
because every query already filters on the signed-in user.

That means the demo cannot leak into a real store and a real store cannot leak into the
demo without touching a single existing query. When the session ends, the user row is
deleted and its products, orders, invoices and entries go with it (ON DELETE CASCADE).

Cost is bounded on purpose: the demo user is created once per visit, expires after two
hours, is swept on the next start, and may place at most MAX_ORDERS orders.
"""
from datetime import datetime, timedelta
import secrets

import accounting
import seed as seed_data

DOMAIN = "demo.noor.local"
PREFIX = "demo-"
TTL_HOURS = 2
MAX_ORDERS = 15


def _email() -> str:
    return f"{PREFIX}{secrets.token_hex(8)}@{DOMAIN}"


def is_demo_email(email: str) -> bool:
    return bool(email) and email.startswith(PREFIX) and email.endswith("@" + DOMAIN)


def create(conn) -> int:
    """A fresh demo store: the eleven products, a month of orders and the ledger that follows them."""
    with accounting.transaction(conn):
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, store_name, created_at) VALUES (?, ?, ?, ?)",
            (_email(), "!", "متجر زائر · Visitor store", datetime.now().isoformat(timespec="seconds")),
        )
        user_id = cur.lastrowid
        seed_data.seed_store(conn, user_id)
        accounting.post_entry(
            conn, user_id, "2026-11-01", "رأس المال الافتتاحي للمتجر",
            [("1010", 480000, 0), ("3010", 0, 480000)], source_type="capital",
        )
        accounting.post_entry(
            conn, user_id, "2026-11-10", "شراء مخزون افتتاحي — أجهزة مطبخ",
            [("1030", 440000, 0), ("1010", 0, 440000)], source_type="stock_purchase",
        )
    for order in seed_data.STARTER_ORDERS:
        products = conn.execute(
            "SELECT id FROM products WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
        items = [{"product_id": products[pid - 1]["id"], "qty": qty} for pid, qty in order["items"]]
        result = accounting.place_order(
            conn, user_id, items, order["customer"], order["payment"],
            created_at=order["created_at"], status=order["status"],
        )
        if order["status"] == "delivered" and order["payment"] == "cod":
            accounting.post_entry(
                conn, user_id, order["created_at"][:10],
                "تحصيل فاتورة %s عند التسليم" % result["invoice_number"],
                [("1010", result["total"], 0), ("1020", 0, result["total"])],
                source_type="settlement", source_id=result["order_id"],
            )
        if order.get("cancel"):
            accounting.cancel_order(conn, user_id, result["order_id"])
    for date, memo, account, amount in seed_data.STARTER_EXPENSES:
        accounting.post_entry(
            conn, user_id, date, memo, [(account, amount, 0), ("1010", 0, amount)],
            source_type="expense",
        )
    return user_id


def sweep(conn) -> int:
    """Deletes demo stores older than the TTL. Their rows cascade with the user."""
    cutoff = (datetime.now() - timedelta(hours=TTL_HOURS)).isoformat(timespec="seconds")
    with conn:
        cur = conn.execute(
            "DELETE FROM users WHERE email LIKE ? AND email LIKE ? AND created_at < ?",
            (PREFIX + "%", "%@" + DOMAIN, cutoff),
        )
    return cur.rowcount or 0


def reset(conn, user_id: int) -> int:
    """Throws the visitor's store away and hands them a new one."""
    with conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return create(conn)


def orders_used(conn, user_id: int) -> int:
    """Orders the visitor placed, not the history the demo shipped with: the seeded orders
    all carry dates from before the store was created, so the cap only counts what they did."""
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM orders WHERE user_id = ?"
        " AND created_at >= (SELECT created_at FROM users WHERE id = ?)",
        (user_id, user_id),
    ).fetchone()
    return int(row["n"] if row else 0)


def can_order(conn, user_id: int) -> bool:
    return orders_used(conn, user_id) < MAX_ORDERS
