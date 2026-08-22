import io
import requests
import pandas as pd
import db

BASE = "https://www.football-data.co.uk/mmz4281"
SEASONS = ["1516", "1617", "1718", "1819", "1920",
           "2021", "2122", "2223", "2324", "2425"]

COLS = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR",
        "HTHG", "HTAG", "HS", "AS", "HST", "AST",
        "HC", "AC", "HY", "AY", "HR", "AR",
        "B365H", "B365D", "B365A"]

def fetch_season(season):
    url = f"{BASE}/{season}/E0.csv"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))

    for c in COLS:
        if c not in df.columns:
            df[c] = None

    df = df[COLS].dropna(subset=["Date", "HomeTeam", "AwayTeam"])

    rows = []
    for _, m in df.iterrows():
        rows.append((
            season,
            str(m["Date"]),
            m["HomeTeam"], m["AwayTeam"],
            m["FTHG"], m["FTAG"], m["FTR"], m["HTHG"], m["HTAG"],
            m["HS"], m["AS"], m["HST"], m["AST"],
            m["HC"], m["AC"], m["HY"], m["AY"], m["HR"], m["AR"],
            m["B365H"], m["B365D"], m["B365A"]
        ))
    return rows

if __name__ == "__main__":
    db.init_db()
    total = 0
    for s in SEASONS:
        try:
            rows = fetch_season(s)
            db.insert_matches(rows)
            total += len(rows)
            print(f"{s}: {len(rows)} matches")
        except Exception as e:
            print(f"{s}: FAILED - {e}")
    print(f"\nTotal fetched: {total}")
    print(f"Rows in database: {db.count_matches()}")