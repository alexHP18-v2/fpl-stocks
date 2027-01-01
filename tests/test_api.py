"""The download code, with the network replaced by the simulated season."""
from fplstocks import api, config


def test_download_all_fetches_and_caches(raw, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(config, "REQUEST_DELAY_SECONDS", 0)
    calls = []

    def fake_fetch(endpoint, session=None, retries=3):
        calls.append(endpoint)
        if endpoint == "bootstrap-static/":
            return raw["bootstrap"]
        if endpoint == "fixtures/":
            return raw["fixtures"]
        pid = int(endpoint.split("/")[1])
        return raw["summaries"][pid]

    monkeypatch.setattr(api, "fetch_json", fake_fetch)
    first = api.download_all(verbose=False)
    assert len(first["summaries"]) == len(raw["bootstrap"]["elements"])
    n_calls = len(calls)
    assert n_calls == 2 + len(raw["bootstrap"]["elements"])
    assert all(e.endswith("/") for e in calls)          # FPL needs the trailing slash

    second = api.download_all(verbose=False)            # same day: served from cache
    assert len(calls) == n_calls
    assert second["summaries"].keys() == first["summaries"].keys()


def test_one_snapshot_per_gameweek_near_the_deadline(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    boot = {"events": [{"id": 20, "is_next": True, "deadline_time": "2027-01-10T11:00:00Z"}]}
    at = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)  # noqa: E731
    assert not api.should_snapshot(boot, at("2027-01-08 12:00"))   # too early
    assert api.should_snapshot(boot, at("2027-01-09 20:00"))       # inside the 30h window
    (tmp_path / "raw" / "2027-01-09T18-00Z").mkdir(parents=True)
    assert not api.should_snapshot(boot, at("2027-01-10 02:00"))   # already saved one
    assert not api.should_snapshot(boot, at("2027-01-10 12:00"))   # deadline passed


def test_snapshot_round_trip(raw, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    api.save_snapshot(raw)
    rows = api.load_snapshots()
    next_gw = next(e["id"] for e in raw["bootstrap"]["events"] if e["is_next"])
    assert rows and all(r["gw"] == next_gw for r in rows)
