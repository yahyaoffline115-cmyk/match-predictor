import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import db
import fetch
import live
import predict as P
import teams as T

# ---------- background refresh of this season's results ----------
# Predictions use each team's recent form, so the database needs the latest
# results. On start-up (Render wakes the free instance on the first request)
# and then every REFRESH_HOURS, pull the current seasons from
# football-data.co.uk. Set REFRESH_ON_START=0 to turn this off (tests do).

REFRESH_HOURS = float(os.environ.get("REFRESH_HOURS", "6"))
REFRESH_ON_START = os.environ.get("REFRESH_ON_START", "1") != "0"
refresh_state = {"last_run": None, "result": None}


def refresh_data():
    try:
        refresh_state["result"] = fetch.refresh_current()
    except Exception as e:  # never let a refresh take the API down
        refresh_state["result"] = f"failed: {e}"
    refresh_state["last_run"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    known_teams.cache_clear()
    cached_predict.cache_clear()


def _refresh_loop():
    while True:
        refresh_data()
        time.sleep(REFRESH_HOURS * 3600)


@asynccontextmanager
async def lifespan(app):
    if REFRESH_ON_START:
        threading.Thread(target=_refresh_loop, daemon=True).start()
    yield


app = FastAPI(
    title="PRE-MATCH",
    description=("Premier League fixtures and live table from football-data.org, "
                 "with outcome probabilities from a calibrated random forest."),
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ---------- response models ----------

class Health(BaseModel):
    status: str
    matches: int
    latest_match: Optional[str] = None
    live_data_configured: bool
    last_refresh: Optional[str] = None
    refresh_result: Optional[dict | str] = None

class Teams(BaseModel):
    teams: List[str]

class Probabilities(BaseModel):
    home_win: float = Field(..., ge=0, le=1)
    draw: float = Field(..., ge=0, le=1)
    away_win: float = Field(..., ge=0, le=1)

class Prediction(BaseModel):
    home_team: str
    away_team: str
    probabilities: Probabilities
    most_likely: str

class Match(BaseModel):
    date: str
    home_team: str
    away_team: str
    home_goals: int
    away_goals: int
    result: str

class Matches(BaseModel):
    matches: List[Match]

class Team(BaseModel):
    name: str
    short_name: Optional[str] = None
    display_name: str
    tla: Optional[str] = None
    crest: Optional[str] = None

class Score(BaseModel):
    home: Optional[int] = None
    away: Optional[int] = None

class Fixture(BaseModel):
    id: int
    kickoff: str
    status: str
    matchday: Optional[int] = None
    home: Team
    away: Team
    score: Score
    forecast: Optional[Probabilities] = None
    most_likely: Optional[str] = None
    note: Optional[str] = None

class Fixtures(BaseModel):
    matchday: int
    current_matchday: Optional[int] = None
    fixtures: List[Fixture]

class TableRow(BaseModel):
    position: int
    team: Team
    played: int
    won: int
    draw: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    form: Optional[str] = None

class Standings(BaseModel):
    table: List[TableRow]

# ---------- helpers ----------

@lru_cache(maxsize=1)
def known_teams():
    conn = db.get_connection()
    rows = conn.execute(
        "SELECT home_team AS t FROM matches UNION SELECT away_team FROM matches"
    ).fetchall()
    conn.close()
    return frozenset(r["t"] for r in rows)


@lru_cache(maxsize=1024)
def cached_predict(home, away, match_date):
    return P.predict(home, away, match_date)


def team_out(t, known=frozenset()):
    name = t.get("name") or t.get("shortName") or "TBD"
    return {
        "name": name,
        "short_name": t.get("shortName"),
        # our dataset's names make good short labels ("Wolves", not
        # "Wolverhampton"); fall back to football-data.org's short name
        "display_name": T.to_dataset_name(t, known) or t.get("shortName") or name,
        "tla": t.get("tla"),
        "crest": t.get("crest"),
    }


def build_fixture(m, known):
    home, away = m.get("homeTeam") or {}, m.get("awayTeam") or {}
    full_time = (m.get("score") or {}).get("fullTime") or {}
    kickoff = m.get("utcDate") or ""
    status = m.get("status") or "SCHEDULED"

    forecast = most_likely = note = None
    h = T.to_dataset_name(home, known)
    a = T.to_dataset_name(away, known)
    if status == "CANCELLED":
        note = "Cancelled"
    elif not h or not a:
        note = "No forecast yet: not enough Premier League history"
    else:
        try:
            # History strictly before kick-off, so finished matches show the
            # forecast the model would have made beforehand.
            p = cached_predict(h, a, kickoff[:10])
            forecast = {"home_win": p["H"], "draw": p["D"], "away_win": p["A"]}
            most_likely = max(p, key=p.get)
        except ValueError:
            note = "No forecast yet: not enough Premier League history"

    return {
        "id": m.get("id", 0),
        "kickoff": kickoff,
        "status": status,
        "matchday": m.get("matchday"),
        "home": team_out(home, known),
        "away": team_out(away, known),
        "score": {"home": full_time.get("home"), "away": full_time.get("away")},
        "forecast": forecast,
        "most_likely": most_likely,
        "note": note,
    }


def live_call(fn, *args):
    try:
        return fn(*args)
    except live.NotConfigured as e:
        raise HTTPException(503, str(e))
    except live.UpstreamError as e:
        raise HTTPException(502, f"Live data is unavailable right now ({e}).")

# ---------- endpoints ----------

@app.get("/")
def root():
    return {
        "service": "PRE-MATCH",
        "docs": "/docs",
        "endpoints": ["/health", "/fixtures", "/standings",
                      "/teams", "/matches", "/predict"],
    }

@app.get("/health", response_model=Health)
def health():
    return {
        "status": "ok",
        "matches": db.count_matches(),
        "latest_match": db.latest_match_date(),
        "live_data_configured": live.configured(),
        "last_refresh": refresh_state["last_run"],
        "refresh_result": refresh_state["result"],
    }

@app.get("/fixtures", response_model=Fixtures)
def fixtures(matchday: Optional[int] = Query(None, ge=1, le=38,
                                             description="Defaults to the current matchday")):
    current = live_call(live.current_matchday)
    md = matchday or current
    if md is None:
        raise HTTPException(404, "No current matchday: the season may not have started.")
    raw = live_call(live.matches, md)
    known = known_teams()
    return {
        "matchday": md,
        "current_matchday": current,
        "fixtures": [build_fixture(m, known) for m in raw],
    }

@app.get("/standings", response_model=Standings)
def standings():
    rows = live_call(live.standings)
    known = known_teams()
    return {"table": [{
        "position": r.get("position", i + 1),
        "team": team_out(r.get("team") or {}, known),
        "played": r.get("playedGames", 0),
        "won": r.get("won", 0),
        "draw": r.get("draw", 0),
        "lost": r.get("lost", 0),
        "goals_for": r.get("goalsFor", 0),
        "goals_against": r.get("goalsAgainst", 0),
        "goal_difference": r.get("goalDifference", 0),
        "points": r.get("points", 0),
        "form": r.get("form"),
    } for i, r in enumerate(rows)]}

@app.get("/teams", response_model=Teams)
def teams():
    conn = db.get_connection()
    rows = conn.execute("""
        SELECT DISTINCT home_team AS team FROM matches
        WHERE season = (SELECT MAX(season) FROM matches)
        ORDER BY team
    """).fetchall()
    conn.close()
    return {"teams": [r["team"] for r in rows]}

@app.get("/matches", response_model=Matches)
def recent_matches(
    team: str | None = Query(None, description="Filter to one team"),
    limit: int = Query(20, ge=1, le=100),
):
    conn = db.get_connection()
    q = """
        SELECT iso_date, home_team, away_team, fthg, ftag, ftr
        FROM matches WHERE ftr IS NOT NULL
    """
    params = []
    if team:
        q += " AND (home_team = ? OR away_team = ?)"
        params += [team, team]
    q += " ORDER BY iso_date DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(q, params).fetchall()
    conn.close()

    return {"matches": [{
        "date": r["iso_date"],
        "home_team": r["home_team"],
        "away_team": r["away_team"],
        "home_goals": r["fthg"],
        "away_goals": r["ftag"],
        "result": r["ftr"],
    } for r in rows]}

@app.get("/predict", response_model=Prediction)
def get_prediction(
    home: str = Query(..., description="Home team name"),
    away: str = Query(..., description="Away team name"),
):
    if home == away:
        raise HTTPException(400, "A team cannot play itself")
    try:
        proba = P.predict(home, away)
    except ValueError as e:
        raise HTTPException(404, str(e))

    return {
        "home_team": home,
        "away_team": away,
        "probabilities": {
            "home_win": proba["H"],
            "draw": proba["D"],
            "away_win": proba["A"],
        },
        "most_likely": max(proba, key=proba.get),
    }
