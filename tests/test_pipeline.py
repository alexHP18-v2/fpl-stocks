"""End to end: `python build.py --demo` writes a complete, valid dataset for the website."""
import json

import pytest

import build
from fplstocks import config

CATEGORIES = {"Premium", "Safe", "Volatile", "Avoid"}


@pytest.fixture(scope="module")
def payload(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "WEB_DATA_DIR", out / "web" / "data")
    mp.setattr(config, "PROCESSED_DIR", out / "processed")
    assert build.main(["--demo", "--sims", "800"]) == 0
    text = (out / "web" / "data" / "data.js").read_text()
    mp.undo()
    assert text.startswith("window.FPL_DATA = ")
    return json.loads(text[len("window.FPL_DATA = "):].rstrip().rstrip(";"))


def test_every_player_is_exported_with_a_category(payload):
    players = payload["players"]
    assert len(players) == payload["meta"]["n_players"] > 400
    for p in players:
        assert p["category"] in CATEGORIES
        assert p["xp"] >= 0
        assert p["floor"] <= p["xp"] + 1e-6 <= p["ceiling"] + 2e-6 or p["xp"] == 0
        assert len(p["outlook"]) >= 1


def test_history_ends_with_the_unplayed_next_gameweek(payload):
    next_gw = payload["meta"]["next_gw"]
    for rows in payload["history"].values():
        assert rows[-1][0] == next_gw
        assert rows[-1][4] is None                      # actual points unknown yet
        assert [r[0] for r in rows] == sorted(r[0] for r in rows)
    complete = [rows for rows in payload["history"].values() if all(r[4] is not None for r in rows[:-1])]
    assert len(complete) > 0.9 * len(payload["history"])  # only late signings have gaps


def test_backtest_beats_the_baseline_on_simulated_data(payload):
    b = payload["backtest"]
    assert b["available"]
    assert b["overall"]["model"]["rmse"] < b["overall"]["trailing_4gw"]["rmse"]
    assert b["top_decile"]["model"] > b["top_decile"]["everyone"]


def test_demo_team_is_a_legal_squad(payload):
    team = payload["my_team"]
    ids = [p["element"] for p in team["picks"]]
    assert len(ids) == len(set(ids)) == 15
    by_id = {p["id"]: p for p in payload["players"]}
    positions = [by_id[i]["pos"] for i in ids]
    assert positions.count("GKP") == 2 and positions.count("DEF") == 5
    assert positions.count("MID") == 5 and positions.count("FWD") == 3
    clubs = [by_id[i]["team"] for i in ids]
    assert max(clubs.count(c) for c in clubs) <= 3
    assert sum(by_id[i]["price"] for i in ids) + team["bank"] <= 100.05
