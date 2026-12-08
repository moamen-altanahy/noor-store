"""Transport-level hardening for Noor Store.

A request id on every answer, browser security headers, a content policy that
names the three outside hosts the pages really use (Google Fonts and the API
docs bundle), and a cross-site guard for state-changing requests.

Registered once from create_app(); nothing here touches the database.
"""
import hashlib
import logging
import re
import secrets
import time

from flask import g, jsonify, request

log = logging.getLogger("noor.http")

REQUEST_ID_HEADER = "X-Request-ID"
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

CONTENT_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' 'unsafe-inline' https://unpkg.com",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://unpkg.com",
        "font-src 'self' https://fonts.gstatic.com",
        "img-src 'self' data:",
        "connect-src 'self'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

# Requests that change state must not arrive from another site.
UNSAFE_METHODS = ("POST", "PUT", "PATCH", "DELETE")


def new_request_id():
    return secrets.token_hex(8)


def current_request_id():
    return getattr(g, "request_id", None) or new_request_id()


def install(app):
    """Register the before/after hooks on an app created by create_app()."""

    @app.before_request
    def _open_request():
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        g.request_id = incoming if _SAFE_ID.match(incoming) else new_request_id()
        g.request_started = time.perf_counter()
        if request.method in UNSAFE_METHODS:
            site = (request.headers.get("Sec-Fetch-Site") or "").lower()
            if site and site not in ("same-origin", "none"):
                log.warning("cross-site %s %s from %s", request.method, request.path, site)
                return (
                    jsonify(
                        {
                            "error": "الطلب ده جاي من موقع تاني — افتح المتجر واعمل الطلب من هناك",
                            "code": "cross_site_request",
                        }
                    ),
                    403,
                )
        return None

    @app.after_request
    def _close_request(response):
        response.headers.setdefault(REQUEST_ID_HEADER, current_request_id())
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
        response.headers.setdefault("Content-Security-Policy", CONTENT_POLICY)
        if request.endpoint == "static":
            response.headers.setdefault("Cache-Control", "public, max-age=86400")
        elif request.path.startswith(("/api/", "/openapi.json", "/healthz")):
            response.headers.setdefault("Cache-Control", "no-cache")
        else:
            response.headers.setdefault("Cache-Control", "no-store")
        started = getattr(g, "request_started", None)
        if started is not None:
            log.debug(
                "%s %s %s %dms",
                current_request_id(),
                request.method,
                request.path,
                int((time.perf_counter() - started) * 1000),
            )
        return response


def etag_for(body):
    """A strong ETag for a body we build ourselves."""
    return hashlib.sha256(body).hexdigest()[:32]


def is_not_modified(etag):
    sent = request.headers.get("If-None-Match", "")
    if not sent:
        return False
    seen = [part.strip().strip('"') for part in sent.split(",")]
    return etag in seen
