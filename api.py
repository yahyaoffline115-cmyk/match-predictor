import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import apifootball
import db
import espn
import feed
import fetch
import history
import mathlab
import photos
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
    photos.refresh()  # who plays for whom, for backup photos; failures are fine
    refresh_state["last_run"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    known_teams.cache_clear()
    cached_predict.cache_clear()
    cached_goals_model.cache_clear()
    cached_projections.cache_clear()
    form_guide.cache_clear()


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
    description=("Premier League fixtures, live scores, lineups and the table from ESPN, "
                 "with outcome probabilities from a calibrated random forest."),
    version="0.3.0",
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
    live_source: str
    live_last_ok: Optional[str] = None
    live_last_error: Optional[str] = None
    last_refresh: Optional[str] = None
    refresh_result: Optional[dict | str] = None
    photo_clubs: int = 0
    photo_error: Optional[str] = None
    api_football: dict = {}

class Teams(BaseModel):
    teams: List[str]
    crests: dict[str, str] = {}

class Probabilities(BaseModel):
    home_win: float = Field(..., ge=0, le=1)
    draw: float = Field(..., ge=0, le=1)
    away_win: float = Field(..., ge=0, le=1)

class Scoreline(BaseModel):
    home: int
    away: int

class Prediction(BaseModel):
    home_team: str
    away_team: str
    probabilities: Probabilities
    most_likely: str
    predicted: Optional[Scoreline] = None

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
    id: Optional[str] = None
    name: str
    short_name: Optional[str] = None
    display_name: str
    tla: Optional[str] = None
    crest: Optional[str] = None
    color: Optional[str] = None
    alt_color: Optional[str] = None

class Score(BaseModel):
    home: Optional[int] = None
    away: Optional[int] = None

class Goal(BaseModel):
    minute: Optional[str] = None
    type: str
    side: str
    player: Optional[str] = None

class Fixture(BaseModel):
    id: str
    kickoff: str
    status: str
    clock: Optional[str] = None
    detail: Optional[str] = None
    home: Team
    away: Team
    score: Score
    goals: List[Goal] = []
    venue: Optional[str] = None
    forecast: Optional[Probabilities] = None
    most_likely: Optional[str] = None
    predicted: Optional[Scoreline] = None
    note: Optional[str] = None

class Fixtures(BaseModel):
    date: str
    days: List[str]
    season: Optional[str] = None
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
    form: List[str] = []
    zone: Optional[str] = None
    zone_label: Optional[str] = None

class Standings(BaseModel):
    season: Optional[str] = None
    table: List[TableRow]

class Credit(BaseModel):
    author: str
    licence: Optional[str] = None
    licence_url: Optional[str] = None
    page: str

class Player(BaseModel):
    name: str
    photo: Optional[str] = None
    photo_api: Optional[str] = None
    photo_alt: Optional[str] = None
    photo_credit: Optional[Credit] = None
    short: Optional[str] = None
    number: Optional[str] = None
    position: Optional[str] = None
    goals: int = 0
    own_goals: int = 0
    assists: int = 0
    yellow: int = 0
    red: int = 0
    sub_on: Optional[str] = None
    sub_off: Optional[str] = None
    rating: Optional[float] = None
    potm: bool = False

class Lineup(BaseModel):
    formation: Optional[str] = None
    lines: List[List[Player]]
    bench: List[Player]

class Lineups(BaseModel):
    home: Lineup
    away: Lineup

class Manager(BaseModel):
    name: str
    photo: Optional[str] = None
    photo_api: Optional[str] = None
    photo_alt: Optional[str] = None
    photo_credit: Optional[Credit] = None

class Managers(BaseModel):
    home: Optional[Manager] = None
    away: Optional[Manager] = None

class Best(BaseModel):
    name: str
    side: str
    rating: float

class StatRow(BaseModel):
    key: str
    label: str
    home: float
    away: float
    unit: str = ""

class Moment(BaseModel):
    type: str
    minute: Optional[str] = None
    side: Optional[str] = None
    player: Optional[str] = None
    detail: Optional[str] = None

class Result(BaseModel):
    date: str
    opponent: str
    venue: str
    gf: int
    ga: int
    result: str
    crest: Optional[str] = None

class Meeting(BaseModel):
    date: str
    home_team: str
    away_team: str
    home_goals: int
    away_goals: int
    home_crest: Optional[str] = None
    away_crest: Optional[str] = None

class InputRow(BaseModel):
    label: str
    home: Optional[float] = None
    away: Optional[float] = None
    better: Optional[str] = None

class Inputs(BaseModel):
    rows: List[InputRow]
    h2h: Optional[float] = None
    meetings: int = 0

class Form(BaseModel):
    home: List[Result] = []
    away: List[Result] = []

class ScoreChance(BaseModel):
    home: int
    away: int
    p: float

class GoalsForecast(BaseModel):
    home_xg: float
    away_xg: float
    outcome: Probabilities
    predicted: Scoreline
    btts: float
    over_2_5: float
    home_clean_sheet: float
    away_clean_sheet: float
    top: List[ScoreChance]
    grid: List[List[float]]
    rho: float

class Projection(BaseModel):
    position: int
    team: str
    crest: Optional[str] = None
    played: int
    points: int
    expected_points: float
    title: float = Field(..., ge=0, le=1)
    top4: float = Field(..., ge=0, le=1)
    relegation: float = Field(..., ge=0, le=1)
    positions: List[float]

class Projections(BaseModel):
    season: Optional[str] = None
    through: str
    games_left: int
    sims: int
    teams: List[Projection]

class MatchCentre(BaseModel):
    match: Fixture
    venue: Optional[str] = None
    referee: Optional[str] = None
    attendance: Optional[int] = None
    lineups: Optional[Lineups] = None
    best: Optional[Best] = None
    managers: Managers = Managers()
    stats: List[StatRow] = []
    timeline: List[Moment] = []
    inputs: Optional[Inputs] = None
    form: Form
    h2h: List[Meeting] = []
    goals: Optional[GoalsForecast] = None

# ---------- helpers ----------

NO_HISTORY = "No forecast yet: not enough Premier League history"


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


@lru_cache(maxsize=32)
def cached_goals_model(day):
    """The goals model fitted on results before `day`, so it never sees the match it predicts."""
    return mathlab.goals_model(day)


def goals_forecast(home, away, day, pick=None):
    """The goals model's forecast from results before `day`, or None for a team it doesn't know."""
    try:
        return mathlab.forecast(cached_goals_model(day), home, away, pick)
    except (KeyError, ValueError):
        return None  # a team without enough recent league games


@lru_cache(maxsize=4)
def cached_projections(season, upto):
    """Simulate the rest of `season` from its results before `upto` (same data, same answer)."""
    played = mathlab.results(season=season, before=upto)
    return mathlab.simulate_season(cached_goals_model(upto), played, seed=int(upto.replace("-", "")))


def season_label(code):
    return f"20{code[:2]}-{code[2:]}" if code and len(code) == 4 else code


@lru_cache(maxsize=1)
def form_guide():
    return history.form_guide()


# Our dataset's team names -> crest URLs, learned from ESPN as teams turn up,
# so form lists, past meetings and the predictor can show crests too.
crest_book = {}
_crest_checked = [0.0]


def learn_crest(team):
    if team.get("crest") and team.get("display_name"):
        crest_book[team["display_name"]] = team["crest"]


def crests():
    """The crest book, topped up from the live table when it's thin."""
    if len(crest_book) < 20 and time.time() - _crest_checked[0] > 600:
        _crest_checked[0] = time.time()
        try:
            rows, _ = feed.table(espn.standings())
        except (espn.UpstreamError, espn.NotFound):
            rows = []
        known = known_teams()
        for r in rows:
            learn_crest(dict(r["team"], display_name=T.to_dataset_name(r["team"], known) or r["team"]["name"]))
    return crest_book


def name_teams(fx, known):
    """Add our dataset's names (good short labels, like "Wolves") and return them."""
    names = []
    for side in ("home", "away"):
        t = fx[side] = dict(fx[side])
        name = T.to_dataset_name(t, known)
        t["display_name"] = name or t.get("short_name") or t["name"]
        learn_crest(t)
        names.append(name)
    return names


def with_forecast(fx, known):
    fx = dict(fx, forecast=None, most_likely=None, predicted=None, note=None)
    h, a = name_teams(fx, known)
    if fx["status"] == "CANCELLED":
        fx["note"] = "Cancelled"
    elif not h or not a:
        fx["note"] = NO_HISTORY
    else:
        try:
            # History strictly before kick-off, so finished matches show the
            # forecast the model would have made beforehand.
            p = cached_predict(h, a, fx["kickoff"][:10])
            fx["forecast"] = {"home_win": p["H"], "draw": p["D"], "away_win": p["A"]}
            fx["most_likely"] = max(p, key=p.get)
            goals = goals_forecast(h, a, fx["kickoff"][:10], fx["most_likely"])
            fx["predicted"] = goals and goals["predicted"]  # the likeliest score for that result
        except ValueError:
            fx["note"] = NO_HISTORY
    return fx, h, a


def add_backup_photos(fx, lineups, managers):
    """Backup photos for when ESPN has none: API-Football's (if a key is set),
    then Wikimedia Commons' (only credited ones). Also fills in a manager ESPN
    doesn't list, from API-Football or Wikidata."""
    known = known_teams()
    for side in ("home", "away"):
        if not apifootball.enabled():
            break
        if lineups:
            api_squad = apifootball.squad(fx[side], known) or []
            for p in [x for row in lineups[side]["lines"] for x in row] + lineups[side]["bench"]:
                hit = apifootball.match(api_squad, p["name"], p["number"])
                if hit:
                    p["photo_api"] = hit["photo"]
        boss = apifootball.coach(fx[side], known)
        if boss and not managers.get(side):
            managers[side] = {"name": boss["name"], "photo": None, "photo_api": boss["photo"]}
        elif boss and photos.norm(boss["name"]) == photos.norm(managers[side]["name"]):
            managers[side]["photo_api"] = boss["photo"]

    wanted = []
    for side in ("home", "away"):
        squad = photos.squad_for(fx[side])
        if not squad:
            continue
        if lineups:
            for p in [x for row in lineups[side]["lines"] for x in row] + lineups[side]["bench"]:
                hit = photos.find(squad["players"], p["name"])
                if hit:
                    wanted.append((p, hit["file"]))
        m = managers.get(side)
        hit = photos.find(squad["managers"], m["name"]) if m else (squad["managers"] or [None])[0]
        if hit:
            if not m:
                m = managers[side] = {"name": hit["name"], "photo": None}
            wanted.append((m, hit["file"]))
    if not wanted:
        return
    found = photos.credits([f for _, f in wanted])
    for target, f in wanted:
        if found.get(f):
            target["photo_alt"] = photos.thumb(f)
            target["photo_credit"] = found[f]


def snap(days, target):
    """target if it's a match day, else the next match day (or the last one)."""
    if not days or target in days:
        return target
    return next((d for d in days if d >= target), days[-1])


def live_call(fn, *args):
    try:
        return fn(*args)
    except espn.NotFound:
        raise HTTPException(404, "ESPN has no match with that id.")
    except espn.UpstreamError as e:
        raise HTTPException(502, f"Live data is unavailable right now ({e}).")

# ---------- endpoints ----------

@app.get("/")
def root():
    return {
        "service": "PRE-MATCH",
        "docs": "/docs",
        "endpoints": ["/health", "/fixtures", "/match/{id}", "/standings", "/projections",
                      "/teams", "/matches", "/predict"],
    }

@app.get("/health", response_model=Health)
def health():
    return {
        "status": "ok",
        "matches": db.count_matches(),
        "latest_match": db.latest_match_date(),
        "live_source": "ESPN",
        "live_last_ok": espn.status["last_ok"],
        "live_last_error": espn.status["last_error"],
        "last_refresh": refresh_state["last_run"],
        "refresh_result": refresh_state["result"],
        "photo_clubs": len(photos.state["squads"]),
        "photo_error": photos.state["error"],
        "api_football": {"on": apifootball.enabled(), **apifootball.status},
    }

@app.get("/fixtures", response_model=Fixtures)
def fixtures(day: Optional[date] = Query(
        None, alias="date",
        description="YYYY-MM-DD. If there are no matches that day you get the next match day.")):
    days, season = live_call(espn.match_days)
    chosen = snap(days, day or datetime.now(timezone.utc).date())
    board = live_call(espn.scoreboard, chosen)
    known = known_teams()
    events = filter(None, map(feed.event, board.get("events") or []))
    out = sorted((with_forecast(e, known)[0] for e in events),
                 key=lambda f: (f["kickoff"], f["home"]["name"]))
    return {"date": chosen.isoformat(), "days": [d.isoformat() for d in days],
            "season": season, "fixtures": out}

@app.get("/match/{event_id}", response_model=MatchCentre)
def match_centre(event_id: str = Path(..., pattern=r"^\d{1,12}$")):
    raw = live_call(espn.summary, event_id)
    base = feed.summary_event(raw)
    if not base:
        raise HTTPException(404, "ESPN has no match with that id.")
    fx, h, a = with_forecast(base, known_teams())
    home_id = fx["home"]["id"]
    moments = feed.timeline(raw, home_id)
    lineups = feed.lineups(raw)
    best = None
    if lineups:
        feed.annotate(lineups, moments)
        best = feed.rate(lineups, fx["score"], fx["status"])

    # managers: from the match's own rosters if ESPN lists them there, else each club's squad page
    managers = {}
    for side in ("home", "away"):
        found = next(filter(None, (feed.manager(r) for r in raw.get("rosters") or [] if r.get("homeAway") == side)), None)
        if not found and fx[side]["id"]:
            try:
                found = feed.manager(espn.team_roster(fx[side]["id"]))
            except (espn.UpstreamError, espn.NotFound):
                found = None
        managers[side] = found

    add_backup_photos(fx, lineups, managers)

    day = fx["kickoff"][:10] or None
    inputs = None
    if fx["forecast"]:
        try:
            inputs = P.explain(h, a, day)
        except ValueError:
            pass

    book = crests()
    form = {"home": history.recent(h, day) if h else [], "away": history.recent(a, day) if a else []}
    for r in form["home"] + form["away"]:
        r["crest"] = book.get(r["opponent"])
    meetings = history.meetings(h, a, day) if h and a else []
    for x in meetings:
        x["home_crest"], x["away_crest"] = book.get(x["home_team"]), book.get(x["away_team"])

    goals = goals_forecast(h, a, day, fx["most_likely"]) if h and a and day else None

    return {
        "match": fx,
        **feed.game_info(raw),
        "lineups": lineups,
        "best": best,
        "managers": managers,
        "stats": feed.stats(raw, home_id),
        "timeline": moments,
        "inputs": inputs,
        "form": form,
        "h2h": meetings,
        "goals": goals,
    }

@app.get("/standings", response_model=Standings)
def standings():
    rows, season = feed.table(live_call(espn.standings))
    if not rows:
        raise HTTPException(502, "The live table is unavailable right now.")
    known, guide = known_teams(), form_guide()
    for r in rows:
        name = T.to_dataset_name(r["team"], known)
        r["team"]["display_name"] = name or r["team"].get("short_name") or r["team"]["name"]
        r["form"] = guide.get(name, [])
        learn_crest(r["team"])
    return {"season": season, "table": rows}

@app.get("/projections", response_model=Projections)
def projections(day: Optional[date] = Query(
        None, alias="date", description="YYYY-MM-DD: the projections as they stood that morning. Defaults to now.")):
    """Title, top 4 and relegation chances from simulating the rest of the season."""
    last = mathlab.latest_result(before=day.isoformat() if day else None)
    if not last:
        raise HTTPException(404, "No results before that date")
    through, season = last
    upto = (date.fromisoformat(through) + timedelta(days=1)).isoformat()
    try:
        sim = cached_projections(season, upto)
    except ValueError as e:
        raise HTTPException(404, str(e))
    book = crests()
    return {"season": season_label(season), "through": through, "games_left": sim["games_left"], "sims": sim["sims"],
            "teams": [dict(t, position=i, crest=book.get(t["team"])) for i, t in enumerate(sim["teams"], 1)]}

@app.get("/teams", response_model=Teams)
def teams():
    conn = db.get_connection()
    rows = conn.execute("""
        SELECT DISTINCT home_team AS team FROM matches
        WHERE season = (SELECT MAX(season) FROM matches)
        ORDER BY team
    """).fetchall()
    conn.close()
    names = [r["team"] for r in rows]
    book = crests()
    return {"teams": names, "crests": {n: book[n] for n in names if n in book}}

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
    goals = goals_forecast(home, away, (date.today() + timedelta(days=1)).isoformat(), max(proba, key=proba.get))
    predicted = goals and goals["predicted"]

    return {
        "home_team": home,
        "away_team": away,
        "probabilities": {
            "home_win": proba["H"],
            "draw": proba["D"],
            "away_win": proba["A"],
        },
        "most_likely": max(proba, key=proba.get),
        "predicted": predicted,
    }
