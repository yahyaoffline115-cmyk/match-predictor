import os
import sqlite3

DATABASE = os.environ.get("MATCHES_DB", "matches.db")


def get_connection():
    # timeout: the background refresh may be writing while a request reads
    conn = sqlite3.connect(DATABASE, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    with open("schema.sql") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def ensure_schema():
    """Create the tables on a brand-new database, and leave an existing one
    alone (init_db drops the features table, which only training needs)."""
    conn = get_connection()
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='matches'"
    ).fetchone()
    conn.close()
    if not exists:
        init_db()


def insert_matches(rows):
    """rows: list of tuples matching the column order below.

    Re-running is safe: UNIQUE(season, match_date, home_team, away_team)
    means matches already stored are skipped. Returns rows added.
    """
    conn = get_connection()
    before = conn.total_changes
    conn.executemany("""
        INSERT OR IGNORE INTO matches (
            season, match_date, iso_date, home_team, away_team,
            fthg, ftag, ftr, hthg, htag,
            hs, away_s, hst, ast, hc, ac, hy, ay, hr, ar,
            odds_h, odds_d, odds_a
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()
    added = conn.total_changes - before
    conn.close()
    return added


def count_matches():
    conn = get_connection()
    n = conn.execute("SELECT COUNT(*) AS n FROM matches").fetchone()["n"]
    conn.close()
    return n


def latest_match_date():
    conn = get_connection()
    d = conn.execute("SELECT MAX(iso_date) AS d FROM matches").fetchone()["d"]
    conn.close()
    return d


if __name__ == "__main__":
    init_db()
    print("Database initialized")
