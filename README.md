# FPL Stocks

A Fantasy Premier League analytics app that shows every player like a stock:
a projected-points "price", a trend chart, a risk rating and a pick category.

Status: Phase 1 (exploring the data).

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Save a data snapshot

Run before every gameweek deadline:

```bash
python snapshot.py
```

Snapshots go in `data/raw/<UTC time>/` and are committed to git, so the
project keeps a history of prices, injury flags and FPL's own predictions.

## Explore

```bash
jupyter notebook 01_explore.ipynb
```
