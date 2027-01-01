# FPL Stocks

A Fantasy Premier League analytics web app that treats every player like a stock. Each player
gets a projected-points "price", a trend chart, a risk profile and a pick category.

- **Market:** a watchlist with sparklines and weekly change pills, plus a player page with a
  chart of projected vs. actual points, floor and ceiling, and where his points come from.
- **Screener:** Premium, Safe, Volatile and Avoid groups, plus tags like Differential, Value,
  Undervalued and Rising.
- **Info buttons:** every number has an ⓘ button that explains it in plain language.
- **My team** (local builds only): your squad on a pitch, projected total, captain pick, risk mix, best lineup and
  what-if transfers.
- **Model:** a walk-forward backtest showing how the model compares with simple baselines.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python build.py --demo             # simulated season, works offline, takes ~10 seconds
python build.py                    # real FPL data (first run of the day downloads ~700 players, ~3 min)
python build.py --team-id 1234567  # also load your squad for the My Team tab
```

Then open `web/index.html` in your browser. No server or `npm` needed.

Your team ID is the number in your Points page's address:
`fantasy.premierleague.com/entry/1234567/event/18`. No password is needed.

Rerun `python build.py` before each deadline. Within 30 hours of a deadline, a run also saves one
snapshot to `data/raw/` for that gameweek. Those snapshots later let the backtest compare the model
against FPL's own `ep_next` prediction. To save one right now, use `--snapshot`.

The notebook needs Jupyter too: `pip install jupyter`.

## Publish it (GitHub Pages, free)

The site is plain HTML/JS, so GitHub Pages can host it. `.github/workflows/update-site.yml`
rebuilds the projections from live FPL data every 6 hours and redeploys, so the site stays
current without your computer on.

1. Push this repo to GitHub. Pages is free on public repos. On private repos it needs GitHub
   Pro, which students get free with the GitHub Student Developer Pack.
2. On GitHub, open the repo's **Settings → Pages**. Under **Build and deployment**, set
   **Source** to **GitHub Actions**.
3. Open the **Actions** tab, pick **Update site**, and click **Run workflow**.
4. After 3–5 minutes the site is live at `https://<your-username>.github.io/<repo-name>/`.

The workflow runs the tests before every build, so a broken change never gets deployed. Once
per gameweek it also commits a pre-deadline snapshot to `data/raw/`.

The public site has no My Team tab: the FPL API doesn't allow browsers on other sites to load
teams. For your own squad, run `python build.py --team-id ...` locally and open `web/index.html`.

If FPL ever blocks requests from GitHub's servers, the Action's build step will fail with a 403
and the live site will keep its last version. Run `python build.py` on your computer instead,
remove `web/data/` from `.gitignore`, and push the generated files.

## How it works

```
FPL API ──► clean tables ──► features (as of GW g) ──► Monte Carlo model ──► categories ──► web/data/data.js
                                   ▲                          │
                                   └──── walk-forward backtest ┘
```

1. **Data** (`fplstocks/api.py`). `bootstrap-static/`, `fixtures/` and every player's
   `element-summary/`, cached in `data/cache/<date>/`.
2. **Cleaning** (`clean.py`). One row per player per team match, team xG for and against per
   match, and DefCon counts (defenders: CBIT; midfielders and forwards: CBIRT).
3. **Features** (`features.py`). Everything is built only from gameweeks before the one being
   predicted.
   - Team attack and defence ratings come from opponent-adjusted xG (80%) and goals (20%),
     weighted toward recent matches.
   - Player per-90 rates (xG, xA, saves, cards) are made opponent-neutral and shrunk toward the
     position average with 450 minutes of prior evidence.
   - The minutes model has three parts: chance of starting, chance of 60+ minutes if he starts,
     and chance of coming off the bench. Recent matches count most, and FPL's injury flags
     scale it for the next gameweek.
   - DefCon hit rate is measured on 60+ minute appearances and shrunk to the position average.
   - Bonus is drawn from how often each position got 0–3 bonus with 0, 1 or 2+ goal
     involvements, a clean sheet or not, and 60+ minutes or not.
4. **Model** (`model.py`). Each player fixture is simulated 4,000 times: minutes, goals and
   assists (Poisson), goals conceded while on the pitch, saves, cards, DefCon and bonus. Every
   simulated match is scored with FPL's rules (`scoring.py`), and double gameweeks add both
   matches.
   - xP = the average simulated score
   - floor = the average of the worst 20% of simulations
   - ceiling = the average of the best 10%
5. **Categories** (`categories.py`). Within each position, players likely to play are split by
   median floor and median ceiling into Premium, Safe, Volatile and Avoid. Tags add
   Differential, Value, Undervalued, Overperforming, Rising, Falling, injury status and
   double/blank gameweeks.
6. **Backtest** (`backtest.py`). Past gameweeks are predicted walk-forward and scored on RMSE,
   MAE, correlation and top-10% picks against a trailing 4-gameweek average. FPL's `ep_next` is
   added too, for gameweeks where you have a snapshot.

All tunable numbers are in `fplstocks/config.py`.

## Project layout

```
build.py              one command: download, clean, model, backtest, export
snapshot.py           save just bootstrap + fixtures (quick, before a deadline)
01_explore.ipynb      exploration notebook
fplstocks/            the Python package (see "How it works")
web/                  index.html, app.js, styles.css; data/ is generated
tests/                pytest suite, runs offline on the simulated season
data/raw/             snapshots (commit these)
data/cache/, data/processed/   generated, not committed
```

## Tests

```bash
python -m pytest -q
```

The suite covers the scoring rules, the simulation maths, calibration, cleaning of messy API
fields and an end-to-end demo build. Most importantly, it checks for **no data leakage**:
changing anything from gameweek G onward must not change the prediction for gameweek G.

## Limitations and next steps

- Only this season's data is used. Adding last season (vaastav or FPL-Core-Insights datasets)
  would help new signings and early-season predictions.
- Past gameweeks have no injury flags, so their backtest predictions don't know who was injured.
  Your snapshots fix this going forward.
- Team-mates are simulated independently, and bonus uses position-level rates rather than each
  player's own bonus tendency.
- Ideas: playstyle matchup features, a multi-gameweek transfer planner, GitHub Actions to rebuild
  automatically, and hosting on GitHub Pages.

## Data

This app uses the public, unofficial FPL API for personal, non-commercial use. It isn't affiliated
with the Premier League. The `--demo` season is entirely fictional.
