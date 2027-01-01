import pandas as pd

from fplstocks import backtest, clean


def test_tables_have_expected_shapes(tables, raw):
    assert len(tables["players"]) == len(raw["bootstrap"]["elements"])
    assert tables["matches"]["xg"].dtype.kind == "f"          # text numbers converted
    assert tables["players"]["price"].between(3.5, 16).all()  # tenths converted to £m
    assert set(tables["players"]["position"]) == {"GKP", "DEF", "MID", "FWD"}
    finished = tables["fixtures"]["finished"].sum()
    assert len(tables["team_matches"]) == 2 * finished


def test_defcon_uses_the_right_actions_per_position():
    m = pd.DataFrame({
        "position": ["DEF", "MID", "DEF"],
        "clearances_blocks_interceptions": [6, 6, 0], "tackles": [4, 3, 0], "recoveries": [5, 5, 0],
        "defensive_contribution": [0, 0, 0],
    })
    assert list(clean._defcon_count(m)) == [10, 14, 0]
    # If FPL only sends the total, use it
    m2 = m.assign(clearances_blocks_interceptions=0, tackles=0, recoveries=0, defensive_contribution=[11, 12, 3])
    assert list(clean._defcon_count(m2)) == [11, 12, 3]


def test_trailing_average_only_uses_earlier_gameweeks():
    actual = pd.DataFrame({"element": [1] * 6, "gw": [1, 2, 3, 4, 5, 6], "actual": [2, 4, 6, 8, 100, 0],
                           "minutes": [90] * 6})
    t = backtest.trailing_average(actual, window=4).set_index("gw")["trailing"]
    assert t[1] == 0                    # nothing before GW1
    assert t[5] == (2 + 4 + 6 + 8) / 4  # GW5's own 100 points not included
    assert t[6] == (4 + 6 + 8 + 100) / 4


def test_messy_api_fields_are_handled(raw):
    """Missing optional fields and None values shouldn't crash cleaning."""
    import copy
    messy = copy.deepcopy(raw)
    for e in messy["bootstrap"]["elements"][:5]:
        e.pop("news", None)
        e["chance_of_playing_next_round"] = None
        e["ep_next"] = None
    for s in list(messy["summaries"].values())[:5]:
        for r in s["history"]:
            r.pop("defensive_contribution", None)
            r.pop("recoveries", None)
    messy["fixtures"][-1]["event"] = None   # a postponed fixture with no gameweek yet
    t = clean.tables(messy)
    assert len(t["players"]) == len(raw["bootstrap"]["elements"])
