import db
from datetime import date as D

def build_features():
    conn = db.get_connection()
    matches = conn.execute("""
        SELECT * FROM matches
        WHERE iso_date IS NOT NULL AND ftr IS NOT NULL
        ORDER BY iso_date, id
    """).fetchall()

    history = {}      # team -> list of past matches
    h2h = {}          # (teamA, teamB) sorted tuple -> list of past meetings
    rows = []

    for m in matches:
        h, a = m["home_team"], m["away_team"]
        hp, ap = history.get(h, []), history.get(a, [])
        key = tuple(sorted([h, a]))
        meetings = h2h.get(key, [])

        rows.append((
            m["id"],
            form(hp), form(ap),
            avg(hp, "gf"), avg(ap, "gf"),
            avg(hp, "ga"), avg(ap, "ga"),
            avg(hp, "sot"), avg(ap, "sot"),
            rest(hp, m["iso_date"]), rest(ap, m["iso_date"]),
            venue_form(hp, home=True), venue_form(ap, home=False),
            h2h_score(meetings, h),
            season_stage(hp),
            m["ftr"]
        ))

        record(history, h, m, True)
        record(history, a, m, False)
        h2h.setdefault(key, []).append({"winner": winner(m)})

    conn.executemany("""
        INSERT OR REPLACE INTO features (
            match_id, home_form, away_form, home_gf, away_gf,
            home_ga, away_ga, home_sot, away_sot,
            home_rest, away_rest,
            home_venue_form, away_venue_form, h2h, stage, result
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()
    print(f"Built features for {len(rows)} matches")
    conn.close()


def winner(m):
    return m["home_team"] if m["ftr"] == "H" else (m["away_team"] if m["ftr"] == "A" else None)

def record(history, team, m, home):
    history.setdefault(team, []).append({
        "date": m["iso_date"],
        "home": home,
        "gf": m["fthg"] if home else m["ftag"],
        "ga": m["ftag"] if home else m["fthg"],
        "sot": (m["hst"] if home else m["ast"]) or 0,
        "points": points(m["ftr"], home),
    })

def points(ftr, home):
    if ftr == "D": return 1
    if (ftr == "H" and home) or (ftr == "A" and not home): return 3
    return 0

def form(past, n=5):
    r = past[-n:]
    return sum(e["points"] for e in r) / len(r) if r else None

def venue_form(past, home, n=5):
    """Form in the team's last n matches at this venue type only."""
    r = [e for e in past if e["home"] == home][-n:]
    return sum(e["points"] for e in r) / len(r) if r else None

def avg(past, key, n=5):
    r = past[-n:]
    v = [e[key] for e in r if e[key] is not None]
    return sum(v) / len(v) if v else None

def rest(past, d):
    if not past: return None
    return (D.fromisoformat(d) - D.fromisoformat(past[-1]["date"])).days

def h2h_score(meetings, home_team, n=6):
    """Net home-team wins in last n meetings. Positive = home dominates."""
    r = meetings[-n:]
    if not r: return None
    wins = sum(1 for e in r if e["winner"] == home_team)
    losses = sum(1 for e in r if e["winner"] is not None and e["winner"] != home_team)
    return (wins - losses) / len(r)

def season_stage(past):
    """Matches played this season, 0-37. Proxy for how settled form is."""
    return len(past) % 38


if __name__ == "__main__":
    build_features()