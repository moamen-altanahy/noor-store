"""The starter login must work after any seed, not only after the first one."""
import os
import sys

import pytest

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import app as app_module  # noqa: E402
import db as dbm  # noqa: E402
import seed as seed_data  # noqa: E402
from security import verify_password  # noqa: E402


def test_a_second_seed_repairs_an_unusable_password(tmp_path):
    db_path = str(tmp_path / "seed.db")
    application = app_module.create_app(db_path=db_path)
    conn = dbm.connect(db_path)
    try:
        # simulate a database whose starter account lost its password
        conn.execute("UPDATE users SET password_hash = '' WHERE email = ?", (seed_data.STARTER_LOGIN["email"],))
        conn.commit()
        seed_data.ensure_starter_store(conn)
        row = conn.execute("SELECT password_hash FROM users WHERE email = ?",
                           (seed_data.STARTER_LOGIN["email"],)).fetchone()
        assert verify_password(seed_data.STARTER_LOGIN["password"], row["password_hash"])
    finally:
        conn.close()

    # The login limiter is process-wide and other tests have already spent its budget; this test is
    # about the seed, not about the limit (which has its own test).
    import ratelimit

    ratelimit.limiter._hits.clear()

    client = application.test_client()
    r = client.post("/login", data={"email": seed_data.STARTER_LOGIN["email"],
                                    "password": seed_data.STARTER_LOGIN["password"]},
                    follow_redirects=False)
    assert r.status_code in (302, 303)
