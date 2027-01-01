"""Download FPL data, with a cache so a rerun on the same day doesn't re-download ~700 players."""
from __future__ import annotations

import gzip
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import config

HEADERS = {"User-Agent": "fpl-stocks (personal project)"}


def fetch_json(endpoint: str, session: requests.Session | None = None, retries: int = 3):
    """GET one endpoint under the FPL API, retrying briefly on network errors or 5xx/429."""
    session = session or requests.Session()
    url = config.BASE_URL + endpoint
    for attempt in range(1, retries + 1):
        try:
            response = session.get(url, headers=HEADERS, timeout=30)
            if response.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * attempt)
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == retries:
                raise
            time.sleep(2 * attempt)


def _read(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f)


def download_all(refresh: bool = False, verbose: bool = True) -> dict:
    """Return {"bootstrap", "fixtures", "summaries": {player_id: summary}}.

    Files are cached in data/cache/<today UTC>/. Pass refresh=True to ignore the cache.
    """
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cache = config.CACHE_DIR / day
    session = requests.Session()

    def cached(name: str, endpoint: str):
        path = cache / f"{name}.json.gz"
        if path.exists() and not refresh:
            return _read(path)
        data = fetch_json(endpoint, session)
        _write(path, data)
        return data

    bootstrap = cached("bootstrap-static", "bootstrap-static/")
    fixtures = cached("fixtures", "fixtures/")

    summaries = {}
    ids = [p["id"] for p in bootstrap["elements"]]
    for i, pid in enumerate(ids, 1):
        path = cache / "element-summary" / f"{pid}.json.gz"
        if path.exists() and not refresh:
            summaries[pid] = _read(path)
            continue
        summaries[pid] = fetch_json(f"element-summary/{pid}/", session)
        _write(path, summaries[pid])
        time.sleep(config.REQUEST_DELAY_SECONDS)
        if verbose and (i % 50 == 0 or i == len(ids)):
            print(f"  player histories: {i}/{len(ids)}", flush=True)

    return {"bootstrap": bootstrap, "fixtures": fixtures, "summaries": summaries}


def save_snapshot(raw: dict) -> Path:
    """Save bootstrap + fixtures into data/raw/<UTC time>/, same format as snapshot.py."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%MZ")
    folder = config.RAW_DIR / stamp
    _write(folder / "bootstrap-static.json.gz", raw["bootstrap"])
    _write(folder / "fixtures.json.gz", raw["fixtures"])
    return folder


SNAPSHOT_WINDOW_HOURS = 30


def should_snapshot(bootstrap: dict, now: datetime | None = None) -> bool:
    """True once per gameweek: inside the 30 hours before the deadline, if none saved yet in that window.

    Keeps the repo small when build.py runs on a schedule, while still capturing FPL's
    pre-deadline prices, injury flags and ep_next for the backtest.
    """
    now = now or datetime.now(timezone.utc)
    upcoming = next((e for e in bootstrap.get("events", []) if e.get("is_next")), None)
    if not upcoming or not upcoming.get("deadline_time"):
        return False
    deadline = datetime.strptime(upcoming["deadline_time"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    window_start = deadline - timedelta(hours=SNAPSHOT_WINDOW_HOURS)
    if not (window_start <= now < deadline):
        return False
    if config.RAW_DIR.exists():
        for folder in config.RAW_DIR.iterdir():
            try:
                taken = datetime.strptime(folder.name, "%Y-%m-%dT%H-%MZ").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if window_start <= taken < deadline:
                return False
    return True


def download_team(team_id: int, gameweek: int) -> dict | None:
    """Public (no login) squad for a manager as of the last deadline. None if unavailable."""
    session = requests.Session()
    try:
        entry = fetch_json(f"entry/{team_id}/", session)
        picks = fetch_json(f"entry/{team_id}/event/{gameweek}/picks/", session)
    except requests.RequestException as error:
        print(f"  could not load team {team_id}: {error}")
        return None
    history = picks.get("entry_history") or {}
    return {
        "team_id": team_id,
        "name": entry.get("name", f"Team {team_id}"),
        "gameweek": gameweek,
        "bank": (history.get("bank") or 0) / 10,
        "picks": [
            {"element": p["element"], "slot": p["position"], "multiplier": p["multiplier"],
             "is_captain": p.get("is_captain", False), "is_vice_captain": p.get("is_vice_captain", False)}
            for p in picks.get("picks", [])
        ],
    }


def load_snapshots() -> list[dict]:
    """Every saved snapshot's ep_next, tagged with the gameweek it was predicting.

    Used as a baseline in the backtest: FPL's own prediction, captured before the deadline.
    """
    rows = []
    if not config.RAW_DIR.exists():
        return rows
    for folder in sorted(config.RAW_DIR.iterdir()):
        path = folder / "bootstrap-static.json.gz"
        if not path.exists():
            continue
        try:
            bootstrap = _read(path)
        except (OSError, json.JSONDecodeError):
            continue
        upcoming = next((e for e in bootstrap.get("events", []) if e.get("is_next")), None)
        if not upcoming:
            continue
        for p in bootstrap.get("elements", []):
            try:
                ep = float(p.get("ep_next"))
            except (TypeError, ValueError):
                continue
            rows.append({"element": p["id"], "gw": upcoming["id"], "ep_next": ep, "taken": folder.name})
    return rows
