"""Database layer for Noor Store.

SQLite schema and connection helpers. Every query uses parameter binding.
"""
import sqlite3

SCHEMA = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    store_name    TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    category    TEXT    NOT NULL,
    price       INTEGER NOT NULL CHECK (price >= 0),
    cost        INTEGER NOT NULL CHECK (cost >= 0),
    old_price   INTEGER,
    stock       INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    description TEXT    NOT NULL DEFAULT '',
    rating      REAL    NOT NULL DEFAULT 0,
    image       TEXT    NOT NULL DEFAULT '',
    active      INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_products_user ON products(user_id);

CREATE TABLE IF NOT EXISTS customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    city       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (user_id, phone)
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    number         TEXT    NOT NULL,
    customer_id    INTEGER NOT NULL REFERENCES customers(id),
    status         TEXT    NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','shipped','delivered','cancelled')),
    payment_method TEXT    NOT NULL CHECK (payment_method IN ('cod','card')),
    subtotal       INTEGER NOT NULL,
    shipping       INTEGER NOT NULL,
    vat            INTEGER NOT NULL,
    total          INTEGER NOT NULL,
    created_at     TEXT    NOT NULL,
    UNIQUE (user_id, number)
);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id, created_at);

CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id   INTEGER NOT NULL REFERENCES products(id),
    product_name TEXT    NOT NULL,
    category     TEXT    NOT NULL,
    qty          INTEGER NOT NULL CHECK (qty > 0),
    unit_price   INTEGER NOT NULL,
    unit_cost    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);

CREATE TABLE IF NOT EXISTS invoices (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    order_id   INTEGER NOT NULL UNIQUE REFERENCES orders(id),
    number     TEXT    NOT NULL,
    issued_at  TEXT    NOT NULL,
    subtotal   INTEGER NOT NULL,
    shipping   INTEGER NOT NULL,
    vat        INTEGER NOT NULL,
    total      INTEGER NOT NULL,
    UNIQUE (user_id, number)
);

CREATE TABLE IF NOT EXISTS accounts (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('asset','liability','equity','revenue','expense'))
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    number      TEXT    NOT NULL,
    entry_date  TEXT    NOT NULL,
    memo        TEXT    NOT NULL,
    source_type TEXT    NOT NULL,
    source_id   INTEGER,
    created_at  TEXT    NOT NULL,
    UNIQUE (user_id, number)
);
CREATE INDEX IF NOT EXISTS idx_entries_user ON journal_entries(user_id, id);

CREATE TABLE IF NOT EXISTS journal_lines (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id     INTEGER NOT NULL REFERENCES journal_entries(id) ON DELETE CASCADE,
    account_code TEXT    NOT NULL REFERENCES accounts(code),
    debit        INTEGER NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit       INTEGER NOT NULL DEFAULT 0 CHECK (credit >= 0),
    CHECK ((debit = 0) OR (credit = 0))
);
CREATE INDEX IF NOT EXISTS idx_lines_entry ON journal_lines(entry_id);

CREATE TABLE IF NOT EXISTS counters (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name    TEXT    NOT NULL,
    value   INTEGER NOT NULL,
    PRIMARY KEY (user_id, name)
);
"""


def connect(path):
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path):
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def next_number(conn, user_id, name):
    """Return the next value of a per-store counter. Must run inside a write transaction."""
    row = conn.execute(
        "SELECT value FROM counters WHERE user_id = ? AND name = ?", (user_id, name)
    ).fetchone()
    value = (row["value"] if row else 0) + 1
    conn.execute(
        "INSERT INTO counters (user_id, name, value) VALUES (?, ?, ?) "
        "ON CONFLICT(user_id, name) DO UPDATE SET value = excluded.value",
        (user_id, name, value),
    )
    return value
