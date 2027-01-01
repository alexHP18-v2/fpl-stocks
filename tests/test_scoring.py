import numpy as np

from fplstocks.scoring import DEFAULT_SCORING, points, scoring_from_bootstrap


def score(pos, minutes=90, goals=0, assists=0, conceded=0, saves=0, yellows=0, reds=0, defcon=False, bonus=0):
    a = lambda v: np.array([[v]])  # noqa: E731
    parts = points(DEFAULT_SCORING, [pos], a(minutes), a(goals), a(assists), a(conceded), a(saves),
                   a(yellows), a(reds), a(defcon), a(bonus))
    return float(parts["total"][0, 0])


def test_defender_clean_sheet_goal_defcon():
    assert score("DEF", goals=1, defcon=True, bonus=3) == 2 + 6 + 4 + 2 + 3


def test_clean_sheet_needs_60_minutes():
    assert score("DEF", minutes=59) == 1


def test_goals_conceded_penalty_per_two():
    assert score("GKP", conceded=3) == 2 - 1
    assert score("MID", conceded=3) == 2


def test_goalkeeper_saves_and_no_defcon():
    assert score("GKP", saves=7, conceded=1, defcon=True) == 2 + 2


def test_position_goal_values_and_clean_sheets():
    assert score("MID", goals=1) == 2 + 5 + 1
    assert score("FWD", goals=1) == 2 + 4


def test_no_minutes_no_points():
    assert score("FWD", minutes=0) == 0


def test_cards():
    assert score("MID", conceded=1, yellows=1) == 2 - 1
    assert score("MID", conceded=1, reds=1) == 2 - 3


def test_published_rules_override_defaults():
    rules = scoring_from_bootstrap({"game_config": {"scoring": {"goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
                                                                "assists": 3, "nonsense": {"x": 1}}}})
    assert rules["goals_scored"]["GKP"] == 10
    assert rules["clean_sheets"] == DEFAULT_SCORING["clean_sheets"]
