"""The operations surface: health, status page, generated numbers file, error sink."""


def test_health_answers_without_a_login(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.get_json()
    assert body["status"] == "ok"
    assert body["checks"]["db"]["ok"] is True


def test_health_echoes_the_request_id(client):
    r = client.get("/health", headers={"X-Request-ID": "noor-ops-1234"})
    assert r.headers.get("X-Request-ID") == "noor-ops-1234"


def test_status_json_is_served(client):
    r = client.get("/status.json")
    assert r.status_code == 200
    assert "generated" in r.get_json()


def test_status_page_renders(client):
    r = client.get("/status")
    assert r.status_code == 200
    assert "Production status" in r.get_data(as_text=True)


def test_error_sink_stores_a_report_and_refuses_an_empty_one(client):
    ok = client.post("/api/errors", json={"message": "unit test error", "url": "http://x/"})
    assert ok.status_code == 200
    assert ok.get_json()["stored"] is True
    assert client.post("/api/errors", json={}).status_code == 400
    assert client.get("/api/errors/summary").get_json()["count"] >= 1


def test_the_existing_healthz_alias_still_answers(client):
    assert client.get("/healthz").status_code == 200


def test_api_metrics_reports_latency_percentiles(client):
    client.get("/health")
    r = client.get("/api/metrics")
    assert r.status_code == 200
    body = r.get_json()
    assert body["requests"] >= 1
    assert isinstance(body["errors5xx"], int)
    assert body["latencyMs"]["p50"] is not None
    assert body["latencyMs"]["p95"] >= body["latencyMs"]["p50"]
    assert "per process" in body["note"]
