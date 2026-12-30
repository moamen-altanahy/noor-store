"""A demo store is a real store owned by the visitor: seeded, capped, and deleted with them."""
import demo


def test_a_demo_email_is_recognised_and_a_real_one_is_not():
    assert demo.is_demo_email("demo-abc123@demo.noor.local")
    assert not demo.is_demo_email("moamen@example.com")
    assert not demo.is_demo_email("")


def test_the_session_is_short_and_the_ordering_is_capped():
    assert 0 < demo.TTL_HOURS <= 4
    assert 0 < demo.MAX_ORDERS <= 40


def test_a_demo_store_is_created_seeded_and_deleted(client):
    from db import connect
    import app as appmod

    conn = connect(appmod.app.config["DATABASE"])
    try:
        user_id = demo.create(conn)
        user = conn.execute("SELECT email, store_name FROM users WHERE id = ?", (user_id,)).fetchone()
        assert demo.is_demo_email(user["email"])
        products = conn.execute("SELECT COUNT(*) AS n FROM products WHERE user_id = ?", (user_id,)).fetchone()["n"]
        assert products >= 11
        history = conn.execute("SELECT COUNT(*) AS n FROM orders WHERE user_id = ?", (user_id,)).fetchone()["n"]
        assert history >= 1, "the demo store should arrive with a trading history"
        assert demo.orders_used(conn, user_id) == 0, "the cap counts the visitor's orders, not the history"
        assert demo.can_order(conn, user_id)
        new_id = demo.reset(conn, user_id)
        assert new_id != user_id
        assert conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone() is None
        with conn:
            conn.execute("DELETE FROM users WHERE id = ?", (new_id,))
    finally:
        conn.close()
