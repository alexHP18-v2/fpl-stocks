"""Settings in one place. Change numbers here, not inside the modules."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"            # snapshots (committed to git)
CACHE_DIR = DATA_DIR / "cache"        # full downloads, one folder per day (not committed)
PROCESSED_DIR = DATA_DIR / "processed"  # clean CSV tables for notebooks
WEB_DATA_DIR = ROOT / "web" / "data"  # what the website reads

BASE_URL = "https://fantasy.premierleague.com/api/"
REQUEST_DELAY_SECONDS = 0.15          # pause between player downloads, to be polite

# Simulation
N_SIMS = 4000                         # simulated gameweeks per player for the next gameweek
N_SIMS_HISTORY = 800                  # fewer for past gameweeks (only used for the chart and backtest)
HORIZON_GWS = 3                       # how many upcoming gameweeks to project
RANDOM_SEED = 2027

# Walk-forward
FIRST_PREDICTED_GW = 4                # need a few gameweeks of data before predicting

# Recency: a match this many gameweeks ago counts half as much
HALF_LIFE_RATES_GWS = 8               # goals, assists, defensive actions, saves
HALF_LIFE_MINUTES_GWS = 3             # starting chances change quickly (rotation, injuries)
HALF_LIFE_TEAMS_GWS = 10              # team attack and defence ratings

# Shrinkage: how much "average player" evidence each estimate starts with
PRIOR_MINUTES = 450                   # per-90 rates start with five average games
PRIOR_TEAM_MATCHES = 5                # team ratings start with five average matches
PRIOR_START_MATCHES = 0.5             # starting chance starts with half a match at the position average
PRIOR_START_RATE = 0.30               # used only before any matches have been played
PRIOR_DEFCON_MATCHES = 3

# Categories and tags
BLANK_POINTS = 2                      # a "blank" is 2 points or fewer
HAUL_POINTS = 10                      # a "haul" is 10 points or more
FLOOR_TAIL = 0.20                     # floor = average of the worst 20% of simulated weeks
CEILING_TAIL = 0.10                   # ceiling = average of the best 10%
CONTENDER_P_PLAY = 0.5                # players below this chance of playing are "Unlikely to play"
DIFFERENTIAL_OWNERSHIP = 10.0         # percent
