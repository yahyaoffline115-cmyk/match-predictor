from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List
import db
import predict as P

app = FastAPI(
    title="Match Predictor",
    description="Premier League match outcome probabilities from a calibrated random forest.",
    version="0.1.0",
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

# ---------- endpoints ----------

@app.get("/")
def root():
    return {
        "service": "Match Predictor",
        "docs": "/docs",
        "endpoints": ["/health", "/teams", "/matches", "/predict"],
    }

@app.get("/health", response_model=Health)
def health():
    conn = db.get_connection()
    n = conn.execute("SELECT COUNT(*) AS n FROM matches").fetchone()["n"]
    conn.close()
    return {"status": "ok", "matches": n}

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