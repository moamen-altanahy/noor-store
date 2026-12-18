"""Seed data: the eleven products of the store and a starter store with
orders and a small ledger.
"""
from datetime import datetime

import accounting

PRODUCTS = [
    {"name": "قلاية هوائية ديجيتال 5.5 لتر", "category": "مطبخ", "price": 3499,
     "old_price": 4299, "cost": 2100, "stock": 24, "rating": 4.9, "image": "p1.jpg",
     "description": "قلي صحي بملعقة زيت واحدة، شاشة لمس و8 برامج طبخ جاهزة."},
    {"name": "خلاط احترافي 1500 واط مع مطحنة", "category": "مطبخ", "price": 1899,
     "old_price": 2399, "cost": 1150, "stock": 31, "rating": 4.7, "image": "p2.jpg",
     "description": "دورق زجاجي 1.8 لتر وشفرات ستانلس لتكسير الثلج والعصائر."},
    {"name": "ماكينة إسبريسو 19 بار ستانلس", "category": "مطبخ", "price": 7499,
     "old_price": 8999, "cost": 4800, "stock": 12, "rating": 4.8, "image": "p3.jpg",
     "description": "ضغط 19 بار ومبخرة حليب لعمل الكابتشينو واللاتيه في البيت."},
    {"name": "عجانة ستاند 6.5 لتر — أحمر", "category": "مطبخ", "price": 5299,
     "old_price": 6199, "cost": 3400, "stock": 15, "rating": 4.8, "image": "p4.jpg",
     "description": "حلة ستانلس و3 ملحقات للعجن والخفق والتقليب، 10 سرعات."},
    {"name": "غلاية كهربائية ستانلس 1.7 لتر", "category": "مطبخ", "price": 899,
     "old_price": 1150, "cost": 520, "stock": 40, "rating": 4.6, "image": "p5.jpg",
     "description": "غليان سريع 2200 واط وإيقاف تلقائي وحماية من التشغيل الجاف."},
    {"name": "فرن كهربائي 45 لتر بشواية", "category": "مطبخ", "price": 4299,
     "old_price": 4999, "cost": 2750, "stock": 9, "rating": 4.5, "image": "p6.jpg",
     "description": "مروحة توزيع حرارة ومؤقت 60 دقيقة وإضاءة داخلية."},
    {"name": "مكنسة روبوت ذكية بالليزر", "category": "منزل", "price": 8999,
     "old_price": 10999, "cost": 5900, "stock": 8, "rating": 4.7, "image": "p7.jpg",
     "description": "رسم خريطة للشقة وتحكم من الموبايل وشفط قوي 2700Pa."},
    {"name": "مكواة بخار سيراميك 2400 واط", "category": "منزل", "price": 649,
     "old_price": 820, "cost": 380, "stock": 35, "rating": 4.4, "image": "p8.jpg",
     "description": "قاعدة سيراميك وبخار عمودي للستائر ونظام منع التنقيط."},
    {"name": "سماعات رأس لاسلكية بعزل ضوضاء", "category": "إلكترونيات", "price": 2499,
     "old_price": 3199, "cost": 1500, "stock": 22, "rating": 4.8, "image": "p9.jpg",
     "description": "بطارية 60 ساعة وبلوتوث 5.3 ومايك واضح للمكالمات."},
    {"name": "سماعات أذن لاسلكية بشاشة شحن", "category": "إلكترونيات", "price": 1299,
     "old_price": 1699, "cost": 720, "stock": 48, "rating": 4.6, "image": "p10.jpg",
     "description": "علبة شحن بشاشة ديجيتال ومقاومة عرق وبلوتوث سريع الاقتران."},
    {"name": "ساعة ذكية بشاشة أموليد", "category": "إلكترونيات", "price": 3999,
     "old_price": 4799, "cost": 2400, "stock": 18, "rating": 4.7, "image": "p11.jpg",
     "description": "قياس نبض القلب والأكسجين ومكالمات بلوتوث وبطارية 10 أيام."},
]

STARTER_LOGIN = {"email": "owner@noorstore.app", "password": "NoorStore2026"}

# The first release shipped the starter store under an address we no longer use.
LEGACY_LOGIN = {"email": "demo@noorstore.app", "password": "NoorDemo2026"}

# One leftover row from an early continuity check carried a name no customer has.
LEGACY_CUSTOMER_NAME = "\u0627\u062e\u062a\u0628\u0627\u0631 \u0627\u0633\u062a\u0645\u0631\u0627\u0631\u064a\u0629"
CLEAN_CUSTOMER_NAME = "\u0647\u0628\u0629 \u0633\u0645\u064a\u0631"

