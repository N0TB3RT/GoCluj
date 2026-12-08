from app.routers import ingest as ingest_router

URL = "/api/ingest/geocode"


def test_missing_token_is_401(client):
    assert client.post(URL).status_code == 401


def test_starts_background_run(client, ingest_token, monkeypatch):
    calls = []
    monkeypatch.setattr(ingest_router, "run_geocoding_job", lambda: calls.append(1))

    resp = client.post(URL, headers={"X-Ingest-Token": ingest_token})

    assert resp.status_code == 202
    assert resp.json() == {"status": "started"}
    assert calls == [1]
    assert not ingest_router._geocoding_lock.locked()  # released after the run


def test_already_running_when_lock_held(client, ingest_token, monkeypatch):
    calls = []
    monkeypatch.setattr(ingest_router, "run_geocoding_job", lambda: calls.append(1))

    assert ingest_router._geocoding_lock.acquire(blocking=False)
    try:
        resp = client.post(URL, headers={"X-Ingest-Token": ingest_token})
    finally:
        ingest_router._geocoding_lock.release()

    assert resp.status_code == 202
    assert resp.json() == {"status": "already_running"}
    assert calls == []
