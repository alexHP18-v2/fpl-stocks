"""Pick categories (Premium / Safe / Volatile / Avoid) and tags (Differential, Value, ...)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def season_stats(tables: dict, before_gw: int, rules: dict) -> pd.DataFrame:
    """Season-to-date totals per player, plus how far goals/assists ran above or below xG/xA."""
    m = tables["matches"]
    m = m[m["gw"] < before_gw]
    by_gw = m.groupby(["element", "gw"]).agg(points=("points", "sum"), minutes=("minutes", "sum")).reset_index()
    played = by_gw[by_gw["minutes"] > 0]
    s = m.groupby("element").agg(
        points=("points", "sum"), minutes=("minutes", "sum"), goals=("goals", "sum"),
        assists=("assists", "sum"), xg=("xg", "sum"), xa=("xa", "sum"), bonus=("bonus", "sum"),
        defcon_hits=("defcon_hit", "sum"), starts=("starts", "sum"),
    )
    s["volatility"] = played.groupby("element")["points"].std().reindex(s.index).fillna(0.0)
    s["games"] = played.groupby("element").size().reindex(s.index).fillna(0).astype(int)
    pos = tables["players"].set_index("element")["position"].reindex(s.index)
    goal_pts = pos.map(rules["goals_scored"]).fillna(4)
    # Positive = scoring fewer FPL points from goals/assists than his chances deserved
    s["attack_gap_pts"] = (s["xg"] - s["goals"]) * goal_pts + (s["xa"] - s["assists"]) * rules["assists"]
    return s.reset_index()


def assign(pred: pd.DataFrame, players: pd.DataFrame, stats: pd.DataFrame,
           previous: pd.DataFrame | None) -> pd.DataFrame:
    """Add `category` and `tags` to next-gameweek predictions."""
    d = pred.merge(players[["element", "position", "price", "ownership", "status", "chance_next"]],
                   on="element", how="left")
    d = d.merge(stats[["element", "minutes", "attack_gap_pts"]].rename(columns={"minutes": "season_minutes"}),
                on="element", how="left").fillna({"season_minutes": 0, "attack_gap_pts": 0})
    d["xp_per_fixture"] = d["xp"] / d["n_fixtures"].clip(lower=1)
    if previous is not None and len(previous):
        prev = previous.set_index("element")
        prev_pf = (prev["xp"] / prev["n_fixtures"].clip(lower=1)).reindex(d["element"]).to_numpy()
        d["xp_change"] = d["xp_per_fixture"].to_numpy() - np.nan_to_num(prev_pf, nan=0.0)
    else:
        d["xp_change"] = 0.0
    d["xp_per_m"] = d["xp"] / d["price"]

    contender = (d["p_play"] >= config.CONTENDER_P_PLAY) & (d["n_fixtures"] > 0)
    d["contender"] = contender
    d["category"] = "Avoid"
    for pos, g in d[contender].groupby("position"):
        hi_floor = g["floor"] >= g["floor"].median()
        hi_ceil = g["ceiling"] >= g["ceiling"].median()
        cat = np.select([hi_floor & hi_ceil, hi_floor, hi_ceil], ["Premium", "Safe", "Volatile"], "Avoid")
        d.loc[g.index, "category"] = cat

    xp_q75 = d[contender].groupby("position")["xp"].quantile(0.75)
    value_cut = d.loc[contender, "xp_per_m"].quantile(0.85) if contender.any() else np.inf

    tags = []
    for _, r in d.iterrows():
        t = []
        if r["n_fixtures"] == 0:
            t.append("No fixture")
        elif r["n_fixtures"] >= 2:
            t.append("Double gameweek")
        if r["status"] == "i" or r["status"] == "s":
            t.append("Injured" if r["status"] == "i" else "Suspended")
        elif r["status"] == "d":
            t.append("Doubtful")
        if not r["contender"] and r["n_fixtures"] > 0 and r["status"] == "a":
            t.append("Unlikely to play")
        if r["contender"]:
            if r["ownership"] < config.DIFFERENTIAL_OWNERSHIP and r["xp"] >= xp_q75.get(r["position"], np.inf):
                t.append("Differential")
            if r["xp_per_m"] >= value_cut:
                t.append("Value")
            if r["season_minutes"] >= 450 and r["attack_gap_pts"] >= 6:
                t.append("Undervalued")
            if r["season_minutes"] >= 450 and r["attack_gap_pts"] <= -8:
                t.append("Overperforming")
            if r["xp_change"] >= 1.0:
                t.append("Rising")
            elif r["xp_change"] <= -1.0:
                t.append("Falling")
        tags.append(t)
    d["tags"] = tags
    return d
