"""Recent form and head-to-head records from our own results database.

These come from the same football-data.co.uk results the model learns from,
so what the match centre shows is what the forecast was based on.
"""
import db

COLS = "iso_date, season, home_team, away_team, fthg, ftag"


def _result(m, team):
    home = m["home_team"] == team
    gf, ga = (m["fthg"], m["ftag"]) if home else (m["ftag"], m["fthg"])
    return {
        "date": m["iso_date"],
        "opponent": m["away_team"] if home else m["home_team"],
        "venue": "H" if home else "A",
        "gf": gf,
        "ga": ga,
        "result": "D" if gf == ga else ("W" if gf > ga else "L"),
    }


def _query(sql, params):
    conn = db.get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def recent(team, before=None, n=5):
    """A team's last n league results before a date, oldest first."""
    sql = f"SELECT {COLS} FROM matches WHERE (home_team = ? OR away_team = ?) AND ftr IS NOT NULL"
    params = [team, team]
    if before:
        sql += " AND iso_date < ?"
        params.append(before)
    rows = _query(sql + " ORDER BY iso_date DESC LIMIT ?", params + [n])
    return [_result(m, team) for m in reversed(rows)]


def meetings(a, b, before=None, n=6):
    """Last n league meetings of two teams, newest first."""
    sql = (f"SELECT {COLS} FROM matches WHERE ftr IS NOT NULL AND "
           "((home_team = ? AND away_team = ?) OR (home_team = ? AND away_team = ?))")
    params = [a, b, b, a]
    if before:
        sql += " AND iso_date < ?"
        params.append(before)
    rows = _query(sql + " ORDER BY iso_date DESC LIMIT ?", params + [n])
    return [{"date": m["iso_date"], "home_team": m["home_team"], "away_team": m["away_team"],
             "home_goals": m["fthg"], "away_goals": m["ftag"]} for m in rows]


def form_guide(n=5):
    """Every team's last n results in the latest season we have: {team: ['W', 'D', ...]}."""
    rows = _query(f"SELECT {COLS} FROM matches WHERE ftr IS NOT NULL "
                  "AND season = (SELECT MAX(season) FROM matches) ORDER BY iso_date", [])
    out = {}
    for m in rows:
        for team in (m["home_team"], m["away_team"]):
            out.setdefault(team, []).append(_result(m, team)["result"])
    return {t: r[-n:] for t, r in out.items()}
