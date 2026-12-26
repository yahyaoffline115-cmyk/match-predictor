import db
import joblib
from datetime import date as D
import features as F
import pandas as pd

_artifact = joblib.load("model.joblib")
MODEL = _artifact["model"]
FEATURE_NAMES = _artifact["features"]

def team_history(conn, team, before=None):
    """All matches for a team, oldest first, as feature-shaped dicts."""
    q = """
        SELECT * FROM matches
        WHERE (home_team = ? OR away_team = ?) AND ftr IS NOT NULL
    """
    params = [team, team]
    if before:
        q += " AND iso_date < ?"
        params.append(before)
    q += " ORDER BY iso_date"

    out = []
    for m in conn.execute(q, params):
        home = (m["home_team"] == team)
        out.append({
            "date": m["iso_date"],
            "home": home,
            "gf": m["fthg"] if home else m["ftag"],
            "ga": m["ftag"] if home else m["fthg"],
            "sot": (m["hst"] if home else m["ast"]) or 0,
            "points": F.points(m["ftr"], home),
        })
    return out

def h2h_history(conn, a, b, before=None):
    q = """
        SELECT home_team, away_team, ftr FROM matches
        WHERE ((home_team = ? AND away_team = ?) OR (home_team = ? AND away_team = ?))
          AND ftr IS NOT NULL
    """
    params = [a, b, b, a]
    if before:
        q += " AND iso_date < ?"
        params.append(before)
    q += " ORDER BY iso_date"

    out = []
    for m in conn.execute(q, params):
        w = m["home_team"] if m["ftr"] == "H" else (m["away_team"] if m["ftr"] == "A" else None)
        out.append({"winner": w})
    return out

def histories(home_team, away_team, match_date):
    """Both teams' past matches and their meetings, strictly before match_date."""
    conn = db.get_connection()
    try:
        hp = team_history(conn, home_team, match_date)
        ap = team_history(conn, away_team, match_date)
        meetings = h2h_history(conn, home_team, away_team, match_date)
    finally:
        conn.close()
    if not hp or not ap:
        raise ValueError(f"No history for {home_team if not hp else away_team}")
    return hp, ap, meetings

def predict(home_team, away_team, match_date=None):
    match_date = match_date or D.today().isoformat()
    hp, ap, meetings = histories(home_team, away_team, match_date)

    row = [[
        F.form(hp), F.form(ap),
        F.avg(hp, "gf"), F.avg(ap, "gf"),
        F.avg(hp, "ga"), F.avg(ap, "ga"),
        F.avg(hp, "sot"), F.avg(ap, "sot"),
        F.rest(hp, match_date), F.rest(ap, match_date),
        F.venue_form(hp, True), F.venue_form(ap, False),
        F.h2h_score(meetings, home_team),
        F.season_stage(hp),
    ]]

    X = pd.DataFrame(row, columns=FEATURE_NAMES)
    proba = MODEL.predict_proba(X)[0]
    return {c: round(float(p), 4) for c, p in zip(MODEL.classes_, proba)}

def explain(home_team, away_team, match_date=None):
    """The model's inputs for this match, as side-by-side numbers people can read."""
    match_date = match_date or D.today().isoformat()
    hp, ap, meetings = histories(home_team, away_team, match_date)

    def r(v):
        return None if v is None else round(float(v), 2)

    rows = [
        ("Points per game, last 5", F.form(hp), F.form(ap), "high"),
        ("Points per game at this venue, last 5", F.venue_form(hp, True), F.venue_form(ap, False), "high"),
        ("Goals scored per game, last 5", F.avg(hp, "gf"), F.avg(ap, "gf"), "high"),
        ("Goals conceded per game, last 5", F.avg(hp, "ga"), F.avg(ap, "ga"), "low"),
        ("Shots on target per game, last 5", F.avg(hp, "sot"), F.avg(ap, "sot"), "high"),
        ("Days since last league match", F.rest(hp, match_date), F.rest(ap, match_date), None),
    ]
    return {
        "rows": [{"label": label, "home": r(h), "away": r(a), "better": b} for label, h, a, b in rows],
        "h2h": r(F.h2h_score(meetings, home_team)),
        "meetings": min(len(meetings), 6),
    }

if __name__ == "__main__":
    for h, a in [("Arsenal", "Chelsea"), ("Man City", "Liverpool"), ("Everton", "Man United")]:
        p = predict(h, a)
        print(f"{h} vs {a}:  H {p['H']:.0%}  D {p['D']:.0%}  A {p['A']:.0%}")
