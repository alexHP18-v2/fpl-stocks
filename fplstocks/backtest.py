"""Walk-forward backtest: how good were past predictions, compared with simple baselines?

Each gameweek's prediction was made using only earlier gameweeks (see features.py), so this
is a fair test of how the model would have done in real time.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def actual_points(tables: dict) -> pd.DataFrame:
    """Points per player per gameweek (doubles summed), only where he was at a club with a fixture."""
    m = tables["matches"]
    return m.groupby(["element", "gw"]).agg(actual=("points", "sum"), minutes=("minutes", "sum")).reset_index()


def trailing_average(actual: pd.DataFrame, window: int = 4) -> pd.DataFrame:
    """Baseline: each player's average points over his previous `window` gameweeks."""
    a = actual.sort_values(["element", "gw"]).copy()
    a["trailing"] = (a.groupby("element")["actual"]
                     .transform(lambda s: s.shift(1).rolling(window, min_periods=1).mean()).fillna(0.0))
    return a[["element", "gw", "trailing"]]


def _metrics(pred: np.ndarray, actual: np.ndarray) -> dict:
    if len(pred) < 3:
        return {"n": int(len(pred)), "rmse": None, "mae": None, "corr": None, "rank_corr": None}
    err = pred - actual
    rank = pd.Series(pred).rank().corr(pd.Series(actual).rank())
    corr = np.corrcoef(pred, actual)[0, 1] if np.std(pred) > 0 else 0.0
    return {"n": int(len(pred)), "rmse": float(np.sqrt(np.mean(err ** 2))), "mae": float(np.mean(np.abs(err))),
            "corr": float(corr), "rank_corr": float(rank), "mean_pred": float(pred.mean()),
            "mean_actual": float(actual.mean())}


def run(predictions: pd.DataFrame, tables: dict, snapshots: list[dict] | None = None) -> dict:
    """Score walk-forward predictions. `predictions` needs element, gw, xp (one row per player-gw)."""
    if predictions.empty:
        return {"available": False}
    actual = actual_points(tables)
    d = predictions[["element", "gw", "xp"]].merge(actual, on=["element", "gw"], how="inner")
    d = d.merge(trailing_average(actual), on=["element", "gw"], how="left")

    # Only judge players who had appeared at least once before that gameweek
    first_app = actual[actual["minutes"] > 0].groupby("element")["gw"].min()
    d = d[d["gw"] > d["element"].map(first_app).fillna(99)]
    d = d.merge(tables["players"][["element", "position"]], on="element", how="left")

    has_fpl = False
    if snapshots:
        ep = pd.DataFrame(snapshots).sort_values("taken").groupby(["element", "gw"])["ep_next"].last().reset_index()
        d = d.merge(ep, on=["element", "gw"], how="left")
        has_fpl = d["ep_next"].notna().any()

    methods = {"model": "xp", "trailing_4gw": "trailing"}
    result = {"available": True, "gws": sorted(int(g) for g in d["gw"].unique()),
              "overall": {}, "by_position": {}, "by_gw": [], "top_decile": {}}
    for name, col in methods.items():
        result["overall"][name] = _metrics(d[col].to_numpy(), d["actual"].to_numpy())
        result["by_position"][name] = {pos: _metrics(g[col].to_numpy(), g["actual"].to_numpy())
                                       for pos, g in d.groupby("position")}
    if has_fpl:
        sub = d[d["ep_next"].notna()]
        result["overall"]["fpl_ep_next"] = _metrics(sub["ep_next"].to_numpy(), sub["actual"].to_numpy())
        result["overall"]["model_same_gws"] = _metrics(sub["xp"].to_numpy(), sub["actual"].to_numpy())

    for gw, g in d.groupby("gw"):
        row = {"gw": int(gw)}
        for name, col in methods.items():
            row[name] = float(np.sqrt(np.mean((g[col] - g["actual"]) ** 2)))
        result["by_gw"].append(row)

    # Top decile: average actual points of each method's top 10% picks, per gameweek
    for name, col in methods.items():
        picks = d.groupby("gw", group_keys=False).apply(lambda g: g.nlargest(max(1, len(g) // 10), col))
        result["top_decile"][name] = float(picks["actual"].mean())
    result["top_decile"]["everyone"] = float(d["actual"].mean())
    return result
