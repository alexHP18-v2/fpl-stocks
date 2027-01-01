"""The most important test: a prediction for gameweek G must not change if data from G onward changes."""
import copy

import numpy as np
import pandas as pd

from fplstocks import model
from fplstocks.scoring import DEFAULT_SCORING


def predict(tables, gw):
    return model.predict_gameweek(tables, gw, DEFAULT_SCORING, 500, np.random.default_rng(0)).set_index("element")["xp"]


def test_future_data_cannot_change_a_prediction(tables):
    gw = 10
    before = predict(tables, gw)

    tampered = copy.deepcopy(tables)
    future = tampered["matches"]["gw"] >= gw
    tampered["matches"].loc[future, ["xg", "xa", "goals", "assists", "points"]] *= 10
    tampered["matches"].loc[future, "minutes"] = 90
    tampered["matches"].loc[future, "starts"] = 1
    tm_future = tampered["team_matches"]["gw"] >= gw
    tampered["team_matches"].loc[tm_future, ["xg_for", "goals_for"]] *= 10

    after = predict(tampered, gw)
    pd.testing.assert_series_equal(before, after)


def test_past_data_does_change_predictions(tables):
    """Sanity check for the test above: changing the past *should* move predictions."""
    gw = 10
    before = predict(tables, gw)
    tampered = copy.deepcopy(tables)
    past = tampered["matches"]["gw"] < gw
    tampered["matches"].loc[past, "xg"] *= 3
    after = predict(tampered, gw)
    assert (after - before).abs().max() > 0.1
