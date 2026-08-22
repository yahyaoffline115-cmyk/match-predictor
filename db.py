import sqlite3

DATABASE = "matches.db"

def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    with open("schema.sql") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()

def insert_matches(rows):
    """rows: list of tuples matching the column order below."""
    conn = get_connection()
    conn.executemany("""
        INSERT OR IGNORE INTO matches (
            season, match_date, home_team, away_team,
            fthg, ftag, ftr, hthg, htag,
            hs, away_s, hst, ast, hc, ac, hy, ay, hr, ar,
            odds_h, odds_d, odds_a
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()
    conn.close()

def count_matches():
    conn = get_connection()
    n = conn.execute("SELECT COUNT(*) AS n FROM matches").fetchone()["n"]
    conn.close()
    return n

if __name__ == "__main__":
    init_db()
    print("Database initialized")