from gocluj_scraper import run


def _patch(monkeypatch, tmp_path, ingest_ok=True):
    triggered = []
    monkeypatch.setattr(run, "run_spider", lambda name, out, max_pages: True)
    monkeypatch.setattr(run, "ingest_files", lambda *a, **k: ingest_ok)
    monkeypatch.setattr(run, "trigger_geocoding", lambda *a, **k: triggered.append(a))
    return triggered


def test_geocoding_skipped_on_dry_run(monkeypatch, tmp_path):
    triggered = _patch(monkeypatch, tmp_path)
    monkeypatch.delenv("INGEST_URL", raising=False)
    assert run.main(["livetickets"]) == 0
    assert triggered == []


def test_geocoding_skipped_when_ingest_fails(monkeypatch, tmp_path):
    triggered = _patch(monkeypatch, tmp_path, ingest_ok=False)
    monkeypatch.setenv("INGEST_URL", "http://api/api/ingest/events")
    assert run.main(["livetickets"]) == 1
    assert triggered == []


def test_geocoding_triggered_after_ingest(monkeypatch, tmp_path):
    triggered = _patch(monkeypatch, tmp_path)
    monkeypatch.setenv("INGEST_URL", "http://api/api/ingest/events")
    monkeypatch.setenv("INGEST_TOKEN", "t")
    assert run.main(["livetickets"]) == 0
    assert triggered == [("http://api/api/ingest/events", "t")]
