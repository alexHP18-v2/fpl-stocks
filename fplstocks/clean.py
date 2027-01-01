"""Turn raw API JSON into tidy pandas tables.

Tables:
  players       one row per player: name, team, position, price, ownership, status
  teams         one row per club
  fixtures      one row per match (past and future)
  matches       one row per player per team match (0-minute rows included)
  team_matches  one row per team per finished match: xG for/against, goals for/against
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .scoring import DEFAULT_SCORING, POSITIONS

MATCH_NUMERIC = [
    "minutes", "starts", "goals_scored", "assists", "clean_sheets", "goals_conceded", "own_goals",
    "penalties_saved", "penalties_missed", "yellow_cards", "red_cards", "saves", "bonus", "bps",
    "total_points", "expected_goals", "expected_assists", "expected_goal_involvements",
    "expected_goals_conceded", "clearances_blocks_interceptions", "tackles", "recoveries",
    "defensive_contribution",
]


def tables(raw: dict, rules: dict | None = None) -> dict[str, pd.DataFrame]:
    rules = rules or DEFAULT_SCORING
    bootstrap = raw["bootstrap"]
    positions = {t["id"]: t["singular_name_short"] for t in bootstrap["element_types"]}

    teams = pd.DataFrame(bootstrap["teams"])[["id", "name", "short_name"]].rename(columns={"id": "team"})
    team_short = teams.set_index("team")["short_name"]

    # ---- players ----
    p = pd.DataFrame(bootstrap["elements"])
    players = pd.DataFrame({
        "element": p["id"],
        "name": p["web_name"],
        "full_name": (_col(p, "first_name", "").fillna("") + " " + _col(p, "second_name", "").fillna("")).str.strip(),
        "team": p["team"],
        "team_short": p["team"].map(team_short),
        "position": p["element_type"].map(positions),
        "price": p["now_cost"] / 10,
        "ownership": pd.to_numeric(_col(p, "selected_by_percent", 0), errors="coerce").fillna(0.0),
        "status": _col(p, "status", "a").fillna("a"),
        "chance_next": pd.to_numeric(_col(p, "chance_of_playing_next_round", np.nan), errors="coerce"),
        "news": _col(p, "news", "").fillna(""),
        "ep_next": pd.to_numeric(_col(p, "ep_next", np.nan), errors="coerce"),
        "season_points": pd.to_numeric(_col(p, "total_points", 0), errors="coerce").fillna(0),
    })
    # Only the four playing positions (older seasons also had "assistant manager" entries)
    players = players[players["position"].isin(POSITIONS)].reset_index(drop=True)

    # ---- fixtures ----
    f = pd.DataFrame(raw["fixtures"])
    fixtures = pd.DataFrame({
        "fixture": f["id"],
        "gw": pd.to_numeric(f["event"], errors="coerce"),   # None = postponed, not yet rescheduled
        "team_h": f["team_h"], "team_a": f["team_a"],
        "finished": _col(f, "finished", False).fillna(False).astype(bool),
        "kickoff": _col(f, "kickoff_time", None),
        "score_h": pd.to_numeric(_col(f, "team_h_score", np.nan), errors="coerce"),
        "score_a": pd.to_numeric(_col(f, "team_a_score", np.nan), errors="coerce"),
        "difficulty_h": pd.to_numeric(_col(f, "team_h_difficulty", 3), errors="coerce").fillna(3),
        "difficulty_a": pd.to_numeric(_col(f, "team_a_difficulty", 3), errors="coerce").fillna(3),
    })

    # ---- player matches ----
    rows = []
    for pid, summary in raw["summaries"].items():
        for r in summary.get("history", []):
            rows.append({"element": int(pid), **r})
    m = pd.DataFrame(rows)
    if m.empty:
        m = pd.DataFrame(columns=["element", "fixture", "round", "was_home", "opponent_team"] + MATCH_NUMERIC)
    for col in MATCH_NUMERIC:
        m[col] = pd.to_numeric(m[col], errors="coerce").fillna(0.0) if col in m else 0.0
    if "starts" not in m or m["starts"].sum() == 0:      # older seasons had no "starts" field
        m["starts"] = (m["minutes"] >= 45).astype(float)

    m = m.rename(columns={"round": "gw"})
    m["gw"] = m["gw"].astype(int)
    m["was_home"] = m["was_home"].astype(bool)
    m = m.merge(fixtures[["fixture", "team_h", "team_a"]], on="fixture", how="left")
    m["team"] = np.where(m["was_home"], m["team_h"], m["team_a"])
    m = m.dropna(subset=["team"])              # a history row whose fixture we don't know
    m["team"] = m["team"].astype(int)
    m["opponent"] = m["opponent_team"].astype(int)
    m = m.merge(players[["element", "position"]], on="element", how="inner")
    m["defcon_count"] = _defcon_count(m)
    threshold = m["position"].map(lambda pos: rules["defcon_threshold"].get(pos) or np.inf)
    m["defcon_hit"] = m["defcon_count"] >= threshold
    m = m.rename(columns={"expected_goals": "xg", "expected_assists": "xa", "total_points": "points",
                          "goals_scored": "goals", "goals_conceded": "conceded", "yellow_cards": "yellows",
                          "red_cards": "reds"})
    keep = ["element", "fixture", "gw", "team", "opponent", "was_home", "position", "minutes", "starts",
            "goals", "assists", "xg", "xa", "clean_sheets", "conceded", "saves", "bonus", "bps", "yellows",
            "reds", "defcon_count", "defcon_hit", "points"]
    matches = m[keep].sort_values(["gw", "fixture", "element"]).reset_index(drop=True)

    # ---- team matches (finished only) ----
    done = fixtures[fixtures["finished"]].dropna(subset=["gw"])
    team_xg = matches.groupby(["fixture", "team"])["xg"].sum()
    tm = []
    for side, other in (("h", "a"), ("a", "h")):
        part = pd.DataFrame({
            "fixture": done["fixture"], "gw": done["gw"].astype(int),
            "team": done[f"team_{side}"], "opponent": done[f"team_{other}"], "home": side == "h",
            "goals_for": done[f"score_{side}"], "goals_against": done[f"score_{other}"],
        })
        tm.append(part)
    team_matches = pd.concat(tm, ignore_index=True)
    team_matches["xg_for"] = [team_xg.get((fx, t), np.nan) for fx, t in zip(team_matches["fixture"], team_matches["team"])]
    team_matches["xg_against"] = [team_xg.get((fx, o), np.nan) for fx, o in zip(team_matches["fixture"], team_matches["opponent"])]
    # Fall back to goals if a match has no player xG (e.g. data gap)
    team_matches["xg_for"] = team_matches["xg_for"].fillna(team_matches["goals_for"])
    team_matches["xg_against"] = team_matches["xg_against"].fillna(team_matches["goals_against"])

    return {"players": players, "teams": teams, "fixtures": fixtures, "matches": matches,
            "team_matches": team_matches.sort_values(["gw", "fixture"]).reset_index(drop=True)}


def _col(df: pd.DataFrame, name: str, default) -> pd.Series:
    """A column if the API sent it, otherwise a column of `default` (fields change between seasons)."""
    if name in df:
        return df[name]
    return pd.Series([default] * len(df), index=df.index)


def _defcon_count(m: pd.DataFrame) -> pd.Series:
    """Defensive actions that count toward DefCon for the player's position.

    Defenders: clearances/blocks/interceptions + tackles (CBIT).
    Midfielders and forwards: the same plus ball recoveries (CBIRT).
    If the component columns are empty, use FPL's own defensive_contribution count.
    """
    cbit = m["clearances_blocks_interceptions"] + m["tackles"]
    if cbit.sum() == 0:
        return m["defensive_contribution"]
    return cbit + np.where(m["position"].isin(["MID", "FWD"]), m["recoveries"], 0)
