"""Everything the model needs to know about teams and players, using only matches before `as_of`.

The `as_of` cut-off is what prevents data leakage: predictions for gameweek 10 are built only
from gameweeks 1-9. tests/test_no_leakage.py checks this.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .scoring import POSITIONS

BONUS_LEVELS = 4          # 0, 1, 2, 3 bonus points
RETURN_LEVELS = 3         # 0, 1, 2+ goals + assists


def recency_weight(gw: pd.Series, as_of: int, half_life: float) -> pd.Series:
    """1.0 for last gameweek's match, 0.5 for one `half_life` gameweeks earlier, and so on."""
    return 0.5 ** ((as_of - 1 - gw) / half_life)


# --------------------------------------------------------------------------- teams

def team_ratings(team_matches: pd.DataFrame, team_ids, as_of: int) -> dict:
    """Attack and defence multipliers per team, fitted on opponent-adjusted xG.

    Expected goals for team t at home against o = base * att[t] * dfn[o] * home.
    att > 1 means a better attack than average; dfn > 1 means a leakier defence.
    """
    team_ids = list(team_ids)
    att = pd.Series(1.0, index=team_ids)
    dfn = pd.Series(1.0, index=team_ids)
    d = team_matches[team_matches["gw"] < as_of]
    if d.empty:
        return {"att": att, "dfn": dfn, "base": 1.35, "home": 1.08}

    w = recency_weight(d["gw"], as_of, config.HALF_LIFE_TEAMS_GWS).to_numpy()
    y_for = (0.8 * d["xg_for"] + 0.2 * d["goals_for"]).to_numpy()
    y_against = (0.8 * d["xg_against"] + 0.2 * d["goals_against"]).to_numpy()
    home = d["home"].to_numpy()
    base = float(np.average(y_for, weights=w))
    ratio = np.average(y_for[home], weights=w[home]) / max(np.average(y_for[~home], weights=w[~home]), 1e-6)
    h = float(np.clip(np.sqrt(ratio), 1.0, 1.2))
    hf = np.where(home, h, 1 / h)
    team, opp = d["team"].to_numpy(), d["opponent"].to_numpy()
    k = config.PRIOR_TEAM_MATCHES

    for _ in range(10):
        a_obs = y_for / (base * dfn.loc[opp].to_numpy() * hf)
        d_obs = y_against / (base * att.loc[opp].to_numpy() / hf)
        att = (pd.Series(w * a_obs).groupby(team).sum() + k) / (pd.Series(w).groupby(team).sum() + k)
        dfn = (pd.Series(w * d_obs).groupby(team).sum() + k) / (pd.Series(w).groupby(team).sum() + k)
        att = att.reindex(team_ids, fill_value=1.0)
        dfn = dfn.reindex(team_ids, fill_value=1.0)
        att /= np.exp(np.log(att).mean())
        dfn /= np.exp(np.log(dfn).mean())
    return {"att": att, "dfn": dfn, "base": base, "home": h}


def expected_goals(ratings: dict, team, opponent, home) -> tuple[np.ndarray, np.ndarray]:
    """Expected goals for and against for arrays of (team, opponent, home)."""
    team, opponent = np.asarray(team), np.asarray(opponent)
    hf = np.where(np.asarray(home, dtype=bool), ratings["home"], 1 / ratings["home"])
    att, dfn, base = ratings["att"], ratings["dfn"], ratings["base"]
    lam_for = base * att.loc[team].to_numpy() * dfn.loc[opponent].to_numpy() * hf
    lam_against = base * att.loc[opponent].to_numpy() * dfn.loc[team].to_numpy() / hf
    return lam_for, lam_against


# --------------------------------------------------------------------------- players

