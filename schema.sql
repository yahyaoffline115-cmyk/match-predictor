DROP TABLE IF EXISTS features;

CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    season TEXT NOT NULL,
    match_date TEXT NOT NULL,
    iso_date TEXT,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,

    fthg INTEGER,
    ftag INTEGER,
    ftr TEXT,
    hthg INTEGER,
    htag INTEGER,

    hs INTEGER,
    away_s INTEGER,
    hst INTEGER,
    ast INTEGER,
    hc INTEGER,
    ac INTEGER,
    hy INTEGER,
    ay INTEGER,
    hr INTEGER,
    ar INTEGER,

    odds_h REAL,
    odds_d REAL,
    odds_a REAL,

    UNIQUE (season, match_date, home_team, away_team)
);

CREATE INDEX IF NOT EXISTS idx_matches_date ON matches(iso_date);
CREATE INDEX IF NOT EXISTS idx_matches_home ON matches(home_team);
CREATE INDEX IF NOT EXISTS idx_matches_away ON matches(away_team);

CREATE TABLE features (
    match_id INTEGER PRIMARY KEY REFERENCES matches(id) ON DELETE CASCADE,

    home_form REAL,
    away_form REAL,
    home_gf REAL,
    away_gf REAL,
    home_ga REAL,
    away_ga REAL,
    home_sot REAL,
    away_sot REAL,
    home_rest INTEGER,
    away_rest INTEGER,
    home_venue_form REAL,
    away_venue_form REAL,
    h2h REAL,
    stage INTEGER,

    result TEXT NOT NULL
);