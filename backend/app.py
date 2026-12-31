"""Noor Store — a small e-commerce app where every order becomes an invoice and
a double-entry journal entry in the same database transaction.

Flask + SQLite. Run with:  python app.py
"""
import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (
    Flask, abort, current_app, flash, g, jsonify, redirect, render_template, request,
    session, url_for,
)

import accounting
import db as dbm
import http_hardening as hardening
import openapi
import demo
import seed as seed_data
from ratelimit import rate_limit
from security import hash_password, verify_password
from validation import (
    ValidationError, parse_customer, parse_items, parse_payment, parse_product_form,
    parse_stock_form, require_json,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(BASE_DIR, "instance", "noor_store.db")


# ---------------------------------------------------------------- app factory
def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DATABASE"] = db_path or os.environ.get("NOOR_DB", DEFAULT_DB)
    app.config["SECRET_KEY"] = os.environ.get("NOOR_SECRET_KEY") or _secret_key()
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024

    if not dbm.using_postgres():
        # Only a SQLite deployment needs a directory. On a serverless host the bundle is read-only
        # and the data lives in Postgres, so creating one would fail at import and take the site
        # down before a single request was handled.
        os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    dbm.init_db(app.config["DATABASE"])
    conn = dbm.connect(app.config["DATABASE"])
    try:
        accounting.seed_chart(conn)
        seed_data.migrate_legacy(conn)
        seed_data.ensure_starter_store(conn)
    finally:
        conn.close()

    register_routes(app)
    hardening.install(app)

    # Operations surface (ops/kit_flask.py): /health, /status, /status.json and the error sink.
    from ops import kit_flask

    def _db_ok():
        conn = dbm.connect(app.config["DATABASE"])
        try:
            conn.execute("SELECT 1").fetchone()
        finally:
            conn.close()

    from demo_probe import rollback_probe

    def db_info():
        """Ask the live connection what it is: engine, host, database, schema.

        The status page shows these words, so a claim that the data is in Postgres is the same
        bytes as the proof, read from the server at request time rather than typed into a file."""
        conn = dbm.connect(app.config["DATABASE"])
        try:
            if dbm.using_postgres():
                row = conn.execute(
                    "SELECT current_database() AS db, current_schema() AS schema, "
                    "inet_server_addr()::text AS host, version() AS version").fetchone()
                return {"engine": "PostgreSQL", "host": row["host"], "database": row["db"],
                        "schema": row["schema"], "server_version": str(row["version"]).split(" ")[1]}
            return {"engine": "SQLite", "host": "the file on this host",
                    "database": os.path.basename(app.config["DATABASE"]), "schema": "main"}
        finally:
            conn.close()

    kit_flask.install(app, app_name="Noor Store", db_check=_db_ok,
                      status_file=os.path.join(BASE_DIR, "..", "status.json"),
                      db_info=db_info,
                      demo_txn=lambda: rollback_probe(app.config["DATABASE"]))
    return app


def _secret_key():
    path = os.path.join(BASE_DIR, "instance", "secret_key")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        return open(path).read().strip()
    key = secrets.token_hex(32)
    with open(path, "w") as fh:
        fh.write(key)
    return key


def get_db():
    if "db" not in g:
        g.db = dbm.connect(current_app.config["DATABASE"])
    return g.db


# ---------------------------------------------------------------- auth helpers
def current_user():
    if "user_id" not in session:
        return None
    if "user" not in g:
        g.user = get_db().execute(
            "SELECT id, email, store_name FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if g.user is None:
            session.clear()
    return g.get("user")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "unauthorized"}), 401
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def money(value):
    return "{:,}".format(int(round(value)))


