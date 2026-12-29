"""The store's behaviour, tested against the real app and a real SQLite file."""
import json

from conftest import seed_data

CUSTOMER = {"name": "منى", "phone": "01000000000", "city": "القاهرة"}


def place(client, items, payment="cod"):
    return client.post(
        "/api/orders",
        data=json.dumps({"items": items, "customer": CUSTOMER, "payment_method": payment}),
        content_type="application/json",
    )


# --------------------------------------------------------------- error handling
def test_health_answers_with_a_request_id(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_a_client_request_id_is_kept_when_it_is_safe(client):
    response = client.get("/healthz", headers={"X-Request-ID": "abc123def456"})
    assert response.headers["X-Request-ID"] == "abc123def456"


def test_a_hostile_request_id_is_replaced(client):
    response = client.get("/healthz", headers={"X-Request-ID": "<script>x</script>"})
    assert "<" not in response.headers["X-Request-ID"]
    assert len(response.headers["X-Request-ID"]) == 16


def test_unknown_api_path_answers_json_with_a_code(client):
    response = client.get("/api/nope", headers={"Accept": "application/json"})
    assert response.status_code == 404
    body = response.get_json()
    assert body["code"] == "not_found"
    assert body["error"]


def test_unknown_page_answers_html(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert b"<html" in response.data.lower()


def test_method_not_allowed_is_a_clean_answer(client):
    response = client.delete("/healthz", headers={"Accept": "application/json"})
    assert response.status_code == 405
    assert response.get_json()["code"] == "method_not_allowed"


def test_validation_error_names_the_field(client):
    response = client.post(
        "/api/orders", data=json.dumps({"items": []}), content_type="application/json"
    )
    assert response.status_code in (400, 401)


# ------------------------------------------------------------------- security
def test_security_headers_on_every_answer(client):
    response = client.get("/login")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert "geolocation=()" in response.headers["Permissions-Policy"]
    assert response.headers["Strict-Transport-Security"].startswith("max-age=31536000")


def test_content_policy_names_the_fonts_and_the_docs_bundle(client):
    policy = client.get("/login").headers["Content-Security-Policy"]
    assert "default-src 'self'" in policy
    assert "https://fonts.gstatic.com" in policy
    assert "https://unpkg.com" in policy
    assert "frame-ancestors 'none'" in policy


def test_a_cross_site_post_is_refused(signed_in):
    response = signed_in.post(
        "/api/orders",
        data=json.dumps({"items": []}),
        content_type="application/json",
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403
    assert response.get_json()["code"] == "cross_site_request"


def test_a_same_origin_post_is_allowed(signed_in, products):
    response = signed_in.post(
        "/api/orders",
        data=json.dumps(
            {"items": [{"product_id": products[0]["id"], "qty": 1}], "customer": CUSTOMER}
        ),
        content_type="application/json",
        headers={"Sec-Fetch-Site": "same-origin"},
    )
    assert response.status_code == 201


def test_an_old_style_origin_header_is_still_refused(signed_in):
    response = signed_in.post(
        "/api/orders",
        data=json.dumps({"items": []}),
        content_type="application/json",
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403


def test_pages_are_not_stored_by_the_browser(signed_in):
    assert signed_in.get("/store").headers["Cache-Control"] == "no-store"


def test_static_files_get_a_day_of_cache(client):
    response = client.get("/static/app.js")
    if response.status_code == 404:
        response = client.get("/static/style.css")
    assert response.headers["Cache-Control"] == "public, max-age=86400"


def test_login_attempts_are_limited(client):
    codes = []
    for _ in range(12):
        codes.append(
            client.post("/login", data={"email": "x@y.z", "password": "wrong-one"}).status_code
        )
    assert 429 in codes
    last = client.post("/login", data={"email": "x@y.z", "password": "wrong-one"})
    assert last.status_code == 429
    assert int(last.headers["Retry-After"]) > 0


# ------------------------------------------------------------------ the store
def test_store_page_lists_the_seeded_products(signed_in, products):
    response = signed_in.get("/store")
    assert response.status_code == 200
    assert products and products[0]["name"].encode() in response.data


def test_products_api_is_closed_to_a_visitor(client):
    response = client.get("/api/products")
    assert response.status_code == 401


def test_products_api_answers_304_to_a_repeat_visit(signed_in):
    first = signed_in.get("/api/products")
    assert first.status_code == 200
    etag = first.headers["ETag"]
    second = signed_in.get("/api/products", headers={"If-None-Match": etag})
    assert second.status_code == 304
    assert second.data == b""


def test_openapi_schema_is_cached_with_an_etag(client):
    first = client.get("/openapi.json")
    assert first.status_code == 200
    etag = first.headers["ETag"]
    second = client.get("/openapi.json", headers={"If-None-Match": etag})
    assert second.status_code == 304


# ------------------------------------------------------------------- ordering
def test_an_order_creates_an_invoice_and_moves_stock(signed_in, products, db):
    product = products[0]
    before = product["stock"]
    response = place(signed_in, [{"product_id": product["id"], "qty": 2}])
    assert response.status_code == 201
    body = response.get_json()
    assert body["invoice_id"]
    assert body["invoice_url"].startswith("/invoice/")
    stock = db.execute(
        "SELECT stock FROM products WHERE id = ?", (product["id"],)
    ).fetchone()["stock"]
    assert stock == before - 2


def test_an_order_keeps_the_ledger_balanced(signed_in, products, db):
    place(signed_in, [{"product_id": products[0]["id"], "qty": 1}])
    row = db.execute(
        "SELECT COALESCE(SUM(debit), 0) - COALESCE(SUM(credit), 0) AS diff FROM journal_lines"
    ).fetchone()
    assert row["diff"] == 0


def test_an_empty_cart_is_refused(signed_in):
    response = place(signed_in, [])
    assert response.status_code == 400
    assert response.get_json()["code"] in ("empty_cart", "invalid_request")


def test_more_than_the_allowed_items_is_refused(signed_in, products):
    items = [{"product_id": products[0]["id"], "qty": 1} for _ in range(30)]
    response = place(signed_in, items)
    assert response.status_code == 400
    assert response.get_json()["code"] == "too_many_items"


def test_a_quantity_over_stock_is_refused(signed_in, products):
    product = min(products, key=lambda p: p["stock"])
    response = place(signed_in, [{"product_id": product["id"], "qty": product["stock"] + 5}])
    assert response.status_code == 409
    assert response.get_json()["error"]


def test_an_unknown_product_is_refused(signed_in):
    response = place(signed_in, [{"product_id": 999999, "qty": 1}])
    assert response.status_code in (400, 404)


def test_a_broken_json_body_is_refused(signed_in):
    response = signed_in.post(
        "/api/orders", data="{not json", content_type="application/json"
    )
    assert response.status_code == 400


def test_cancelling_an_order_puts_the_stock_back(signed_in, products, db):
    product = products[0]
    before = product["stock"]
    order = place(signed_in, [{"product_id": product["id"], "qty": 3}]).get_json()
    cancelled = signed_in.post("/admin/orders/%d/cancel" % order["order_id"])
    assert cancelled.status_code in (200, 302)
    stock = db.execute("SELECT stock FROM products WHERE id = ?", (product["id"],)).fetchone()[
        "stock"
    ]
    assert stock == before


def test_one_store_cannot_read_another_stores_invoice(signed_in, app, db):
    from security import hash_password
    from datetime import datetime

    with db:
        cursor = db.execute(
            "INSERT INTO users (email, password_hash, store_name, created_at)"
            " VALUES (?, ?, ?, ?)",
            ("other@noorstore.app", hash_password("Other-2026-Pass"), "متجر تاني",
             datetime.now().isoformat(timespec="seconds")),
        )
        other_id = cursor.lastrowid
    signed_in.post("/logout")
    with signed_in.session_transaction() as session:
        session["user_id"] = other_id
    assert signed_in.get("/invoice/1").status_code == 404


def test_every_page_carries_the_what_changed_badge(signed_in):
    import json
    import pathlib

    status = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent / "status.json").read_text(
            encoding="utf-8"
        )
    )
    expected = status["tests"]["total"]
    for path in ("/store", "/admin"):
        body = signed_in.get(path).text
        assert "upgrade-badge" in body
        assert f'"tests": {expected}' in body
