"""One command to rebuild everything.

    python build.py               real data (downloads ~700 player histories the first time each day)
    python build.py --demo        a simulated season, works offline
    python build.py --team-id 1234567   also load your FPL squad for the My Team tab

Then open web/index.html in your browser.
"""
from __future__ import annotations

import argparse
import sys
import time

import numpy as np
import pandas as pd

from fplstocks import api, backtest, categories, clean, config, export, features, mock, model, scoring


def log(message: str, t0: float) -> None:
    print(f"[{time.time() - t0:6.1f}s] {message}", flush=True)


def gameweeks(bootstrap: dict) -> tuple[int | None, int | None, str | None]:
    events = bootstrap["events"]
    current = next((e["id"] for e in events if e.get("is_current")), None)
    upcoming = next((e for e in events if e.get("is_next")), None)
    return current, (upcoming["id"] if upcoming else None), (upcoming["deadline_time"] if upcoming else None)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="use a simulated season (no internet needed)")
    parser.add_argument("--refresh", action="store_true", help="ignore today's download cache")
    parser.add_argument("--snapshot", action="store_true",
                        help="save a snapshot now (by default one is saved per gameweek, within 30h of the deadline)")
    parser.add_argument("--team-id", type=int, help="your FPL team ID, for the My Team tab")
    parser.add_argument("--sims", type=int, default=config.N_SIMS, help="simulations per player")
    parser.add_argument("--seed", type=int, default=config.RANDOM_SEED)
    args = parser.parse_args(argv)
    t0 = time.time()
    rng = np.random.default_rng(args.seed)

    # 1. Data
    if args.demo:
        raw = mock.generate()
        log("Generated a simulated season (demo mode, fictional players)", t0)
    else:
        log("Downloading FPL data (cached for the rest of today)...", t0)
        raw = api.download_all(refresh=args.refresh)
        if args.snapshot or api.should_snapshot(raw["bootstrap"]):
            folder = api.save_snapshot(raw)
            log(f"Saved pre-deadline snapshot {folder.name}", t0)
    rules = scoring.scoring_from_bootstrap(raw["bootstrap"])
    tables = clean.tables(raw, rules)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(config.PROCESSED_DIR / f"{name}.csv", index=False)
    log(f"Cleaned: {len(tables['players'])} players, {len(tables['matches'])} player-matches", t0)

    current_gw, next_gw, deadline = gameweeks(raw["bootstrap"])
    if next_gw is None:
        print("No upcoming gameweek (season over?). Nothing to predict.")
        return 1

    # 2. Walk-forward predictions for past gameweeks (each uses only earlier data)
    past = []
    for gw in range(config.FIRST_PREDICTED_GW, next_gw):
        past.append(model.predict_gameweek(tables, gw, rules, config.N_SIMS_HISTORY, rng))
    past = pd.concat(past, ignore_index=True) if past else pd.DataFrame(columns=["element", "gw", "xp"])
    log(f"Walk-forward predictions for GW{config.FIRST_PREDICTED_GW}-{next_gw - 1}", t0)

    # 3. Next gameweek (with injury flags) and the horizon after it
    feats = features.build(tables, as_of=next_gw, availability=True)
    nxt = model.predict_gameweek(tables, next_gw, rules, args.sims, rng, feats=feats)
    max_gw = int(tables["fixtures"]["gw"].max())
    horizon = [nxt] + [model.predict_gameweek(tables, gw, rules, config.N_SIMS_HISTORY, rng, feats=feats)
                       for gw in range(next_gw + 1, min(next_gw + config.HORIZON_GWS, max_gw + 1))]
    log(f"Predicted GW{next_gw} ({args.sims} simulations each) and {len(horizon) - 1} more gameweeks", t0)

    # 4. Categories, tags, season stats
    stats = categories.season_stats(tables, next_gw, rules)
    previous = past[past["gw"] == next_gw - 1] if len(past) else None
    nxt = categories.assign(nxt, tables["players"], stats, previous)

    # 5. Backtest
    result = backtest.run(past, tables, None if args.demo else api.load_snapshots())
    if result.get("available"):
        o = result["overall"]
        log(f"Backtest RMSE: model {o['model']['rmse']:.3f} vs 4-GW average {o['trailing_4gw']['rmse']:.3f}; "
            f"correlation {o['model']['corr']:.3f} vs {o['trailing_4gw']['corr']:.3f}", t0)

    # 6. My team
    my_team = raw.get("team") if args.demo else (
        api.download_team(args.team_id, current_gw) if args.team_id and current_gw else None)

    # 7. Export
    actual = backtest.actual_points(tables)
    history = past.merge(actual, on=["element", "gw"], how="left")
    blank = history["actual"].isna() & (history["n_fixtures"] == 0)   # team had no match: 0 points
    history.loc[blank, ["actual", "minutes"]] = 0
    history = pd.concat([history, nxt.assign(actual=np.nan, minutes=np.nan)], ignore_index=True)
    history = history[["element", "gw", "xp", "p10", "p90", "actual", "minutes"]]
    meta = {"demo": bool(args.demo), "current_gw": current_gw, "next_gw": next_gw, "deadline": deadline,
            "first_predicted_gw": config.FIRST_PREDICTED_GW}
    payload = export.build_payload(tables, nxt, horizon, history, stats, result, feats["ratings"], meta, my_team)
    export.write(payload)
    log(f"Wrote {config.WEB_DATA_DIR} - open web/index.html in your browser", t0)

    top = nxt.sort_values("xp", ascending=False).head(10)
    names = tables["players"].set_index("element")["name"]
    print(f"\nTop 10 for GW{next_gw}:")
    for r in top.itertuples():
        print(f"  {names[r.element]:<18} {r.position}  £{r.price:>4.1f}m  xP {r.xp:4.1f}  "
              f"floor {r.floor:3.1f}  ceiling {r.ceiling:4.1f}  {r.category}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