def _status_tests():
    """The suite's test count, read from the status.json the pipeline writes next to the app."""
    path = os.path.join(BASE_DIR, "..", "status.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return int(json.load(fh)["tests"]["total"])
    except Exception:  # noqa: BLE001 - no readable status file means the badge shows 0
        return 0


def register_routes(app):
    app.jinja_env.filters["money"] = money
    app.jinja_env.globals["status_tests"] = _status_tests()

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.before_request
    def same_origin():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("Origin")
            if origin and origin.split("://")[-1] != request.host:
                return jsonify({"error": "bad_origin"}), 403
        return None

    # ---- API documentation
    @app.get("/openapi.json")
    def openapi_json():
        # The schema only changes when the code changes, so it is built once
        # per process and answered from memory with an ETag after that.
        if app.config.get("_openapi_body") is None:
            app.config["_openapi_body"] = json.dumps(
                openapi.build_spec(), ensure_ascii=False, sort_keys=True
            ).encode("utf-8")
        body = app.config["_openapi_body"]
        etag = hardening.etag_for(body)
        if hardening.is_not_modified(etag):
            response = app.response_class(status=304)
        else:
            response = app.response_class(body, mimetype="application/json")
        response.set_etag(etag)
        response.headers["Cache-Control"] = "public, max-age=300"
        return response

    @app.get("/docs")
    def docs():
        return render_template("docs.html")

    @app.get("/healthz")
    def healthz():
        get_db().execute("SELECT 1").fetchone()
        return jsonify(
            {"status": "ok", "request_id": hardening.current_request_id(), "checks": {"database": "ok"}}
        )

    # ---- auth
    @app.context_processor
    def inject_demo_mode():
        user = current_user()
        return {"demo_mode": bool(user and demo.is_demo_email(user["email"]))}

    @app.get("/demo")
    def demo_start():
        """One click from the portfolio: a real store, seeded, belonging to this visitor alone."""
        conn = get_db()
        demo.sweep(conn)
        user_id = demo.create(conn)
        session.clear()
        session["user_id"] = user_id
        return redirect(url_for("store"))

    @app.post("/demo/restart")
    def demo_restart():
        user = current_user()
        if not user or not demo.is_demo_email(user["email"]):
            return jsonify({"error": "not a demo session"}), 403
        conn = get_db()
        user_id = demo.reset(conn, user["id"])
        session.clear()
        session["user_id"] = user_id
        return redirect(url_for("store"))

    @app.get("/demo/exit")
    def demo_exit():
        user = current_user()
        if user and demo.is_demo_email(user["email"]):
            conn = get_db()
            with conn:
                conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        session.clear()
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    @rate_limit("login", 10, 300)
    def login():
        if current_user():
            return redirect(url_for("store"))
        error = None
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""
            row = get_db().execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()
            if row and verify_password(password, row["password_hash"]):
                session.clear()
                session["user_id"] = row["id"]
                return redirect(request.args.get("next") or url_for("store"))
            error = "الإيميل أو كلمة السر غير صحيحة"
        return render_template("login.html", error=error)

    @app.route("/register", methods=["GET", "POST"])
    @rate_limit("register", 5, 3600)
    def register():
        if current_user():
            return redirect(url_for("store"))
        error = None
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""
            store_name = (request.form.get("store_name") or "").strip() or "متجري"
            conn = get_db()
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                error = "اكتب إيميل صحيح"
            elif len(password) < 8:
                error = "كلمة السر لازم 8 حروف على الأقل"
            elif conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                error = "الإيميل مسجل قبل كده — سجّل دخول"
            else:
                with accounting.transaction(conn):
                    cur = conn.execute(
                        "INSERT INTO users (email, password_hash, store_name, created_at)"
                        " VALUES (?, ?, ?, ?)",
                        (email, hash_password(password), store_name,
                         datetime.now().isoformat(timespec="seconds")),
                    )
                    user_id = cur.lastrowid
                seed_data.seed_store(conn, user_id)
                session.clear()
                session["user_id"] = user_id
                flash("تم إنشاء المتجر — 11 منتج جاهزين للبيع")
                return redirect(url_for("store"))
        return render_template("register.html", error=error)

    @app.get("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/dashboard")
    def dashboard():
        """The dashboard built from the star export: one self-contained file, no CDN."""
        return (Path(__file__).resolve().parent.parent / "dashboard" / "dashboard.html").read_text(encoding="utf-8")

    # ---- storefront
    @app.get("/")
    def index():
        return redirect(url_for("store") if current_user() else url_for("login"))

    @app.get("/store")
    @login_required
    def store():
        user = current_user()
        products = get_db().execute(
            "SELECT * FROM products WHERE user_id = ? AND active = 1 ORDER BY id",
            (user["id"],),
        ).fetchall()
        categories = sorted({p["category"] for p in products})
        products_json = json.dumps(
            [
                {
                    "id": p["id"],
                    "name": p["name"],
                    "category": p["category"],
                    "price": p["price"],
                    "old_price": p["old_price"],
                    "stock": p["stock"],
                    "rating": p["rating"],
                    "image": p["image"],
                    "description": p["description"],
                }
                for p in products
            ],
            ensure_ascii=False,
        )
        return render_template(
            "store.html", user=user, products=products, categories=categories,
            products_json=products_json,
        )

    @app.get("/api/products")
    @login_required
    def api_products():
        user = current_user()
        rows = get_db().execute(
            "SELECT id, name, category, price, old_price, stock, description, rating, image"
            " FROM products WHERE user_id = ? AND active = 1 ORDER BY id",
            (user["id"],),
        ).fetchall()
        body = json.dumps({"products": [dict(r) for r in rows]}, ensure_ascii=False,
                          sort_keys=True).encode("utf-8")
        etag = hardening.etag_for(body)
        if hardening.is_not_modified(etag):
            response = app.response_class(status=304)
        else:
            response = app.response_class(body, mimetype="application/json")
        response.set_etag(etag)
        return response

    @app.post("/api/orders")
    @login_required
    @rate_limit("order", 20, 60)
    def api_create_order():
        user = current_user()
        payload = require_json(request.get_json(silent=True))
        items = parse_items(payload.get("items"))
        customer = parse_customer(payload.get("customer"))
        payment = parse_payment(payload.get("payment_method"))
        conn = get_db()
        if demo.is_demo_email(user["email"]) and not demo.can_order(conn, user["id"]):
            return jsonify({"error": "خلصت الطلبات المسموحة في جلسة التجربة، اضغط إعادة وابدأ من جديد",
                            "code": "demo_limit"}), 429
        try:
            result = accounting.place_order(conn, user["id"], items, customer, payment)
        except accounting.OrderError as exc:
            return jsonify({"error": exc.message, "code": exc.code}), exc.status
        invoice = conn.execute(
            "SELECT id FROM invoices WHERE order_id = ?", (result["order_id"],)
        ).fetchone()
        result["invoice_id"] = invoice["id"]
        result["invoice_url"] = url_for("invoice", order_id=result["order_id"])
        return jsonify(result), 201

    @app.get("/invoice/<int:order_id>")
    @login_required
    def invoice(order_id):
        user = current_user()
        conn = get_db()
        order = conn.execute(
            "SELECT o.*, c.name AS customer_name, c.phone, c.city,"
            " i.number AS invoice_number, i.issued_at FROM orders o"
            " JOIN customers c ON c.id = o.customer_id"
            " JOIN invoices i ON i.order_id = o.id WHERE o.id = ? AND o.user_id = ?",
            (order_id, user["id"]),
        ).fetchone()
        if order is None:
            abort(404)
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (order_id,)
        ).fetchall()
        entry = conn.execute(
            "SELECT * FROM journal_entries WHERE user_id = ? AND source_type = 'order'"
            " AND source_id = ?",
            (user["id"], order_id),
        ).fetchone()
        lines = []
        if entry:
            lines = conn.execute(
                "SELECT l.*, a.name AS account_name FROM journal_lines l"
                " JOIN accounts a ON a.code = l.account_code WHERE l.entry_id = ?"
                " ORDER BY l.id",
                (entry["id"],),
            ).fetchall()
        return render_template(
            "invoice.html", user=user, order=order, items=items, entry=entry, lines=lines
        )

    # ---- admin
    @app.get("/admin")
    @login_required
    def admin():
        user = current_user()
        conn = get_db()
        orders = conn.execute(
            "SELECT o.*, c.name AS customer_name, c.city, i.number AS invoice_number"
            " FROM orders o JOIN customers c ON c.id = o.customer_id"
            " LEFT JOIN invoices i ON i.order_id = o.id WHERE o.user_id = ?"
            " ORDER BY o.id DESC LIMIT 25",
            (user["id"],),
        ).fetchall()
        entries = conn.execute(
            "SELECT * FROM journal_entries WHERE user_id = ? ORDER BY id DESC LIMIT 8",
            (user["id"],),
        ).fetchall()
        lines_by_entry = {}
        for entry in entries:
            lines_by_entry[entry["id"]] = conn.execute(
                "SELECT l.*, a.name AS account_name FROM journal_lines l"
                " JOIN accounts a ON a.code = l.account_code WHERE l.entry_id = ?"
                " ORDER BY l.id",
                (entry["id"],),
            ).fetchall()
        products = conn.execute(
            "SELECT * FROM products WHERE user_id = ? AND active = 1 ORDER BY id",
            (user["id"],),
        ).fetchall()
        return render_template(
            "admin.html",
            user=user,
            summary=accounting.summary(conn, user["id"]),
            monthly=accounting.monthly_revenue(conn, user["id"]),
            categories=accounting.category_revenue(conn, user["id"]),
            trial=accounting.trial_balance(conn, user["id"]),
            orders=orders,
            entries=entries,
            lines_by_entry=lines_by_entry,
            products=products,
        )

    GUEST_EMAIL = "guest@noorstore.app"

    def is_guest():
        """The published demo account is a window, not a workshop.

        His portfolio prints its credentials, so anyone can sign in as this account. A visitor who
        can add products and cancel orders is not seeing a demo, they are changing one for the next
        person — and the data stops being believable. Every write refuses, cleanly and with a reason.
        """
        user = current_user()
        return bool(user) and str(user["email"]).lower() == GUEST_EMAIL

    def refuse_guest():
        # 403 rather than a redirect: the refusal has to be readable by someone testing the demo.
        return jsonify({"error": "the demo account is read-only",
                        "detail": "sign up for your own store to add products or change orders",
                        "account": GUEST_EMAIL}), 403

    @app.post("/admin/orders/<int:order_id>/cancel")
    @login_required
    @rate_limit("admin_write", 60, 60)
    def admin_cancel(order_id):
        if is_guest():
            return refuse_guest()
        try:
            accounting.cancel_order(get_db(), current_user()["id"], order_id)
            flash("اتلغى الطلب، ورجع المخزون، والقيود اتعكست")
        except accounting.OrderError as exc:
            flash(exc.message)
        return redirect(url_for("admin"))

    @app.post("/admin/orders/<int:order_id>/deliver")
    @login_required
    @rate_limit("admin_write", 60, 60)
    def admin_deliver(order_id):
        if is_guest():
            return refuse_guest()
        try:
            accounting.mark_delivered(get_db(), current_user()["id"], order_id)
            flash("تم تسليم الطلب وتحصيل قيمته")
        except accounting.OrderError as exc:
            flash(exc.message)
        return redirect(url_for("admin"))

    @app.post("/demo/reset")
    def demo_reset():
        """Put the demo account back to the state a visitor should find it in.

        A demo that anyone can change needs a way back that actually runs. This deletes the demo
        account's own rows and re-seeds them from the same seed the store shipped with — nothing
        of anyone else's data is touched, and the published credentials keep working.
        """
        user = current_user()
        if not user or str(user["email"]).lower() != GUEST_EMAIL:
            return jsonify({"error": "the demo reset only works for the demo account",
                            "account": GUEST_EMAIL}), 403
        conn = get_db()
        with accounting.transaction(conn):
            # ON DELETE CASCADE takes the demo account's products, orders, invoices and journal
            # rows with it; no other account's data is in scope.
            conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        session.clear()
        new_id = seed_data.ensure_starter_store(conn)
        counts = {}
        for table in ("products", "orders", "customers", "invoices"):
            counts[table] = conn.execute(
                "SELECT count(*) AS n FROM %s WHERE user_id = ?" % table, (new_id,)
            ).fetchone()["n"]
        return jsonify({"reset": True, "account": GUEST_EMAIL, "rows": counts,
                        "note": "the demo was rebuilt from its seed; sign in again with the same credentials"})

    @app.post("/admin/products")
    @login_required
    @rate_limit("admin_write", 60, 60)
    def admin_add_product():
        if is_guest():
            return refuse_guest()
        user = current_user()
        conn = get_db()
        try:
            data = parse_product_form(request.form)
        except ValidationError as exc:
            flash(exc.message)
            return redirect(url_for("admin"))
        with accounting.transaction(conn):
            conn.execute(
                "INSERT INTO products (user_id, name, category, price, cost, old_price,"
                " stock, description, rating, image) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user["id"], data["name"], data["category"], data["price"], data["cost"],
                 None, data["stock"], data["description"], 0, ""),
            )
            if data["cost"] * data["stock"] > 0:
                accounting.post_entry(
                    conn, user["id"], datetime.now().date().isoformat(),
                    "شراء مخزون — %s" % data["name"],
                    [("1030", data["cost"] * data["stock"], 0),
                     ("1010", 0, data["cost"] * data["stock"])],
                    source_type="stock_purchase",
                )
        flash("اتضاف المنتج للمخزون")
        return redirect(url_for("admin"))

    @app.post("/admin/products/<int:product_id>")
    @login_required
    @rate_limit("admin_write", 60, 60)
    def admin_update_product(product_id):
        if is_guest():
            return refuse_guest()
        user = current_user()
        conn = get_db()
        product = conn.execute(
            "SELECT * FROM products WHERE id = ? AND user_id = ?", (product_id, user["id"])
        ).fetchone()
        if product is None:
            abort(404)
        try:
            data = parse_stock_form(request.form, product)
        except ValidationError as exc:
            flash(exc.message)
            return redirect(url_for("admin"))
        with accounting.transaction(conn):
            conn.execute(
                "UPDATE products SET price = ?, stock = ? WHERE id = ? AND user_id = ?",
                (data["price"], data["stock"], product_id, user["id"]),
            )
        flash("اتحدث المنتج")
        return redirect(url_for("admin"))

    # ---- errors: JSON for API calls, a readable page for everything else
    def _wants_json():
        return request.path.startswith("/api/") or (
            "application/json" in (request.headers.get("Accept") or "")
        )

    def _error_response(status, code, message):
        if _wants_json():
            return jsonify({"error": message, "code": code}), status
        return render_template("error.html", status=status, message=message), status

    @app.errorhandler(ValidationError)
    def _validation_error(exc):
        return jsonify(exc.payload()), exc.status

    @app.errorhandler(400)
    def _bad_request(_exc):
        return _error_response(400, "bad_request", "الطلب غير مكتمل أو فيه بيانات غير صحيحة")

    @app.errorhandler(403)
    def _forbidden(_exc):
        return _error_response(403, "forbidden", "الطلب ده جاي من مصدر غير مسموح")

    @app.errorhandler(404)
    def _not_found(_exc):
        return _error_response(404, "not_found", "الصفحة أو الطلب غير موجود")

    @app.errorhandler(405)
    def _method_not_allowed(_exc):
        return _error_response(405, "method_not_allowed", "الطريقة دي مش مدعومة على المسار ده")

    @app.errorhandler(413)
    def _too_large(_exc):
        return _error_response(413, "payload_too_large", "حجم الطلب أكبر من المسموح")

    @app.errorhandler(429)
    def _rate_limited(_exc):
        return _error_response(429, "rate_limited", "عدد المحاولات كبير — استنى شوية وحاول تاني")

    @app.errorhandler(500)
    def _server_error(exc):
        request_id = hardening.current_request_id()
        app.logger.exception(
            "server_error request_id=%s path=%s", request_id, request.path,
            exc_info=exc if isinstance(exc, BaseException) else None,
        )
        if _wants_json():
            return jsonify(
                {
                    "error": "حصل خطأ في السيرفر — جرّب تاني. كود المتابعة: %s" % request_id,
                    "code": "server_error",
                    "request_id": request_id,
                }
            ), 500
        return render_template(
            "error.html",
            status=500,
            message="حصل خطأ في السيرفر — جرّب تاني. كود المتابعة: %s" % request_id,
        ), 500



app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
