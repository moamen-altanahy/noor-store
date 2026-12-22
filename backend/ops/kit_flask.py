"""Production-standard pieces for a Flask app: health, status page, JSON access log, error sink.

    from ops import kit_flask
    kit_flask.install(app, app_name="Noor Store", db_check=check_db)

Routes added: GET /health, GET /status, GET /status.json, POST /api/errors, GET /api/errors/summary.
It does not replace the app's own security headers, rate limits or error handlers.
"""

from __future__ import annotations

import json
import os
from collections import deque
import re
import secrets
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, g, jsonify, request

_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

STARTED_AT = time.time()
_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_STATUS = _ROOT / "status.json"
# The portfolio report pages read these public endpoints from the browser.
_ALLOW_ORIGIN = "https://moamen-altanahy.github.io"
_DEFAULT_PAGE = Path(__file__).resolve().parent / "status.html"
_DEFAULT_ERRORS = Path(os.environ.get("ERROR_SINK_FILE", "/tmp/client-errors.jsonl"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(level: str, msg: str, **fields) -> None:
    print(json.dumps({"ts": _now(), "level": level, "msg": msg, **fields}, ensure_ascii=False, default=str), flush=True)


def _commit_id() -> str:
    """The commit this build is running. Vercel sets one; elsewhere a COMMIT file written at deploy
    time is the honest answer, and "dev" means nobody can attribute this build."""
    for key in ("VERCEL_GIT_COMMIT_SHA", "GIT_COMMIT"):
        value = os.environ.get(key)
        if value:
            return value[:12]
    for candidate in (Path(__file__).resolve().parent.parent / "COMMIT", Path("COMMIT")):
        try:
            return candidate.read_text(encoding="utf-8").strip()[:12]
        except Exception:  # noqa: BLE001 - no file is a normal answer
            continue
    return "dev"



def _fresh_status_body(status_path: Path) -> str:
    """Read the numbers from the branch at request time, as the page does, and fall back to the
    baked copy. An endpoint answering a stale file while the page answers fresh numbers is a
    difference nobody can explain."""
    baked = (status_path.read_text(encoding="utf-8") if status_path.exists()
             else json.dumps({"generated": False, "note": "written by CI"}))
    url = None
    try:
        cfg = json.loads((status_path.parent / "status-sections.json").read_text(encoding="utf-8"))
        url = cfg.get("numbersUrl")
    except Exception:  # noqa: BLE001 - no config means the baked copy is all there is
        url = None
    if not url:
        return baked
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "status-endpoint"})
        with urllib.request.urlopen(request, timeout=2.0) as answer:
            parsed = json.loads(answer.read().decode("utf-8"))
        body = parsed.get("ci") if isinstance(parsed.get("ci"), dict) and parsed["ci"].get("tests") else parsed
        if not isinstance(body, dict) or not body.get("tests"):
            return baked
        body["source"] = "branch"
        return json.dumps(body, ensure_ascii=False)
    except Exception:  # noqa: BLE001 - the baked copy is the fallback and says so
        return baked