def player_features(tables: dict, as_of: int, ratings: dict) -> pd.DataFrame:
    players = tables["players"][["element", "name", "team", "position", "price", "ownership",
                                 "status", "chance_next"]].copy()
    m = tables["matches"]
    m = m[m["gw"] < as_of].copy()

    lam_for, lam_against = expected_goals(ratings, m["team"], m["opponent"], m["was_home"])
    m["ctx_for"] = lam_for / ratings["base"]
    m["ctx_against"] = lam_against / ratings["base"]
    m["w_r"] = recency_weight(m["gw"], as_of, config.HALF_LIFE_RATES_GWS)
    m["w_m"] = recency_weight(m["gw"], as_of, config.HALF_LIFE_MINUTES_GWS)
    m["long"] = m["minutes"] >= 60
    m["sub"] = (m["starts"] == 0) & (m["minutes"] > 0)
    m["short_start"] = (m["starts"] > 0) & (m["minutes"] < 60)

    wr = m["w_r"]
    agg = pd.DataFrame({
        "w_min": wr * m["minutes"],
        "w_xg": wr * m["xg"] / m["ctx_for"],            # opponent-neutral
        "w_xa": wr * m["xa"] / m["ctx_for"],
        "w_saves": wr * m["saves"] / m["ctx_against"],
        "w_yellow": wr * m["yellows"],
        "w_red": wr * m["reds"],
        "w_long": wr * m["long"],
        "w_defcon": wr * (m["defcon_hit"] & m["long"]),
        "wm": m["w_m"],
        "wm_start": m["w_m"] * m["starts"],
        "wm_start60": m["w_m"] * ((m["starts"] > 0) & m["long"]),
        "wm_nostart": m["w_m"] * (1 - m["starts"]),
        "wm_sub": m["w_m"] * m["sub"],
        "element": m["element"], "position": m["position"],
    })
    per_player = agg.groupby("element").sum(numeric_only=True)
    per_pos = agg.groupby("position").sum(numeric_only=True)

    f = players.merge(per_player, left_on="element", right_index=True, how="left").fillna(
        {c: 0.0 for c in per_player.columns})

    pm = config.PRIOR_MINUTES
    for stat, out in (("w_xg", "xg90"), ("w_xa", "xa90"), ("w_saves", "saves90"),
                      ("w_yellow", "yellow90"), ("w_red", "red90")):
        prior90 = (per_pos[stat] / per_pos["w_min"].clip(lower=1) * 90).reindex(POSITIONS).fillna(0.0)
        prior = f["position"].map(prior90).fillna(0.0)
        f[out] = (f[stat] + prior * pm / 90) / (f["w_min"] + pm) * 90

    prior_defcon = (per_pos["w_defcon"] / per_pos["w_long"].clip(lower=1e-9)).reindex(POSITIONS).fillna(0.0)
    k = config.PRIOR_DEFCON_MATCHES
    f["p_defcon60"] = (f["w_defcon"] + f["position"].map(prior_defcon) * k) / (f["w_long"] + k)
    f.loc[f["position"] == "GKP", "p_defcon60"] = 0.0

    ks = config.PRIOR_START_MATCHES
    prior_start = (per_pos["wm_start"] / per_pos["wm"].clip(lower=1e-9)).reindex(POSITIONS)
    prior_start = f["position"].map(prior_start).fillna(config.PRIOR_START_RATE)
    f["p_start"] = (f["wm_start"] + prior_start * ks) / (f["wm"] + ks)
    f["p60_given_start"] = (f["wm_start60"] + 0.85 * 2) / (f["wm_start"] + 2)
    f["p_sub"] = (f["wm_sub"] + 0.15 * 2) / (f["wm_nostart"] + 2)

    # Typical minutes in each situation (position-wide, they barely differ between players)
    def typical(mask, default):
        s = m[mask].groupby("position")["minutes"].mean()
        return f["position"].map(s).fillna(default)
    f["min_long"] = typical(m["long"], 88.0)
    f["min_short_start"] = typical(m["short_start"], 52.0)
    f["min_sub"] = typical(m["sub"], 20.0)

    f["season_minutes"] = f["element"].map(m.groupby("element")["minutes"].sum()).fillna(0)
    return f.drop(columns=[c for c in per_player.columns])


def apply_availability(f: pd.DataFrame) -> pd.DataFrame:
    """Scale playing chances by FPL's injury/suspension flags. Only valid for the next gameweek."""
    f = f.copy()
    chance = f["chance_next"] / 100
    blocked = f["status"].isin(["i", "s", "u", "n"])
    factor = np.where(chance.notna(), chance, np.where(blocked, 0.0, np.where(f["status"] == "d", 0.5, 1.0)))
    f["availability"] = factor
    f["p_start"] *= factor
    f["p_sub"] *= factor
    return f


def bonus_table(tables: dict, as_of: int) -> np.ndarray:
    """P(bonus = 0..3) for every (position, 60+ mins, goals+assists 0/1/2+, clean sheet) state.

    Shape (4, 2, 3, 2, 4). Cells with little data lean on the position-wide (returns only) rates.
    """
    m = tables["matches"]
    m = m[(m["gw"] < as_of) & (m["minutes"] > 0)]
    table = np.zeros((len(POSITIONS), 2, RETURN_LEVELS, 2, BONUS_LEVELS))
    default = np.array([[0.97, 0.015, 0.01, 0.005], [0.6, 0.15, 0.13, 0.12], [0.3, 0.15, 0.2, 0.35]])
    for pi, pos in enumerate(POSITIONS):
        mp = m[m["position"] == pos]
        ret = np.minimum(mp["goals"] + mp["assists"], RETURN_LEVELS - 1).to_numpy()
        long = (mp["minutes"] >= 60).to_numpy().astype(int)
        cs = ((mp["clean_sheets"] > 0) & (pos in ("GKP", "DEF"))).to_numpy().astype(int)
        b = np.clip(mp["bonus"].to_numpy().astype(int), 0, 3)
        for r in range(RETURN_LEVELS):
            sel = ret == r
            pooled = (np.bincount(b[sel], minlength=4) + 20 * default[r]) / (sel.sum() + 20)
            for lo in range(2):
                for c in range(2):
                    cell = sel & (long == lo) & (cs == c)
                    table[pi, lo, r, c] = (np.bincount(b[cell], minlength=4) + 5 * pooled) / (cell.sum() + 5)
    return table


def build(tables: dict, as_of: int, availability: bool = False) -> dict:
    ratings = team_ratings(tables["team_matches"], tables["teams"]["team"], as_of)
    f = player_features(tables, as_of, ratings)
    if availability:
        f = apply_availability(f)
    return {"as_of": as_of, "ratings": ratings, "players": f, "bonus": bonus_table(tables, as_of)}
