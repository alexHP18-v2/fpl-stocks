"""
snapshot.py: save a copy of FPL's live data.

Run it before every gameweek deadline:

    python snapshot.py

It creates a folder named after the current time (UTC), for example
    data/raw/2026-12-25T06-53Z/bootstrap-static.json.gz
    data/raw/2026-12-25T06-53Z/fixtures.json.gz

Why: the FPL API only ever shows *current* prices, injury flags and
FPL's own prediction (ep_next). Saving them before each deadline builds
a clean history you can test the model against later, using only what
was known at the time.
"""

import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://fantasy.premierleague.com/api/"
ENDPOINTS = ["bootstrap-static/", "fixtures/"]  # the trailing slash matters
RAW_DIR = Path("data/raw")


def fetch(endpoint: str) -> dict | list:
    """Download one endpoint and return the parsed JSON."""
    response = requests.get(
        BASE_URL + endpoint,
        headers={"User-Agent": "fpl-stocks (personal project)"},
        timeout=30,
    )
    response.raise_for_status()  # stop with an error on a 404, 500, etc.
    return response.json()


def save(data: dict | list, folder: Path, name: str) -> Path:
    """Write the JSON gzip-compressed, which makes it about 10x smaller."""
    path = folder / f"{name}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f)
    return path


def summarise(bootstrap: dict) -> None:
    """Print a quick check so you can see the download worked."""
    events = bootstrap["events"]  # "events" is FPL's word for gameweeks
    current = next((e for e in events if e["is_current"]), None)
    upcoming = next((e for e in events if e["is_next"]), None)

    print(f"Players: {len(bootstrap['elements'])}, teams: {len(bootstrap['teams'])}")
    if current:
        print(f"Current gameweek: {current['name']}")
    if upcoming:
        print(f"Next deadline: {upcoming['name']} at {upcoming['deadline_time']} (UTC)")


def main() -> None:
    # No colons in the folder name, so it also works on Windows
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%MZ")
    folder = RAW_DIR / stamp
    folder.mkdir(parents=True, exist_ok=True)

    for endpoint in ENDPOINTS:
        name = endpoint.strip("/")
        try:
            data = fetch(endpoint)
        except requests.RequestException as error:
            print(f"Could not download {endpoint}: {error}")
            sys.exit(1)

        path = save(data, folder, name)
        print(f"Saved {path}")
        if name == "bootstrap-static":
            summarise(data)


if __name__ == "__main__":
    main()