def install(app, *, app_name: str = "app", db_check=None, cache_check=None, demo_txn=None,
            status_file=None, status_page=None, errors_file=None, version: str | None = None,
            db_info=None) -> None:
    status_path = Path(status_file) if status_file else _DEFAULT_STATUS
    page_path = Path(status_page) if status_page else _DEFAULT_PAGE
    errors_path = Path(errors_file) if errors_file else _DEFAULT_ERRORS
    app_version = version or os.environ.get("APP_VERSION", "1.2.0")

    # Latency and error counters in a bounded ring: cheap to keep, cheap to read. Per process
    # since it started, so the answer says so rather than implying a fleet-wide figure.
    metrics = {"startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "latencies": deque(maxlen=1000), "errors": 0, "requests": 0}

    def _pct(values, p):
        if not values:
            return None
        ordered = sorted(values)
        return ordered[min(len(ordered) - 1, int((p / 100) * len(ordered)))]

    @app.before_request
    def _start():
        # Keep the id the app already chose, so one request has one id in every log line.
        existing = getattr(g, "request_id", None) or getattr(request, "request_id", None)
        incoming = request.headers.get("X-Request-ID", "")
        rid = existing or (incoming if _SAFE_ID.match(incoming or "") else secrets.token_hex(8))
        request.request_id = rid
        request.started_at = time.perf_counter()

    @app.after_request
    def _finish(response):
        started = getattr(request, "started_at", None)
        ms = (time.perf_counter() - started) * 1000 if started else 0
        metrics["requests"] += 1
        if response.status_code >= 500:
            metrics["errors"] += 1
        metrics["latencies"].append(round(ms, 1))
        response.headers.setdefault("X-Request-ID", getattr(request, "request_id", ""))
        response.headers.setdefault("X-Response-Time-ms", f"{ms:.1f}")
        log("info", "request", requestId=getattr(request, "request_id", ""), method=request.method,
            path=request.path, status=response.status_code, ms=round(ms, 1))
        return response

    bp = Blueprint("ops", __name__)

    def _check(fn):
        t = time.perf_counter()
        try:
            fn()
            return {"ok": True, "ms": round((time.perf_counter() - t) * 1000, 1)}
        except Exception as exc:  # noqa: BLE001 - reporting the failure is the point
            return {"ok": False, "error": str(exc)[:200], "ms": round((time.perf_counter() - t) * 1000, 1)}

    @bp.get("/api/metrics")
    def api_metrics():
        # Same shape on every project: what this process served, and how slow it was.
        body = {
            "process": {"startedAt": metrics["startedAt"],
                        "uptimeSeconds": round(time.time() - STARTED_AT)},
            "requests": metrics["requests"],
            "errors5xx": metrics["errors"],
            "latencyMs": {"p50": _pct(metrics["latencies"], 50), "p95": _pct(metrics["latencies"], 95),
                          "p99": _pct(metrics["latencies"], 99), "sample": len(metrics["latencies"])},
            "note": "per process since it started, not a fleet-wide figure: a serverless host runs "
                    "several instances and recycles them",
        }
        resp = jsonify(body)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @bp.get("/health")
    def health():
        checks = {}
        for name, fn in (("db", db_check), ("cache", cache_check)):
            if fn is not None:
                checks[name] = _check(fn)
            else:
                checks[name] = {"ok": True, "checked": False, "ms": 0.0,
                                "detail": "not checked: nothing configured to check"}
        if db_info is not None:
            # What the connection actually is, asked of the connection itself: engine, host,
            # database and schema. The status page shows these words, so a claim that the data is
            # in Postgres is the same bytes as the proof.
            try:
                checks["db"].update(db_info())
            except Exception as exc:  # noqa: BLE001
                checks["db"]["info_error"] = str(exc)[:200]
        ok = all(c["ok"] for c in checks.values())
        return jsonify({
            "status": "ok" if ok else "degraded",
            "app": app_name,
            "version": app_version,
            "commit": _commit_id(),
            "uptimeSeconds": round(time.time() - STARTED_AT),
            "checks": checks,
            "requestId": getattr(request, "request_id", ""),
        }), (200 if ok else 503)

    # ---- guided demo: the same limiter and permission guard, on read-only routes ----
    _demo_budget = int(os.environ.get("DEMO_LIMIT_BUDGET", "5"))
    _demo_window = float(os.environ.get("DEMO_LIMIT_WINDOW", "60"))
    _demo_hits = {}

    def _demo_gate(client):
        now = time.time()
        hits = [t for t in _demo_hits.get(client, []) if now - t < _demo_window]
        if len(hits) >= _demo_budget:
            _demo_hits[client] = hits
            return {"ok": False, "retryAfter": int(_demo_window - (now - hits[0])) + 1}
        hits.append(now)
        _demo_hits[client] = hits
        return {"ok": True, "remaining": _demo_budget - len(hits)}

    @bp.post("/demo/rollback")
    def demo_rollback():
        # A real transaction that fails on purpose: the answer carries the row count before and
        # after, so a visitor sees the row did not land instead of being told it did not.
        if demo_txn is None:
            return ({"error": "this project has no rollback probe wired yet",
                     "note": "the page only offers this button where the probe exists"}, 501)
        try:
            return demo_txn()
        except Exception as exc:  # noqa: BLE001 - the failure is the demonstration
            return ({"error": str(exc)[:300]}, 500)

    @bp.get("/demo/video")
    def demo_video_route():
        here = Path(__file__).resolve()
        candidate = next((c for c in (here.parent.parent / "docs" / "walkthrough-video.mp4",
                                      here.parent.parent.parent / "docs" / "walkthrough-video.mp4",
                                      Path.cwd() / "docs" / "walkthrough-video.mp4") if c.exists()), None)
        if candidate is None:
            return ({"error": "no recording for this project yet",
                     "expected": "docs/walkthrough-video.mp4"}, 404)
        from flask import send_file
        return send_file(str(candidate), mimetype="video/mp4")

    @bp.get("/demo/limited")
    def demo_limited():
        from flask import request as _r
        gate = _demo_gate(_r.remote_addr or "unknown")
        if not gate["ok"]:
            return ({"error": "rate limited", "budget": f"{_demo_budget} per minute",
                     "retryAfter": gate["retryAfter"],
                     "note": "the same limiter a real client hits, on a read-only route"},
                    429, {"Retry-After": str(gate["retryAfter"])})
        return {"ok": True, "remaining": gate["remaining"], "budget": f"{_demo_budget} per minute"}

    @bp.get("/demo/forbidden")
    def demo_forbidden():
        from flask import request as _r
        role = _r.headers.get("x-demo-role", "none")
        if role != "admin":
            return ({"error": "this route requires the admin role", "required": "admin", "given": role,
                     "note": "the demo visitor holds no role, so the guard refuses before any work is done"}, 403)
        return {"ok": True, "role": role}

    @bp.get("/status.json")
    def status_json():
        response = app.response_class(_fresh_status_body(status_path), mimetype="application/json")
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Access-Control-Allow-Origin"] = _ALLOW_ORIGIN
        return response

    @bp.get("/status-sections.json")
    def status_sections():
        path = status_path.parent / "status-sections.json"
        if not path.exists():
            return jsonify({})
        response = app.response_class(path.read_text(encoding="utf-8"), mimetype="application/json")
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Access-Control-Allow-Origin"] = _ALLOW_ORIGIN
        return response

    @bp.get("/status")
    def status_page_route():
        if page_path.exists():
            return app.response_class(page_path.read_text(encoding="utf-8"), mimetype="text/html")
        return app.response_class("<!doctype html><h1>Status</h1><a href='status.json'>status.json</a>", mimetype="text/html")

    @bp.post("/api/errors")
    def report_error():
        body = request.get_json(silent=True) or {}
        message = str(body.get("message", ""))[:4000]
        if not message:
            return jsonify({"stored": False}), 400
        row = {
            "ts": _now(),
            "message": message,
            "stack": str(body.get("stack", ""))[:4000],
            "url": str(body.get("url", ""))[:500],
            "userAgent": request.headers.get("User-Agent", "")[:500],
            "requestId": getattr(request, "request_id", ""),
        }
        try:
            errors_path.parent.mkdir(parents=True, exist_ok=True)
            with errors_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError as exc:
            log("warn", "error_sink_unwritable", error=str(exc)[:200])
            return jsonify({"stored": False}), 503
        log("warn", "client_error", message=message, url=row["url"])
        return jsonify({"stored": True})

    @bp.get("/api/errors/summary")
    def error_summary():
        rows = []
        if errors_path.exists():
            for line in errors_path.read_text(encoding="utf-8").splitlines()[-200:]:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return jsonify({"count": len(rows), "recent": rows[-5:]})

    app.register_blueprint(bp)
