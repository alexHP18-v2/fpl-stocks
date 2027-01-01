import numpy as np
import pandas as pd

from fplstocks import features, model
from fplstocks.scoring import DEFAULT_SCORING


def one_row(**overrides):
    row = {"element": 1, "position": "FWD", "team": 1, "opponent": 2, "home": True,
           "p_start": 1.0, "p60_given_start": 1.0, "p_sub": 0.0,
           "min_long": 90.0, "min_short_start": 50.0, "min_sub": 20.0,
           "xg90": 0.5, "xa90": 0.0, "saves90": 0.0, "yellow90": 0.0, "red90": 0.0, "p_defcon60": 0.0,
           "lam_for": 1.4, "lam_against": 1.4, "base": 1.4, "opp_att": 1.0}
    row.update(overrides)
    return pd.DataFrame([row])


def flat_bonus():
    table = np.zeros((4, 2, 3, 2, 4))
    table[..., 0] = 1.0  # never any bonus
    return table


def run(rows, n=40000, seed=0):
    parts = model.simulate(rows, flat_bonus(), DEFAULT_SCORING, n, np.random.default_rng(seed))
    return model.summarise(rows, parts)


def test_expected_goal_points_match_the_rate():
    out = run(one_row())
    # 0.5 xG per 90 over 90 minutes, 4 points per forward goal, plus 2 appearance points
    assert abs(out["c_goals"].iloc[0] - 0.5 * 4) < 0.05
    assert abs(out["c_appearance"].iloc[0] - 2) < 1e-6


def test_stronger_opponent_defence_lowers_goals():
    weak = run(one_row(lam_for=2.0))["c_goals"].iloc[0]
    strong = run(one_row(lam_for=0.8))["c_goals"].iloc[0]
    assert weak > strong * 2


def test_clean_sheet_probability_is_poisson_zero():
    out = run(one_row(position="DEF", xg90=0.0, lam_against=1.2))
    assert abs(out["c_clean_sheet"].iloc[0] / 4 - np.exp(-1.2)) < 0.01


def test_benched_player_scores_nothing():
    out = run(one_row(p_start=0.0, p_sub=0.0))
    assert out["xp"].iloc[0] == 0
    assert out["p_play"].iloc[0] == 0


def test_double_gameweek_adds_both_matches():
    single = run(one_row())["xp"].iloc[0]
    double = run(pd.concat([one_row(), one_row(opponent=3)], ignore_index=True))
    assert double["n_fixtures"].iloc[0] == 2
    assert abs(double["xp"].iloc[0] - 2 * single) < 0.1


def test_floor_below_mean_below_ceiling():
    out = run(one_row(xg90=0.6, xa90=0.2), n=5000)
    r = out.iloc[0]
    assert r["floor"] <= r["xp"] <= r["ceiling"]
    assert 0 <= r["p_blank"] <= 1 and 0 <= r["p_haul"] <= 1


def test_injury_flag_removes_playing_chance(tables):
    feats = features.build(tables, as_of=18, availability=True)
    f = feats["players"]
    injured = f[(f["status"] == "i") & (f["chance_next"].fillna(0) == 0)]
    assert len(injured) > 0
    assert (injured["p_start"] == 0).all()


def test_calibration_on_simulated_season(tables):
    """Across many gameweeks, average predicted points should be close to average actual points."""
    rng = np.random.default_rng(3)
    preds = pd.concat([model.predict_gameweek(tables, gw, DEFAULT_SCORING, 400, rng) for gw in range(8, 18)])
    actual = tables["matches"].groupby(["element", "gw"])["points"].sum().rename("actual").reset_index()
    j = preds.merge(actual, on=["element", "gw"])
    assert abs(j["xp"].mean() - j["actual"].mean()) / j["actual"].mean() < 0.12
    assert np.corrcoef(j["xp"], j["actual"])[0, 1] > 0.3
