import db

def build_features():
    conn = db.get_connection()
    matches = conn.execute("""
        SELECT * FROM matches
        WHERE iso_date IS NOT NULL AND ftr IS NOT NULL
        ORDER BY iso_date, id
    """).fetchall()

    history = {}   # team -> list of past match dicts, oldest first
    rows = []

    for m in matches:
        h, a = m["home_team"], m["away_team"]
        hp = history.get(h, [])
        ap = history.get(a, [])

        rows.append((
            m["id"],
            form(hp), form(ap),
            avg(hp, "gf"), avg(ap, "gf"),
            avg(hp, "ga"), avg(ap, "ga"),
            avg(hp, "sot"), avg(ap, "sot"),
            rest(hp, m["iso_date"]), rest(ap, m["iso_date"]),
            m["ftr"]
        ))

        # only AFTER building this row do we record the result
        record(history, h, m, home=True)
        record(history, a, m, home=False)

    conn.executemany("""
        INSERT OR REPLACE INTO features (
            match_id, home_form, away_form, home_gf, away_gf,
            home_ga, away_ga, home_sot, away_sot,
            home_rest, away_rest, result
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()
    print(f"Built features for {len(rows)} matches")
    conn.close()


def record(history, team, m, home):
    entry = {
        "date": m["iso_date"],
        "gf": m["fthg"] if home else m["ftag"],
        "ga": m["ftag"] if home else m["fthg"],
        "sot": (m["hst"] if home else m["ast"]) or 0,
        "points": points(m["ftr"], home),
    }
    history.setdefault(team, []).append(entry)


def points(ftr, home):
    if ftr == "D":
        return 1
    if (ftr == "H" and home) or (ftr == "A" and not home):
        return 3
    return 0


def form(past, n=5):
    recent = past[-n:]
    if not recent:
        return None
    return sum(e["points"] for e in recent) / len(recent)


def avg(past, key, n=5):
    recent = past[-n:]
    if not recent:
        return None
    vals = [e[key] for e in recent if e[key] is not None]
    return sum(vals) / len(vals) if vals else None


def rest(past, date):
    if not past:
        return None
    from datetime import date as D
    last = D.fromisoformat(past[-1]["date"])
    return (D.fromisoformat(date) - last).days


if __name__ == "__main__":
    build_features()