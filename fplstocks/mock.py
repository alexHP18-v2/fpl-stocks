"""A simulated FPL season in the exact shape the real API returns.

Used for `python build.py --demo` and the tests, so the whole pipeline can run offline.
Teams and players are fictional. Nothing here is real data.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np

from . import scoring

TEAM_NAMES = [
    "Ashford", "Brookvale", "Carrow", "Dunmore", "Eastwick", "Fairhaven", "Glenford", "Harbury",
    "Ironbridge", "Kingsmere", "Lakeside", "Marston", "Northgate", "Oakridge", "Portwell",
    "Queensbury", "Riverton", "Stanmore", "Thornbury", "Westfield",
]
FIRST = ["Alex", "Ben", "Caio", "Dani", "Eli", "Femi", "Gio", "Hugo", "Ivo", "Jon", "Kai", "Leo",
         "Milo", "Nico", "Omar", "Pau", "Rui", "Sami", "Theo", "Umar", "Vito", "Wes", "Yan", "Zeb"]
LAST_A = ["Bar", "Cal", "Dor", "Fen", "Gal", "Hart", "Kel", "Lor", "Mar", "Nor", "Ost", "Pel",
          "Quin", "Rad", "Sel", "Tor", "Val", "Wyn"]
LAST_MID = ["", "", "ar", "en", "ol", "is", "um"]
LAST_B = ["ley", "ton", "ford", "mann", "ez", "ini", "son", "ard", "ovic", "ello", "by", "ock", "ane"]

SQUAD = {"GKP": 3, "DEF": 8, "MID": 9, "FWD": 5}
LINEUP = {"GKP": 1, "DEF": 4, "MID": 4, "FWD": 2}
TYPE_ID = {"GKP": 1, "DEF": 2, "MID": 3, "FWD": 4}
BASE_XG90 = {"GKP": 0.0, "DEF": 0.05, "MID": 0.15, "FWD": 0.38}
BASE_XA90 = {"GKP": 0.01, "DEF": 0.07, "MID": 0.15, "FWD": 0.12}
CBI90 = {"GKP": 1.0, "DEF": 6.5, "MID": 2.5, "FWD": 1.2}
TACKLE90 = {"GKP": 0.1, "DEF": 2.2, "MID": 2.0, "FWD": 0.8}
RECOVERY90 = {"GKP": 2.0, "DEF": 4.0, "MID": 5.0, "FWD": 3.0}
BASE_PRICE = {"GKP": 45, "DEF": 45, "MID": 55, "FWD": 60}


def _schedule(n_teams: int, rng: np.random.Generator) -> list[list[tuple[int, int]]]:
    """Double round robin (circle method): 38 rounds of 10 (home, away) team ids."""
    teams = list(range(1, n_teams + 1))
    rng.shuffle(teams)
    rounds = []
    for r in range(n_teams - 1):
        pairs = []
        for i in range(n_teams // 2):
            a, b = teams[i], teams[-1 - i]
            pairs.append((a, b) if (r + i) % 2 == 0 else (b, a))
        rounds.append(pairs)
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    return rounds + [[(b, a) for a, b in pairs] for pairs in rounds]


def _move_fixture(rounds, from_gw: int, to_gw: int) -> None:
    """Create a blank gameweek for two teams and a double for them elsewhere."""
    rounds[to_gw - 1].append(rounds[from_gw - 1].pop(0))


def generate(current_gw: int = 17, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    rules = scoring.DEFAULT_SCORING
    n_teams = len(TEAM_NAMES)

    # ---- Teams ----
    quality = rng.normal(0, 1, n_teams)
    att = np.exp(0.22 * quality + rng.normal(0, 0.06, n_teams))
    dfn = np.exp(-0.18 * quality + rng.normal(0, 0.06, n_teams))  # higher = leakier
    teams = [{"id": i + 1, "name": name, "short_name": name[:3].upper(), "code": 900 + i,
              "strength": int(np.clip(3 + round(quality[i]), 2, 5))}
             for i, name in enumerate(TEAM_NAMES)]
    strength_rank = np.argsort(np.argsort(-quality))  # 0 = best

    def difficulty(opp: int) -> int:
        return int(5 - min(3, strength_rank[opp - 1] // 5))

    # ---- Players ----
    players, used_names = [], set()
    pid = 0
    for t in range(1, n_teams + 1):
        for pos, count in SQUAD.items():
            qs = np.sort(rng.normal(0.25 * quality[t - 1], 0.8, count))[::-1]
            for rank, q in enumerate(qs):
                pid += 1
                while True:
                    first = str(rng.choice(FIRST))
                    last = str(rng.choice(LAST_A)) + str(rng.choice(LAST_MID)) + str(rng.choice(LAST_B))
                    if last not in used_names:
                        used_names.add(last)
                        break
                join_gw = int(rng.integers(8, 14)) if rng.random() < 0.02 else 1
                players.append({
                    "id": pid, "team": t, "pos": pos, "q": float(q), "first": first, "last": last,
                    "start_w": float(np.exp(1.6 * q) * (2.5 if rank < LINEUP[pos] else 1.0)),
                    "xg90": BASE_XG90[pos] * float(np.exp(0.45 * q)),
                    "xa90": BASE_XA90[pos] * float(np.exp(0.40 * q)),
                    "cbi90": CBI90[pos] * float(rng.lognormal(0, 0.22)),
                    "t90": TACKLE90[pos] * float(rng.lognormal(0, 0.22)),
                    "r90": RECOVERY90[pos] * float(rng.lognormal(0, 0.2)),
                    "save": float(rng.lognormal(0, 0.12)),
                    "injured_until": 0, "join_gw": join_gw,
                })
    by_team = {t: [p for p in players if p["team"] == t] for t in range(1, n_teams + 1)}

    # ---- Fixtures ----
    rounds = _schedule(n_teams, rng)
    _move_fixture(rounds, from_gw=12, to_gw=9)                      # a past double + blank
    _move_fixture(rounds, from_gw=current_gw + 3, to_gw=current_gw + 1)  # an upcoming one
    # Dates are set so the next deadline is about two days from now, whenever the demo runs
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    season_start = now + timedelta(days=2, minutes=90) - timedelta(days=7 * current_gw)
    fixtures, fid = [], 0
    for gw, pairs in enumerate(rounds, 1):
        for k, (h, a) in enumerate(pairs):
            fid += 1
            kickoff = season_start + timedelta(days=7 * (gw - 1), hours=2 * (k % 4))
            fixtures.append({
                "id": fid, "event": gw, "team_h": h, "team_a": a,
                "kickoff_time": kickoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "finished": gw <= current_gw, "started": gw <= current_gw,
                "team_h_score": None, "team_a_score": None,
                "team_h_difficulty": difficulty(a), "team_a_difficulty": difficulty(h),
            })

    # ---- Play the finished gameweeks ----
    history = {p["id"]: [] for p in players}
    injuries_done_for = 0
    for fx in fixtures:
        gw = fx["event"]
        if gw > current_gw + 1:
            continue
        if gw > injuries_done_for:  # new injuries (1-5 gameweeks), once per gameweek
            injuries_done_for = gw
            for p in players:
                if p["injured_until"] < gw and rng.random() < 0.02:
                    p["injured_until"] = gw + int(rng.integers(0, 5))
        if gw > current_gw:
            continue
        h, a = fx["team_h"], fx["team_a"]
        lam = {h: 1.35 * att[h - 1] * dfn[a - 1] * 1.08, a: 1.35 * att[a - 1] * dfn[h - 1] / 1.08}
        team_xg = {t: lam[t] * rng.gamma(6, 1 / 6) for t in (h, a)}
        goals_for = {t: int(rng.poisson(team_xg[t])) for t in (h, a)}
        fx["team_h_score"], fx["team_a_score"] = goals_for[h], goals_for[a]

        match_rows = []
        for t, opp in ((h, a), (a, h)):
            squad = [p for p in by_team[t] if p["join_gw"] <= gw]
            fit = [p for p in squad if p["injured_until"] < gw]
            minutes = {p["id"]: 0 for p in squad}
            starters, bench = [], []
            for pos, n in LINEUP.items():
                pool = [p for p in fit if p["pos"] == pos]
                if not pool:
                    continue
                w = np.array([p["start_w"] for p in pool])
                chosen = rng.choice(len(pool), size=min(n, len(pool)), replace=False, p=w / w.sum())
                starters += [pool[i] for i in chosen]
                bench += [pool[i] for i in range(len(pool)) if i not in chosen and pos != "GKP"]
            off = []
            for p in starters:
                if p["pos"] != "GKP" and rng.random() < 0.35 and len(off) < 3:
                    minutes[p["id"]] = int(rng.integers(55, 86))
                    off.append(p)
                else:
                    minutes[p["id"]] = 90
            if bench:
                w = np.array([p["start_w"] for p in bench])
                subs = rng.choice(len(bench), size=min(len(off), len(bench)), replace=False, p=w / w.sum())
                for s, p_off in zip(subs, off):
                    minutes[bench[s]["id"]] = 90 - minutes[p_off["id"]]

            on = [p for p in squad if minutes[p["id"]] > 0]
            wg = np.array([p["xg90"] * minutes[p["id"]] / 90 for p in on]) + 1e-9
            wa = np.array([p["xa90"] * minutes[p["id"]] / 90 for p in on]) + 1e-9
            goals = np.zeros(len(on), int)
            assists = np.zeros(len(on), int)
            for _ in range(goals_for[t]):
                scorer = rng.choice(len(on), p=wg / wg.sum())
                goals[scorer] += 1
                if rng.random() < 0.75:
                    wa2 = wa.copy()
                    wa2[scorer] = 0
                    assists[rng.choice(len(on), p=wa2 / wa2.sum())] += 1
            xg = team_xg[t] * wg / wg.sum()
            xa = 0.75 * team_xg[t] * wa / wa.sum()
            onrow = {p["id"]: i for i, p in enumerate(on)}

            for p in squad:
                m = minutes[p["id"]]
                i = onrow.get(p["id"])
                conceded = int(rng.binomial(goals_for[opp], min(m, 90) / 90)) if m else 0
                opp_pressure = np.sqrt(att[opp - 1])
                cbi = int(rng.poisson(p["cbi90"] * m / 90 * opp_pressure))
                tackles = int(rng.poisson(p["t90"] * m / 90 * opp_pressure))
                recoveries = int(rng.poisson(p["r90"] * m / 90))
                defcount = cbi + tackles + (recoveries if p["pos"] in ("MID", "FWD") else 0)
                threshold = rules["defcon_threshold"][p["pos"]]
                saves = int(rng.poisson(team_xg[opp] * 2.6 * p["save"] * m / 90)) if p["pos"] == "GKP" else 0
                yellow = int(m > 0 and rng.random() < 0.12 * m / 90)
                red = int(m > 0 and rng.random() < 0.003)
                g = int(goals[i]) if i is not None else 0
                ast = int(assists[i]) if i is not None else 0
                cs = int(m >= 60 and conceded == 0)
                goal_bps = {"GKP": 12, "DEF": 12, "MID": 18, "FWD": 24}[p["pos"]]
                bps = int((6 if m >= 60 else 3 if m else 0) + goal_bps * g + 9 * ast
                          + (12 * cs if p["pos"] in ("GKP", "DEF") else 0) + 2 * saves
                          + (cbi + tackles) // 2 - 3 * yellow + rng.normal(0, 3)) if m else 0
                match_rows.append({
                    "element": p["id"], "pos": p["pos"], "fixture": fx["id"], "opponent_team": opp,
                    "was_home": t == h, "round": gw, "kickoff_time": fx["kickoff_time"],
                    "minutes": m, "starts": int(m > 0 and p in starters), "goals_scored": g, "assists": ast,
                    "clean_sheets": cs, "goals_conceded": conceded, "own_goals": 0,
                    "penalties_saved": 0, "penalties_missed": 0, "yellow_cards": yellow, "red_cards": red,
                    "saves": saves, "bps": bps, "bonus": 0,
                    "expected_goals": f"{xg[i]:.2f}" if i is not None else "0.00",
                    "expected_assists": f"{xa[i]:.2f}" if i is not None else "0.00",
                    "expected_goal_involvements": f"{(xg[i] + xa[i]):.2f}" if i is not None else "0.00",
                    "expected_goals_conceded": f"{team_xg[opp] * m / 90:.2f}",
                    "clearances_blocks_interceptions": cbi, "tackles": tackles, "recoveries": recoveries,
                    "defensive_contribution": defcount,
                    "_defcon_hit": bool(threshold and defcount >= threshold),
                })

        ranked = sorted((r for r in match_rows if r["minutes"] > 0), key=lambda r: -r["bps"])
        for r, bonus in zip(ranked[:3], (3, 2, 1)):
            r["bonus"] = bonus
        for r in match_rows:
            parts = scoring.points(
                rules, [r["pos"]], np.array([[r["minutes"]]]), np.array([[r["goals_scored"]]]),
                np.array([[r["assists"]]]), np.array([[r["goals_conceded"]]]), np.array([[r["saves"]]]),
                np.array([[r["yellow_cards"]]]), np.array([[r["red_cards"]]]),
                np.array([[r["_defcon_hit"]]]), np.array([[r["bonus"]]]))
            r["total_points"] = int(parts["total"][0, 0])
            r["value"], r["selected"] = 0, 0
            history[r["element"]].append({k: v for k, v in r.items() if not k.startswith("_") and k != "pos"})

    # ---- Bootstrap elements (season totals and current status) ----
    elements = []
    for p in players:
        rows = history[p["id"]]
        total = sum(r["total_points"] for r in rows)
        mins = sum(r["minutes"] for r in rows)
        recent = [r["total_points"] for r in rows if r["round"] > current_gw - 4]
        price = int(np.clip(BASE_PRICE[p["pos"]] + 5 * round(3.2 * (p["q"] + 0.3 * quality[p["team"] - 1])), 40, 150))
        own = float(np.clip(np.exp(0.045 * total - 2.2 + 0.1 * (price - 50) / 5), 0.1, 65))
        status, chance, news = "a", None, ""
        if p["injured_until"] > current_gw + 1:
            status, chance, news = "i", 0, "Knee injury - Expected back in a few weeks"
        elif p["injured_until"] == current_gw + 1:
            status, chance, news = "d", 50, "Hamstring injury - 50% chance of playing"
        games = max(1, len([r for r in rows if r["minutes"] > 0]))
        elements.append({
            "id": p["id"], "web_name": p["last"], "first_name": p["first"], "second_name": p["last"],
            "team": p["team"], "team_code": 900 + p["team"] - 1, "element_type": TYPE_ID[p["pos"]],
            "now_cost": price, "total_points": total, "minutes": mins,
            "goals_scored": sum(r["goals_scored"] for r in rows), "assists": sum(r["assists"] for r in rows),
            "clean_sheets": sum(r["clean_sheets"] for r in rows), "bonus": sum(r["bonus"] for r in rows),
            "starts": sum(r["starts"] for r in rows),
            "expected_goals": f"{sum(float(r['expected_goals']) for r in rows):.2f}",
            "expected_assists": f"{sum(float(r['expected_assists']) for r in rows):.2f}",
            "expected_goal_involvements": f"{sum(float(r['expected_goal_involvements']) for r in rows):.2f}",
            "expected_goals_conceded": f"{sum(float(r['expected_goals_conceded']) for r in rows):.2f}",
            "selected_by_percent": f"{own:.1f}", "form": f"{(np.mean(recent) if recent else 0):.1f}",
            "points_per_game": f"{total / games:.1f}",
            "ep_next": f"{max(0.0, (np.mean(recent) if recent else 0) * 0.9 + rng.normal(0, 0.6)):.1f}",
            "status": status, "chance_of_playing_next_round": chance, "news": news,
        })

    events = []
    for gw in range(1, 39):
        kickoff = season_start + timedelta(days=7 * (gw - 1))
        events.append({
            "id": gw, "name": f"Gameweek {gw}",
            "deadline_time": (kickoff - timedelta(minutes=90)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "finished": gw <= current_gw, "data_checked": gw <= current_gw,
            "is_previous": gw == current_gw - 1, "is_current": gw == current_gw, "is_next": gw == current_gw + 1,
        })

    bootstrap = {
        "events": events, "teams": teams, "elements": elements,
        "element_types": [{"id": v, "singular_name_short": k, "plural_name": k} for k, v in TYPE_ID.items()],
        "total_players": 9_000_000, "demo": True,
    }
    summaries = {p["id"]: {"history": history[p["id"]], "fixtures": [], "history_past": []} for p in players}
    return {"bootstrap": bootstrap, "fixtures": fixtures, "summaries": summaries,
            "team": _demo_team(elements, current_gw)}


def _demo_team(elements: list[dict], gw: int) -> dict:
    """A legal 15-man squad (2/5/5/3, max 3 per club, under £100m), picked greedily by points per £m."""
    need = {1: 2, 2: 5, 3: 5, 4: 3}
    ranked = sorted(elements, key=lambda e: -e["total_points"])
    squad, per_team, budget = [], {}, 1000
    for e in ranked:
        t, pos = e["team"], e["element_type"]
        slots_left = sum(need.values()) - 1
        if e in squad or need[pos] == 0 or per_team.get(t, 0) >= 3:
            continue
        if budget - e["now_cost"] < 48 * slots_left:   # keep enough for the remaining slots
            continue
        squad.append(e)
        need[pos] -= 1
        per_team[t] = per_team.get(t, 0) + 1
        budget -= e["now_cost"]
        if not any(need.values()):
            break
    squad.sort(key=lambda e: (e["element_type"], -e["total_points"]))
    gks = [e for e in squad if e["element_type"] == 1]
    outfield = [e for e in squad if e["element_type"] != 1]
    defs = [e for e in outfield if e["element_type"] == 2]
    mids = [e for e in outfield if e["element_type"] == 3]
    fwds = [e for e in outfield if e["element_type"] == 4]
    xi = [gks[0]] + defs[:4] + mids[:4] + fwds[:2]
    bench = [gks[1]] + [e for e in outfield if e not in xi]
    captain = max(xi, key=lambda e: e["total_points"])
    picks = [{"element": e["id"], "slot": i + 1, "multiplier": (2 if e is captain else 1) if i < 11 else 0,
              "is_captain": e is captain, "is_vice_captain": False} for i, e in enumerate(xi + bench)]
    return {"team_id": 0, "name": "Demo XI", "gameweek": gw, "bank": budget / 10, "picks": picks}