STARTER_ORDERS = [
    {"customer": {"name": "سارة محمود", "phone": "01001234567", "city": "القاهرة"},
     "items": [(1, 1)], "payment": "cod", "status": "delivered",
     "created_at": "2026-11-25T12:40:00"},
    {"customer": {"name": "كريم عادل", "phone": "01012345678", "city": "الجيزة"},
     "items": [(9, 1), (10, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-24T18:05:00"},
    {"customer": {"name": "منى الشاذلي", "phone": "01123456789", "city": "الإسكندرية"},
     "items": [(4, 1)], "payment": "cod", "status": "shipped",
     "created_at": "2026-11-24T10:20:00"},
    {"customer": {"name": "عمر فاروق", "phone": "01234567890", "city": "المنصورة"},
     "items": [(7, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-23T16:15:00"},
    {"customer": {"name": "هبة رضوان", "phone": "01098765432", "city": "القاهرة"},
     "items": [(2, 1), (5, 2)], "payment": "cod", "status": "delivered",
     "created_at": "2026-11-22T09:30:00"},
    {"customer": {"name": "يوسف حمدي", "phone": "01287654321", "city": "طنطا"},
     "items": [(11, 1)], "payment": "cod", "status": "shipped",
     "created_at": "2026-11-21T20:10:00"},
    {"customer": {"name": "مصطفى كامل", "phone": "01033344455", "city": "القاهرة"},
     "items": [(3, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-20T13:25:00"},
    {"customer": {"name": "دينا سمير", "phone": "01144455566", "city": "الجيزة"},
     "items": [(6, 1), (8, 1)], "payment": "cod", "status": "delivered",
     "created_at": "2026-11-19T19:45:00"},
    {"customer": {"name": "أحمد فتحي", "phone": "01255566677", "city": "الإسكندرية"},
     "items": [(1, 1), (5, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-18T11:05:00"},
    {"customer": {"name": "نورهان علي", "phone": "01066677788", "city": "المنصورة"},
     "items": [(10, 2), (8, 1)], "payment": "cod", "status": "delivered",
     "created_at": "2026-11-16T17:50:00"},
    {"customer": {"name": "محمود حسن", "phone": "01177788899", "city": "أسيوط"},
     "items": [(7, 1)], "payment": "cod", "status": "shipped",
     "created_at": "2026-11-14T14:30:00"},
    {"customer": {"name": "سلمى إبراهيم", "phone": "01288899900", "city": "القاهرة"},
     "items": [(3, 1), (2, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-12T10:15:00"},
    {"customer": {"name": "طارق عبد الله", "phone": "01099900011", "city": "طنطا"},
     "items": [(4, 1), (6, 1)], "payment": "cod", "status": "delivered",
     "created_at": "2026-11-09T21:00:00"},
    {"customer": {"name": "إيمان فؤاد", "phone": "01100011122", "city": "الجيزة"},
     "items": [(11, 1), (9, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-06T12:35:00"},
    {"customer": {"name": "خالد منير", "phone": "01211122233", "city": "القاهرة"},
     "items": [(1, 1), (3, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-12-02T15:20:00"},
    {"customer": {"name": "ميادة سامي", "phone": "01022233344", "city": "الإسكندرية"},
     "items": [(5, 2), (8, 1), (10, 1)], "payment": "cod", "status": "shipped",
     "created_at": "2026-12-03T09:10:00"},
    {"customer": {"name": "عمرو زكي", "phone": "01133344455", "city": "القاهرة"},
     "items": [(7, 1)], "payment": "card", "status": "shipped", "cancel": True,
     "created_at": "2026-12-03T11:45:00"},
    {"customer": {"name": "رامي جمال", "phone": "01222233344", "city": "القاهرة"},
     "items": [(3, 1), (7, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-11-30T14:05:00"},
    {"customer": {"name": "هند مصطفى", "phone": "01044455577", "city": "الجيزة"},
     "items": [(4, 1), (1, 1)], "payment": "cod", "status": "delivered",
     "created_at": "2026-12-01T10:40:00"},
    {"customer": {"name": "شريف عادل", "phone": "01155566688", "city": "الإسكندرية"},
     "items": [(2, 2), (5, 1)], "payment": "card", "status": "delivered",
     "created_at": "2026-12-02T09:25:00"},
    {"customer": {"name": "لمياء فتحي", "phone": "01266677799", "city": "المنصورة"},
     "items": [(9, 1), (11, 1)], "payment": "cod", "status": "shipped",
     "created_at": "2026-12-02T18:30:00"},
    {"customer": {"name": "أيمن صلاح", "phone": "01077788800", "city": "طنطا"},
     "items": [(6, 1), (8, 2)], "payment": "card", "status": "delivered",
     "created_at": "2026-12-03T12:15:00"},
    {"customer": {"name": "نجلاء حسن", "phone": "01188899911", "city": "القاهرة"},
     "items": [(7, 1)], "payment": "cod", "status": "shipped",
     "created_at": "2026-12-03T17:55:00"},
]

STARTER_EXPENSES = [
    ("2026-11-01", "إيجار المخزن والمعرض — نوفمبر", "5030", 12000),
    ("2026-11-05", "رواتب فريق المبيعات والتوصيل", "5030", 9500),
    ("2026-11-15", "مصاريف شحن وتوصيل", "5020", 3450),
    ("2026-11-18", "حملة تسويق إلكتروني", "5030", 2500),
]


def seed_store(conn, user_id, with_history=False):
    """Insert the eleven products for one store."""
    for p in PRODUCTS:
        conn.execute(
            "INSERT INTO products (user_id, name, category, price, cost, old_price,"
            " stock, description, rating, image) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, p["name"], p["category"], p["price"], p["cost"], p["old_price"],
             p["stock"], p["description"], p["rating"], p["image"]),
        )


def _ensure_usable_password(conn, user_id):
    """An account whose password hash is empty can never sign in, and a seed that only sets the
    password on creation leaves exactly that behind. Set it every run."""
    from security import hash_password, verify_password

    row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    current = (row["password_hash"] or "") if row else ""
    if not current or not verify_password(STARTER_LOGIN["password"], current):
        with accounting.transaction(conn):
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                         (hash_password(STARTER_LOGIN["password"]), user_id))


def ensure_starter_store(conn):
    """Create the starter store once, with orders and a small ledger."""
    row = conn.execute(
        "SELECT id FROM users WHERE email = ?", (STARTER_LOGIN["email"],)
    ).fetchone()
    if row:
        _ensure_usable_password(conn, row["id"])
        return row["id"]

    from security import hash_password

    with accounting.transaction(conn):
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, store_name, created_at)"
            " VALUES (?, ?, ?, ?)",
            (STARTER_LOGIN["email"], hash_password(STARTER_LOGIN["password"]), "متجر نور",
             datetime.now().isoformat(timespec="seconds")),
        )
        user_id = cur.lastrowid
    seed_store(conn, user_id)

    with accounting.transaction(conn):
        accounting.post_entry(
            conn, user_id, "2026-11-01", "رأس المال الافتتاحي للمتجر",
            [("1010", 480000, 0), ("3010", 0, 480000)], source_type="capital",
        )
        accounting.post_entry(
            conn, user_id, "2026-11-10", "شراء مخزون افتتاحي — أجهزة مطبخ",
            [("1030", 440000, 0), ("1010", 0, 440000)], source_type="stock_purchase",
        )

    for order in STARTER_ORDERS:
        products = conn.execute(
            "SELECT id FROM products WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
        items = [
            {"product_id": products[pid - 1]["id"], "qty": qty}
            for pid, qty in order["items"]
        ]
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

    for date, memo, account, amount in STARTER_EXPENSES:
        accounting.post_entry(
            conn, user_id, date, memo, [(account, amount, 0), ("1010", 0, amount)],
            source_type="expense",
        )
    return user_id


def migrate_legacy(conn):
    """Move the starter login to its current address and tidy the leftover row."""
    from security import hash_password

    row = conn.execute(
        "SELECT id FROM users WHERE email = ?", (LEGACY_LOGIN["email"],)
    ).fetchone()
    if row:
        taken = conn.execute(
            "SELECT id FROM users WHERE email = ?", (STARTER_LOGIN["email"],)
        ).fetchone()
        if not taken:
            conn.execute(
                "UPDATE users SET email = ?, password_hash = ? WHERE id = ?",
                (STARTER_LOGIN["email"],
                 hash_password(STARTER_LOGIN["password"]),
                 row["id"]),
            )
    conn.execute(
        "UPDATE customers SET name = ? WHERE name = ?",
        (CLEAN_CUSTOMER_NAME, LEGACY_CUSTOMER_NAME),
    )
    conn.commit()
