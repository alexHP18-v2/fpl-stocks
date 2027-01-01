"""FPL scoring rules, and a vectorised points calculator used by the simulation and the mock season."""
from __future__ import annotations

import copy

import numpy as np

POSITIONS = ["GKP", "DEF", "MID", "FWD"]

DEFAULT_SCORING = {
    "short_play": 1,                  # 1-59 minutes
    "long_play": 2,                   # 60+ minutes
    "goals_scored": {"GKP": 6, "DEF": 6, "MID": 5, "FWD": 4},
    "assists": 3,
    "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
    "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},  # per 2 conceded
    "saves": 1,                       # per 3 saves (goalkeepers)
    "yellow_cards": -1,
    "red_cards": -3,
    "defensive_contribution": 2,
    "defcon_threshold": {"GKP": None, "DEF": 10, "MID": 12, "FWD": 12},
}


def scoring_from_bootstrap(bootstrap: dict) -> dict:
    """Start from the defaults and override any values FPL publishes in game_config.

    FPL's format has changed between seasons, so anything unexpected is ignored.
    """
    rules = copy.deepcopy(DEFAULT_SCORING)
    published = (bootstrap.get("game_config") or {}).get("scoring") or {}
    for key, value in published.items():
        if key not in rules or key == "defcon_threshold":
            continue
        if isinstance(rules[key], dict) and isinstance(value, dict):
            for pos in POSITIONS:
                if isinstance(value.get(pos), (int, float)):
                    rules[key][pos] = value[pos]
        elif isinstance(value, (int, float)) and not isinstance(rules[key], dict):
            rules[key] = value
        elif isinstance(value, (int, float)) and isinstance(rules[key], dict):
            rules[key] = {pos: value for pos in POSITIONS}
    return rules


def _per_position(rule, positions: np.ndarray) -> np.ndarray:
    if isinstance(rule, dict):
        return np.array([rule[p] if rule[p] is not None else 0 for p in positions], dtype=float)
    return np.full(len(positions), float(rule))


def points(rules: dict, positions, minutes, goals, assists, conceded, saves,
           yellows, reds, defcon_hit, bonus) -> dict:
    """Return FPL points by component for arrays of shape (players, sims).

    `positions` has one entry per row. `conceded` means goals conceded while on the pitch.
    """
    positions = np.asarray(positions)
    col = lambda rule: _per_position(rule, positions)[:, None]  # noqa: E731
    minutes = np.asarray(minutes)
    played = minutes > 0
    long = minutes >= 60

    parts = {
        "appearance": np.where(long, rules["long_play"], np.where(played, rules["short_play"], 0)),
        "goals": goals * col(rules["goals_scored"]),
        "assists": assists * rules["assists"],
        "clean_sheet": np.where(long & (conceded == 0), 1, 0) * col(rules["clean_sheets"]),
        "conceded": np.where(played, conceded // 2, 0) * col(rules["goals_conceded"]),
        "saves": np.where(positions[:, None] == "GKP", saves // 3, 0) * rules["saves"],
        "defcon": np.where(defcon_hit & (positions[:, None] != "GKP"), rules["defensive_contribution"], 0),
        "cards": yellows * rules["yellow_cards"] + reds * rules["red_cards"],
        "bonus": bonus,
    }
    parts = {k: np.asarray(v, dtype=np.float32) for k, v in parts.items()}
    parts["total"] = sum(parts.values())
    return parts
