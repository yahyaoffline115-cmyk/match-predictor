"""Download Premier League results from football-data.co.uk into SQLite.

    python fetch.py            # every season (first-time setup)
    python fetch.py current    # just the current seasons (quick refresh)

The API server also runs refresh_current() on start-up and every few hours,
so the form features used for predictions include this season's results.
"""
import io
import sys
from datetime import datetime

import pandas as pd
import requests

import db

BASE = "https://www.football-data.co.uk/mmz4281"
SEASONS = ["1516", "1617", "1718", "1819", "1920",
           "2021", "2122", "2223", "2324", "2425",
           "2526", "2627"]
# Seasons that can still gain matches. football-data.co.uk lists a match
# only once it has been played, so re-fetching just adds the new results.
CURRENT_SEASONS = ["2526", "2627"]

COLS = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR",
        "HTHG", "HTAG", "HS", "AS", "HST", "AST",
        "HC", "AC", "HY", "AY", "HR", "AR",
        "B365H", "B365D", "B365A"]


def to_iso(raw):
    """football-data.co.uk dates are dd/mm/yy (older files) or dd/mm/yyyy."""
    raw = str(raw).strip()
    fmt = "%d/%m/%Y" if len(raw.split("/")[-1]) == 4 else "%d/%m/%y"
    return datetime.strptime(raw, fmt).date().isoformat()


def _value(v):
    """pandas NaN -> None, numpy numbers -> plain Python, for sqlite3."""
    if v is None or pd.isna(v):
        return None
    return v.item() if hasattr(v, "item") else v


def parse_season(season, csv_text):
    df = pd.read_csv(io.StringIO(csv_text))

    for c in COLS:
        if c not in df.columns:
            df[c] = None

    # Unplayed or blank rows have no result yet: skip them.
    df = df[COLS].dropna(subset=["Date", "HomeTeam", "AwayTeam", "FTR"])

    rows = []
    for _, m in df.iterrows():
        rows.append((
            season,
            str(m["Date"]),
            to_iso(m["Date"]),
            m["HomeTeam"], m["AwayTeam"],
            *(_value(m[c]) for c in [
                "FTHG", "FTAG", "FTR", "HTHG", "HTAG",
                "HS", "AS", "HST", "AST",
                "HC", "AC", "HY", "AY", "HR", "AR",
                "B365H", "B365D", "B365A"]),
        ))
    return rows


def fetch_season(season):
    r = requests.get(f"{BASE}/{season}/E0.csv", timeout=30)
    r.raise_for_status()
    return parse_season(season, r.content.decode("utf-8-sig", errors="replace"))


def refresh(seasons):
    """Fetch the given seasons and store any matches not already saved.

    Returns {season: matches added}. A season that fails to download
    (site down, season not published yet) is reported as an error string
    instead of stopping the others.
    """
    db.ensure_schema()
    out = {}
    for s in seasons:
        try:
            out[s] = db.insert_matches(fetch_season(s))
        except Exception as e:  # network errors, 404 before a season starts
            out[s] = f"failed: {e}"
    return out


def refresh_current():
    return refresh(CURRENT_SEASONS)


if __name__ == "__main__":
    seasons = CURRENT_SEASONS if sys.argv[1:] == ["current"] else SEASONS
    for season, result in refresh(seasons).items():
        print(f"{season}: {result}")
    print(f"Rows in database: {db.count_matches()}")
    print(f"Latest match: {db.latest_match_date()}")
