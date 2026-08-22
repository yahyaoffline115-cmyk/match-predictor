CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    season TEXT NOT NULL,
    match_date TEXT NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,

    fthg INTEGER,          -- full time home goals
    ftag INTEGER,          -- full time away goals
    ftr TEXT,              -- full time result: H, D, or A
    hthg INTEGER,          -- half time home goals
    htag INTEGER,

    hs INTEGER,            -- home shots
    away_s INTEGER,        -- away shots
    hst INTEGER,           -- home shots on target
    ast INTEGER,
    hc INTEGER,            -- home corners
    ac INTEGER,
    hy INTEGER,            -- home yellows
    ay INTEGER,
    hr INTEGER,            -- home reds
    ar INTEGER,

    odds_h REAL,           -- bookmaker odds, our benchmark
    odds_d REAL,
    odds_a REAL,

    UNIQUE (season, match_date, home_team, away_team)
);

CREATE INDEX IF NOT EXISTS idx_matches_date ON matches(match_date);
CREATE INDEX IF NOT EXISTS idx_matches_home ON matches(home_team);
CREATE INDEX IF NOT EXISTS idx_matches_away ON matches(away_team);