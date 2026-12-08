"""Test fixtures: a real app on a throwaway SQLite file, seeded like the live one."""
import os
import sys

import pytest

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import app as app_module  # noqa: E402
import db as dbm  # noqa: E402
import seed as seed_data  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    application = app_module.create_app(db_path=str(tmp_path / "test.db"))
    application.config.update(TESTING=True)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def owner_id(app):
    conn = dbm.connect(app.config["DATABASE"])
    try:
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", (seed_data.STARTER_LOGIN["email"],)
        ).fetchone()
        return row["id"]
    finally:
        conn.close()


@pytest.fixture()
def signed_in(client, owner_id):
    with client.session_transaction() as session:
        session["user_id"] = owner_id
    return client


@pytest.fixture()
def products(app, owner_id):
    conn = dbm.connect(app.config["DATABASE"])
    try:
        rows = conn.execute(
            "SELECT id, name, price, stock FROM products WHERE user_id = ? AND active = 1"
            " ORDER BY stock DESC",
            (owner_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


@pytest.fixture()
def db(app):
    conn = dbm.connect(app.config["DATABASE"])
    yield conn
    conn.close()
