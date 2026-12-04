"""Order-to-invoice-to-journal engine for Noor Store.

One call to place_order() runs as a single SQLite transaction: the order, its
invoice, the stock movement and the double-entry journal lines are all written
together, or nothing is written at all.

All amounts are whole Egyptian pounds. Prices include 14% VAT.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import db as dbm

VAT_RATE = 0.14
VAT_DIVISOR = 1 + VAT_RATE
FREE_SHIPPING_FROM = 2000
SHIPPING_FEE = 60

CHART = [
    ("1010", "النقدية", "asset"),
    ("1020", "العملاء (مدينون)", "asset"),
    ("1030", "المخزون", "asset"),
    ("2010", "ضريبة القيمة المضافة المستحقة", "liability"),
    ("3010", "رأس المال", "equity"),
    ("4010", "إيرادات المبيعات", "revenue"),
    ("4020", "مردودات المبيعات", "revenue"),
    ("5010", "تكلفة البضاعة المباعة", "expense"),
    ("5020", "مصروفات الشحن والتوصيل", "expense"),
    ("5030", "مصروفات تشغيلية", "expense"),
]


class OrderError(Exception):
    """Raised when an order cannot be placed. Carries an HTTP-ish code."""

    def __init__(self, message, code="invalid", status=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


@contextmanager
def transaction(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except Exception:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def seed_chart(conn):
    conn.executemany(
        "INSERT OR IGNORE INTO accounts (code, name, type) VALUES (?, ?, ?)", CHART
    )


def post_entry(conn, user_id, entry_date, memo, lines, source_type, source_id=None):
    """Write one balanced journal entry. lines = [(code, debit, credit), ...]."""
    lines = [(c, int(d), int(k)) for c, d, k in lines if int(d) or int(k)]
    total_debit = sum(l[1] for l in lines)
    total_credit = sum(l[2] for l in lines)
    if total_debit != total_credit:
        raise ValueError(
            "unbalanced entry: debit %s != credit %s" % (total_debit, total_credit)
        )
    if total_debit == 0:
        raise ValueError("empty entry")
    seq = dbm.next_number(conn, user_id, "journal")
    number = "JE-%04d" % seq
    cur = conn.execute(
        "INSERT INTO journal_entries (user_id, number, entry_date, memo, source_type,"
        " source_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            user_id,
            number,
            entry_date,
            memo,
            source_type,
            source_id,
            datetime.now().isoformat(timespec="seconds"),
        ),
    )
    entry_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO journal_lines (entry_id, account_code, debit, credit) VALUES (?, ?, ?, ?)",
        [(entry_id, code, d, k) for code, d, k in lines],
    )
    return {"id": entry_id, "number": number}


def split_vat(total):
    """VAT contained in a tax-inclusive total, rounded to the nearest pound."""
    vat = round(total * VAT_RATE / VAT_DIVISOR)
    return vat


def shipping_for(subtotal):
    return 0 if subtotal >= FREE_SHIPPING_FROM else SHIPPING_FEE


def upsert_customer(conn, user_id, name, phone, city):
    name = (name or "").strip()
    phone = (phone or "").strip()
    city = (city or "").strip()
    if not name:
        raise OrderError("اسم العميل مطلوب", "customer_name")
    if not phone:
        raise OrderError("رقم الموبايل مطلوب", "customer_phone")
    row = conn.execute(
        "SELECT id FROM customers WHERE user_id = ? AND phone = ?", (user_id, phone)
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE customers SET name = ?, city = ? WHERE id = ?",
            (name, city or row["city"], row["id"]),
        )
        return row["id"]
    cur = conn.execute(
        "INSERT INTO customers (user_id, name, phone, city, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, name, phone, city, datetime.now().isoformat(timespec="seconds")),
    )
    return cur.lastrowid


def place_order(conn, user_id, items, customer, payment_method, created_at=None,
                status="pending"):
    """Create order + items + invoice + journal lines + stock movement atomically.

    items: [{"product_id": int, "qty": int}, ...]
    customer: {"name": str, "phone": str, "city": str}
    """
    if payment_method not in ("cod", "card"):
        raise OrderError("طريقة دفع غير معروفة", "payment")
    if not items:
        raise OrderError("السلة فاضية", "empty_cart")

    wanted = {}
    for item in items:
        try:
            pid = int(item.get("product_id"))
            qty = int(item.get("qty", 0))
        except (TypeError, ValueError):
            raise OrderError("بيانات المنتج غير صحيحة", "item")
        if qty <= 0:
            raise OrderError("الكمية لازم تكون أكبر من صفر", "item")
        wanted[pid] = wanted.get(pid, 0) + qty

    with transaction(conn):
        products = []
        for pid, qty in wanted.items():
            row = conn.execute(
                "SELECT * FROM products WHERE id = ? AND user_id = ? AND active = 1",
                (pid, user_id),
            ).fetchone()
            if row is None:
                raise OrderError("المنتج غير موجود", "product")
            if row["stock"] < qty:
                raise OrderError(
                    "المتاح من «%s» %d قطعة فقط" % (row["name"], row["stock"]),
                    "stock",
                    409,
                )
            products.append((row, qty))

        subtotal = sum(row["price"] * qty for row, qty in products)
        shipping = shipping_for(subtotal)
        total = subtotal + shipping
        vat = split_vat(total)
        cogs = sum(row["cost"] * qty for row, qty in products)

        customer_id = upsert_customer(
            conn, user_id, customer.get("name"), customer.get("phone"), customer.get("city")
        )
        stamp = created_at or datetime.now().isoformat(timespec="seconds")
        seq = dbm.next_number(conn, user_id, "order")
        number = "INV-%d" % (1000 + seq)
        cur = conn.execute(
            "INSERT INTO orders (user_id, number, customer_id, status, payment_method,"
            " subtotal, shipping, vat, total, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, number, customer_id, status, payment_method, subtotal, shipping,
             vat, total, stamp),
        )
        order_id = cur.lastrowid

        for row, qty in products:
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, product_name, category,"
                " qty, unit_price, unit_cost) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (order_id, row["id"], row["name"], row["category"], qty,
                 row["price"], row["cost"]),
            )
            moved = conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ? AND user_id = ?"
                " AND stock >= ?",
                (qty, row["id"], user_id, qty),
            )
            if moved.rowcount != 1:
                raise OrderError(
                    "المخزون اتغير أثناء إتمام الطلب — حاول تاني", "stock", 409
                )

        inv_seq = dbm.next_number(conn, user_id, "invoice")
        invoice_number = "INV-%d" % (1000 + inv_seq)
        conn.execute(
            "INSERT INTO invoices (user_id, order_id, number, issued_at, subtotal,"
            " shipping, vat, total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, order_id, invoice_number, stamp, subtotal, shipping, vat, total),
        )

        debit_account = "1010" if payment_method == "card" else "1020"
        entry = post_entry(
            conn,
            user_id,
            stamp[:10],
            "بيع — فاتورة %s — %s" % (invoice_number, customer.get("name", "").strip()),
            [
                (debit_account, total, 0),
                ("4010", 0, total - vat),
                ("2010", 0, vat),
                ("5010", cogs, 0),
                ("1030", 0, cogs),
            ],
            source_type="order",
            source_id=order_id,
        )

    return {
        "order_id": order_id,
        "order_number": number,
        "invoice_id": None,
        "invoice_number": invoice_number,
        "journal_entry": entry["number"],
        "subtotal": subtotal,
        "shipping": shipping,
        "vat": vat,
        "total": total,
        "cogs": cogs,
        "status": status,
        "created_at": stamp,
        "items": [
            {"name": row["name"], "qty": qty, "line_total": row["price"] * qty}
            for row, qty in products
        ],
    }


def cancel_order(conn, user_id, order_id):
    """Cancel an order: restock items and post a reversing journal entry."""
    with transaction(conn):
        order = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)
        ).fetchone()
        if order is None:
            raise OrderError("الطلب غير موجود", "not_found", 404)
        if order["status"] == "cancelled":
            raise OrderError("الطلب ملغي بالفعل", "cancelled", 409)

        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (order_id,)
        ).fetchall()
        cogs = sum(i["unit_cost"] * i["qty"] for i in items)
        for item in items:
            conn.execute(
                "UPDATE products SET stock = stock + ? WHERE id = ? AND user_id = ?",
                (item["qty"], item["product_id"], user_id),
            )
        conn.execute(
            "UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,)
        )

        invoice = conn.execute(
            "SELECT * FROM invoices WHERE order_id = ?", (order_id,)
        ).fetchone()
        account = "1010" if order["payment_method"] == "card" else "1020"
        entry = post_entry(
            conn,
            user_id,
            datetime.now().date().isoformat(),
            "إلغاء فاتورة %s — إرجاع إيراد ومخزون" % invoice["number"],
            [
                ("4020", order["total"] - order["vat"], 0),
                ("2010", order["vat"], 0),
                (account, 0, order["total"]),
                ("1030", cogs, 0),
                ("5010", 0, cogs),
            ],
            source_type="order_cancel",
            source_id=order_id,
        )
    return {"order_id": order_id, "journal_entry": entry["number"]}


def mark_delivered(conn, user_id, order_id):
    """Deliver a cash-on-delivery order and settle the receivable into cash."""
    with transaction(conn):
        order = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id)
        ).fetchone()
        if order is None:
            raise OrderError("الطلب غير موجود", "not_found", 404)
        if order["status"] == "cancelled":
            raise OrderError("الطلب ملغي", "cancelled", 409)
        if order["status"] == "delivered":
            raise OrderError("الطلب متسلم بالفعل", "delivered", 409)
        conn.execute("UPDATE orders SET status = 'delivered' WHERE id = ?", (order_id,))
        invoice = conn.execute(
            "SELECT number FROM invoices WHERE order_id = ?", (order_id,)
        ).fetchone()
        if order["payment_method"] == "cod":
            entry = post_entry(
                conn,
                user_id,
                datetime.now().date().isoformat(),
                "تحصيل فاتورة %s عند التسليم" % invoice["number"],
                [("1010", order["total"], 0), ("1020", 0, order["total"])],
                source_type="settlement",
                source_id=order_id,
            )
            return {"journal_entry": entry["number"]}
    return {"journal_entry": None}


def trial_balance(conn, user_id):
    rows = conn.execute(
        """
        SELECT a.code, a.name, a.type,
               COALESCE(SUM(l.debit), 0)  AS debit,
               COALESCE(SUM(l.credit), 0) AS credit
        FROM journal_lines l
        JOIN journal_entries e ON e.id = l.entry_id
        JOIN accounts a ON a.code = l.account_code
        WHERE e.user_id = ?
        GROUP BY a.code, a.name, a.type
        ORDER BY a.code
        """,
        (user_id,),
    ).fetchall()
    out = []
    for r in rows:
        raw = r["debit"] - r["credit"]
        debit_side = r["type"] in ("asset", "expense")
        balance = raw if debit_side else -raw
        out.append(
            {
                "code": r["code"],
                "name": r["name"],
                "type": r["type"],
                "debit": r["debit"],
                "credit": r["credit"],
                "balance": balance,
                "side": "مدين" if debit_side else "دائن",
            }
        )
    return out


def account_balance(conn, user_id, code):
    row = conn.execute(
        """
        SELECT COALESCE(SUM(l.debit), 0) - COALESCE(SUM(l.credit), 0) AS bal
        FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id
        WHERE e.user_id = ? AND l.account_code = ?
        """,
        (user_id, code),
    ).fetchone()
    return row["bal"] if row else 0


def summary(conn, user_id):
    """Store figures computed from the database, never from constants."""
    revenue = -account_balance(conn, user_id, "4010") - account_balance(conn, user_id, "4020")
    cogs = account_balance(conn, user_id, "5010")
    expenses = account_balance(conn, user_id, "5020") + account_balance(conn, user_id, "5030")
    vat_due = -account_balance(conn, user_id, "2010")
    cash = account_balance(conn, user_id, "1010")
    receivable = account_balance(conn, user_id, "1020")
    inventory_value = account_balance(conn, user_id, "1030")
    gross_profit = revenue - cogs
    net_profit = gross_profit - expenses
    order_row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(AVG(total), 0) AS avg_total FROM orders"
        " WHERE user_id = ? AND status != 'cancelled'",
        (user_id,),
    ).fetchone()
    stock_row = conn.execute(
        "SELECT COALESCE(SUM(stock), 0) AS units, COALESCE(SUM(stock * cost), 0) AS value"
        " FROM products WHERE user_id = ? AND active = 1",
        (user_id,),
    ).fetchone()
    return {
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gross_profit,
        "expenses": expenses,
        "net_profit": net_profit,
        "margin": (net_profit / revenue * 100) if revenue else 0,
        "vat_due": vat_due,
        "cash": cash,
        "receivable": receivable,
        "inventory_book": inventory_value,
        "orders": order_row["n"],
        "avg_order": round(order_row["avg_total"]),
        "stock_units": stock_row["units"],
        "stock_value": stock_row["value"],
    }


AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def monthly_revenue(conn, user_id):
    rows = conn.execute(
        """
        SELECT substr(o.created_at, 1, 7) AS month, SUM(o.total) AS total
        FROM orders o
        WHERE o.user_id = ? AND o.status != 'cancelled'
        GROUP BY month ORDER BY month
        """,
        (user_id,),
    ).fetchall()
    out = []
    for r in rows:
        try:
            month_no = int(r["month"][5:7])
            label = AR_MONTHS[month_no - 1]
        except (TypeError, ValueError, IndexError):
            label = r["month"]
        out.append({"month": r["month"], "label": label, "total": r["total"]})
    return out


def category_revenue(conn, user_id):
    rows = conn.execute(
        """
        SELECT i.category AS category, SUM(i.qty * i.unit_price) AS total
        FROM order_items i
        JOIN orders o ON o.id = i.order_id
        WHERE o.user_id = ? AND o.status != 'cancelled'
        GROUP BY i.category ORDER BY total DESC
        """,
        (user_id,),
    ).fetchall()
    return [{"category": r["category"], "total": r["total"]} for r in rows]
