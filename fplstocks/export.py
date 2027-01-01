"""Write what the website reads: JSON files plus one data.js bundle.

data.js means web/index.html works by double-clicking it, with no server.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import config
from .model import COMPONENTS


def _clean(obj):
    """Make numpy/pandas values JSON-safe and round floats to keep files small."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return None if math.isnan(obj) or math.isinf(obj) else round(float(obj), 2)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def build_payload(tables: dict, next_pred: pd.DataFrame, horizon: list[pd.DataFrame],
                  history: pd.DataFrame, stats: pd.DataFrame, backtest: dict, ratings: dict,
                  meta: dict, my_team: dict | None) -> dict:
    players = tables["players"]
    teams = tables["teams"].set_index("team")
    fixtures = tables["fixtures"]

    def fixtures_for(team, gw):
        out = []
        for _, f in fixtures[(fixtures["gw"] == gw) & ((fixtures["team_h"] == team) | (fixtures["team_a"] == team))].iterrows():
            home = f["team_h"] == team
            opp = f["team_a"] if home else f["team_h"]
            out.append({"opp": teams.loc[opp, "short_name"], "home": bool(home),
                        "diff": int(f["difficulty_h"] if home else f["difficulty_a"])})
        return out

    hz = {int(h["gw"].iloc[0]): h.set_index("element")["xp"] for h in horizon if len(h)}
    st = stats.set_index("element")
    hist_by = {e: g.sort_values("gw") for e, g in history.groupby("element")} if len(history) else {}
    info = players.set_index("element")

    out_players, out_history = [], {}
    for _, r in next_pred.iterrows():
        e = int(r["element"])
        p = info.loc[e]
        s = st.loc[e] if e in st.index else None
        h = hist_by.get(e)
        spark = [float(x) for x in h["xp"].tail(10)] if h is not None else []
        spark.append(float(r["xp"]))
        outlook = [{"gw": gw, "xp": float(series.get(e, 0.0)), "fixtures": fixtures_for(p["team"], gw)}
                   for gw, series in sorted(hz.items())]
        out_players.append({
            "id": e, "name": p["name"], "full_name": p["full_name"], "team": p["team_short"],
            "team_id": int(p["team"]), "pos": p["position"], "price": float(p["price"]),
            "own": float(p["ownership"]), "status": p["status"], "news": p["news"],
            "xp": r["xp"], "xp_change": r["xp_change"], "xp_per_m": r["xp_per_m"],
            "floor": r["floor"], "ceiling": r["ceiling"], "p10": r["p10"], "p90": r["p90"], "sd": r["sd"],
            "p_blank": r["p_blank"], "p_haul": r["p_haul"], "p_play": r["p_play"], "p_start": r["p_start"],
            "n_fix": int(r["n_fixtures"]), "category": r["category"], "tags": r["tags"],
            "components": {c: r[f"c_{c}"] for c in COMPONENTS},
            "outlook": outlook, "spark": spark,
            "season": None if s is None else {
                "points": s["points"], "minutes": s["minutes"], "goals": s["goals"], "assists": s["assists"],
                "xg": s["xg"], "xa": s["xa"], "bonus": s["bonus"], "defcon_hits": s["defcon_hits"],
                "games": s["games"], "volatility": s["volatility"], "attack_gap_pts": s["attack_gap_pts"]},
        })
        if h is not None:
            out_history[e] = [[int(x.gw), x.xp, x.p10, x.p90,
                               None if pd.isna(x.actual) else x.actual,
                               None if pd.isna(x.minutes) else x.minutes] for x in h.itertuples()]

    out_teams = [{"id": int(t), "short": teams.loc[t, "short_name"], "name": teams.loc[t, "name"],
                  "attack": float(ratings["att"].get(t, 1.0)), "defence": float(ratings["dfn"].get(t, 1.0))}
                 for t in teams.index]
    meta = {**meta, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "n_players": len(out_players), "floor_tail": config.FLOOR_TAIL, "ceiling_tail": config.CEILING_TAIL,
            "n_sims": config.N_SIMS}
    return _clean({"meta": meta, "players": out_players, "history": out_history, "teams": out_teams,
                   "backtest": backtest, "my_team": my_team})


def write(payload: dict) -> None:
    out = config.WEB_DATA_DIR
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    (out / "data.js").write_text(f"window.FPL_DATA = {text};\n", encoding="utf-8")
    for key in ("meta", "players", "history", "teams", "backtest", "my_team"):
        (out / f"{key}.json").write_text(json.dumps(payload[key], separators=(",", ":"), ensure_ascii=False),
                                         encoding="utf-8")
