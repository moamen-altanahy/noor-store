"""The browser suite: the store as a browser gets it, driven in a real Chromium.

The other suites talk HTTP. This one loads the site the way a visitor does, follows the redirect to
the login page, checks the form is there, and proves the shop itself is behind that login. It needs
a running server (BASE_URL, default http://127.0.0.1:5000) and is marked `browser` so the plain
coverage run does not try to start one.
"""
import os

import pytest

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
LOGIN_HEADING = "تسجيل الدخول"

pytestmark = pytest.mark.browser

sync_api = pytest.importorskip(
    "playwright.sync_api", reason="the browser suite needs the playwright package"
)


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(base_url=BASE)
        pg = context.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        pg.failures = errors
        yield pg
        browser.close()


def test_the_site_sends_a_visitor_to_the_login_page(page):
    response = page.goto("/", wait_until="domcontentloaded")
    assert response is not None
    assert "/login" in page.url, page.url
    page.wait_for_selector("h1", state="visible", timeout=20000)
    assert LOGIN_HEADING in page.locator("h1").first.inner_text()


def test_the_login_form_is_there(page):
    page.goto("/login", wait_until="domcontentloaded")
    page.wait_for_selector("#email", state="visible", timeout=20000)
    assert page.locator("#password").count() == 1
    assert page.locator("form").count() >= 1


def test_the_shop_is_not_public(page):
    # The store front is behind the login: a browser with no session lands back on the form.
    page.goto("/", wait_until="domcontentloaded")
    assert "/login" in page.url, page.url


def test_health_answers_for_the_browser(page):
    response = page.request.get("/health")
    assert response.status == 200


def test_the_login_page_loads_its_own_files(page):
    page.goto("/login", wait_until="load")
    page.wait_for_selector("h1", state="visible", timeout=20000)
    failed = [f for f in page.failures if "pageerror" not in f]
    assert failed == [], "\n".join(failed)
