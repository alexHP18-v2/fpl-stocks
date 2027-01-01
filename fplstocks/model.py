"""Monte Carlo points model.

For every player fixture, simulate the match N times: does he start, how long does he play,
how many goals/assists, does his team keep a clean sheet, does he hit DefCon, how much bonus.
Score each simulated match with FPL's rules. The average is xP; the spread gives floor,
ceiling, blank and haul chances. A double gameweek adds the simulated scores of both matches.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config, features
from .scoring import POSITIONS, points

COMPONENTS = ["appearance", "goals", "assists", "clean_sheet", "conceded", "saves", "defcon", "cards", "bonus"]


def fixture_rows(feats: dict, fixtures: pd.DataFrame, gw: int) -> pd.DataFrame:
    """One row per (player, fixture) in gameweek `gw`, with expected goals for and against."""
    fx = fixtures[fixtures["gw"] == gw]
    sides = pd.concat([
        pd.DataFrame({"fixture": fx["fixture"], "team": fx["team_h"], "opponent": fx["team_a"], "home": True,
                      "difficulty": fx["difficulty_h"]}),
        pd.DataFrame({"fixture": fx["fixture"], "team": fx["team_a"], "opponent": fx["team_h"], "home": False,
                      "difficulty": fx["difficulty_a"]}),
    ], ignore_index=True)
    rows = feats["players"].merge(sides, on="team", how="inner")
    if rows.empty:
        return rows
    lam_for, lam_against = features.expected_goals(feats["ratings"], rows["team"], rows["opponent"], rows["home"])
    rows["lam_for"], rows["lam_against"] = lam_for, lam_against
    rows["opp_att"] = feats["ratings"]["att"].loc[rows["opponent"]].to_numpy()
    rows["base"] = feats["ratings"]["base"]
    return rows.reset_index(drop=True)


def simulate(rows: pd.DataFrame, bonus_table: np.ndarray, rules: dict, n_sims: int,
             rng: np.random.Generator) -> dict:
    """Simulate every row n_sims times. Returns component arrays of shape (rows, n_sims)."""
    P, N = len(rows), n_sims
    col = lambda name: rows[name].to_numpy(dtype=float)[:, None]  # noqa: E731

    start = rng.random((P, N)) < col("p_start")
    long = start & (rng.random((P, N)) < col("p60_given_start"))
    sub = ~start & (rng.random((P, N)) < col("p_sub"))
    minutes = np.where(long, col("min_long"), np.where(start, col("min_short_start"),
                       np.where(sub, col("min_sub"), 0.0)))
    share = minutes / 90

    # Per-90 rates were stored opponent-neutral, so scale them by this match's expected goals
    ctx_for = col("lam_for") / col("base")
    ctx_against = col("lam_against") / col("base")
    goals = rng.poisson(col("xg90") * ctx_for * share)
    assists = rng.poisson(col("xa90") * ctx_for * share)
    team_conceded = rng.poisson(np.broadcast_to(col("lam_against"), (P, N)))
    conceded = rng.binomial(team_conceded, np.clip(share, 0, 1))
    saves = rng.poisson(col("saves90") * ctx_against * share)
    yellows = (rng.random((P, N)) < col("yellow90") * share).astype(np.int8)
    reds = (rng.random((P, N)) < col("red90") * share).astype(np.int8)

    p_def = np.clip(col("p_defcon60") * np.sqrt(col("opp_att")), 0, 0.95)
    p_def = np.where(long, p_def, p_def * 0.2)
    defcon = (rng.random((P, N)) < p_def) & (minutes > 0)

    # Bonus: look up P(0..3 bonus) for each simulated match's state, then draw
    pos_idx = rows["position"].map({p: i for i, p in enumerate(POSITIONS)}).to_numpy()[:, None]
    ret = np.minimum(goals + assists, features.RETURN_LEVELS - 1)
    cs = (long & (conceded == 0) & np.isin(rows["position"].to_numpy(), ["GKP", "DEF"])[:, None]).astype(int)
    probs = bonus_table[np.broadcast_to(pos_idx, (P, N)), long.astype(int), ret, cs]   # (P, N, 4)
    cum = np.cumsum(probs, axis=-1)
    u = rng.random((P, N))[..., None]
    bonus = np.where(minutes > 0, (u > cum[..., :3]).sum(axis=-1), 0)

    parts = points(rules, rows["position"].to_numpy(), minutes, goals, assists, conceded, saves,
                   yellows, reds, defcon, bonus)
    parts["played"] = (minutes > 0).astype(np.float32)
    return parts


def summarise(rows: pd.DataFrame, parts: dict) -> pd.DataFrame:
    """Collapse simulations to one row per player (adding double-gameweek fixtures together)."""
    if rows.empty:
        return pd.DataFrame()
    ids, idx = np.unique(rows["element"].to_numpy(), return_inverse=True)
    N = parts["total"].shape[1]

    def per_player(arr):
        out = np.zeros((len(ids), N), dtype=np.float32)
        np.add.at(out, idx, arr)
        return out

    total = per_player(parts["total"])
    played_any = np.zeros((len(ids), N), dtype=bool)
    np.logical_or.at(played_any, idx, parts["played"] > 0)
    ordered = np.sort(total, axis=1)
    k_floor = max(1, int(N * config.FLOOR_TAIL))
    k_ceil = max(1, int(N * config.CEILING_TAIL))
    out = pd.DataFrame({
        "element": ids,
        "xp": total.mean(axis=1),
        "sd": total.std(axis=1),
        "floor": ordered[:, :k_floor].mean(axis=1),
        "ceiling": ordered[:, -k_ceil:].mean(axis=1),
        "p10": np.percentile(total, 10, axis=1),
        "p90": np.percentile(total, 90, axis=1),
        "p_blank": (total <= config.BLANK_POINTS).mean(axis=1),
        "p_haul": (total >= config.HAUL_POINTS).mean(axis=1),
        "p_play": played_any.mean(axis=1),
        "n_fixtures": np.bincount(idx),
    })
    for c in COMPONENTS:
        out[f"c_{c}"] = per_player(parts[c]).mean(axis=1)
    return out


def predict_gameweek(tables: dict, gw: int, rules: dict, n_sims: int, rng: np.random.Generator,
                     availability: bool = False, feats: dict | None = None) -> pd.DataFrame:
    """Predict every player's points for `gw` using only matches before `gw`.

    Players with no fixture that gameweek get xP 0 and n_fixtures 0.
    """
    feats = feats or features.build(tables, as_of=gw, availability=availability)
    rows = fixture_rows(feats, tables["fixtures"], gw)
    summary = summarise(rows, simulate(rows, feats["bonus"], rules, n_sims, rng)) if len(rows) else pd.DataFrame()
    base = feats["players"][["element", "p_start", "xg90", "xa90", "p_defcon60"]].copy()
    if "availability" in feats["players"]:
        base["availability"] = feats["players"]["availability"]
    out = base.merge(summary, on="element", how="left") if len(summary) else base
    fill = {c: 0.0 for c in out.columns if c not in base.columns}
    out = out.fillna(fill)
    out["n_fixtures"] = out.get("n_fixtures", 0).astype(int)
    out["gw"] = gw
    return out
