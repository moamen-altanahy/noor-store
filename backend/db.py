"""Database layer for Noor Store.

One seam for both engines: SQLite locally, Postgres in a deployment, chosen by DATABASE_URL.
Every query uses parameter binding; the seam translates the SQLite placeholders the app was
written with, so the queries themselves did not have to change.
"""
import os
import re
import sqlite3

DATABASE_URL = os.environ.get("DATABASE_URL", "")


def using_postgres():
    return DATABASE_URL.startswith(("postgres://", "postgresql://"))


_AUTOINC = re.compile(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", re.I)


def _to_pg(sql):
    """SQLite's `?` and AUTOINCREMENT become Postgres's `%s` and SERIAL. Nothing else changes."""
    return _AUTOINC.sub("SERIAL PRIMARY KEY", sql).replace("?", "%s")


class PgCursor:
    def __init__(self, cur):
        self._cur = cur

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def rowcount(self):
        return self._cur.rowcount

    @property
    def lastrowid(self):
        row = self._cur.fetchone() if self._cur.description and self._cur.description[0].name == "id" else None
        return row["id"] if row else None


class PgConnection:
    """Enough of sqlite3.Connection for this app: execute, executescript, commit, rollback, close.

    Rows come back as dicts, which is what sqlite3.Row already gave the callers, so `row["name"]`
    keeps working on both engines."""

    def __init__(self, conn):
        self._con = conn

    def execute(self, sql, params=()):
        cur = self._con.cursor()
        cur.execute(_to_pg(sql), tuple(params) if params else None)
        return cur

    def executescript(self, script):
        for stmt in [x.strip() for x in script.split(";")]:
            if not stmt or stmt.upper().startswith("PRAGMA"):
                continue   # PRAGMAs are SQLite-only; skipping them is the port
            cur = self._con.cursor()
            cur.execute(_to_pg(stmt))

    def commit(self):
        self._con.commit()

    def rollback(self):
        self._con.rollback()

    def close(self):
        self._con.close()


def connect(path=None):
    """A connection to whichever engine DATABASE_URL names, or to the SQLite file."""
    if using_postgres():
        import psycopg
        from psycopg.rows import dict_row
        con = psycopg.connect(DATABASE_URL, autocommit=True, row_factory=dict_row)
        return PgConnection(con)
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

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


def init_db(path=None):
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
