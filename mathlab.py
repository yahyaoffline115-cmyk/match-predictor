"""The math behind PRE-MATCH's goals model, power ratings and beat chains.

Goals model (Dixon & Coles, 1997)
    Each side's goals are Poisson, with
        log(rate) = base + home advantage + attack(team) - defence(opponent).
    The parameters are fitted by iteratively reweighted least squares (IRLS):
    every step solves the normal equations (X^T W X + lambda R) b = X^T W z,
    where X is the design matrix (one row per team per match). Recent matches
    weigh more (time decay), the ridge term lambda R keeps the system solvable
    and shrinks teams with few games, and a correction rho fixes how often
    low scores (0-0, 1-0, 0-1, 1-1) happen.

Power ratings (Massey, 1997)
    Solve M r = p: M counts the games between teams (games played on the
    diagonal, minus the games against each opponent off it) and p is each
    team's goal difference. One equation is swapped for "ratings sum to 0",
    so a rating is goal difference per game, adjusted for the opponents faced.

Beat chains
    Results as a directed graph, an arrow from winner to loser. Breadth-first
    search finds the shortest chain of wins from one team to another.
"""
import math
from collections import deque
from datetime import date, timedelta

import numpy as np

import db

HALF_LIFE_DAYS = 180  # a match half a year old counts half as much
WINDOW_DAYS = 730     # fit on the last two years
RIDGE = 0.5
RHO_GRID = [r / 100 for r in range(-20, 11)]
GRID_SIZE = 6         # score grid shown in the app: 0-5 goals each


def results(since=None, before=None, season=None):
    """Finished league matches as dicts, oldest first."""
    sql = "SELECT iso_date, season, home_team, away_team, fthg, ftag FROM matches WHERE ftr IS NOT NULL"
    params = []
    for clause, value in (("iso_date >= ?", since), ("iso_date < ?", before), ("season = ?", season)):
        if value:
            sql += f" AND {clause}"
            params.append(value)
    conn = db.get_connection()
    try:
        rows = conn.execute(sql + " ORDER BY iso_date", params).fetchall()
    finally:
        conn.close()
    return [{"date": r["iso_date"], "season": r["season"], "home": r["home_team"], "away": r["away_team"],
             "hg": r["fthg"], "ag": r["ftag"]} for r in rows]


def latest_season():
    conn = db.get_connection()
    try:
        return conn.execute("SELECT MAX(season) FROM matches").fetchone()[0]
    finally:
        conn.close()


# ---------- goals model ----------

def fit_goals(matches, today):
    """Fit the Dixon-Coles model to matches before `today` (an ISO date)."""
    teams = sorted({m["home"] for m in matches} | {m["away"] for m in matches})
    if len(teams) < 2:
        raise ValueError("Not enough matches to fit the goals model")
    idx = {t: i for i, t in enumerate(teams)}
    n, p = len(teams), 2 + 2 * len(teams)  # base, home, attack x n, defence x n

    rows, goals, weights = [], [], []
    end = date.fromisoformat(today)
    for m in matches:
        age = (end - date.fromisoformat(m["date"])).days
        w = 0.5 ** (age / HALF_LIFE_DAYS)
        h, a = idx[m["home"]], idx[m["away"]]
        for scorer, opponent, at_home, g in ((h, a, 1, m["hg"]), (a, h, 0, m["ag"])):
            x = np.zeros(p)
            x[0], x[1] = 1, at_home
            x[2 + scorer], x[2 + n + opponent] = 1, -1
            rows.append(x)
            goals.append(g)
            weights.append(w)
    X, y, w = np.array(rows), np.array(goals, float), np.array(weights)

    R = np.eye(p)
    R[0, 0] = R[1, 1] = 0  # no shrinkage on the base rate or home advantage
    b = np.zeros(p)
    b[0] = math.log(max(y.mean(), 0.1))
    for _ in range(50):
        eta = X @ b
        mu = np.exp(eta)
        z = eta + (y - mu) / mu        # working response
        W = w * mu                     # working weights
        A = X.T @ (W[:, None] * X) + RIDGE * R
        new = np.linalg.solve(A, X.T @ (W * z))
        done = np.max(np.abs(new - b)) < 1e-9
        b = new
        if done:
            break

    model = {"teams": teams, "base": float(b[0]), "home": float(b[1]),
             "attack": {t: float(b[2 + i]) for t, i in idx.items()},
             "defence": {t: float(b[2 + n + i]) for t, i in idx.items()}, "rho": 0.0}
    model["rho"] = _fit_rho(model, matches, w[::2])
    return model


def rates(model, home, away):
    """Expected goals (home, away). KeyError if a team isn't in the model."""
    att, dfc = model["attack"], model["defence"]
    lh = math.exp(model["base"] + model["home"] + att[home] - dfc[away])
    la = math.exp(model["base"] + att[away] - dfc[home])
    return lh, la


def _tau(i, j, lh, la, rho):
    if i == 0 and j == 0:
        return 1 - lh * la * rho
    if i == 0 and j == 1:
        return 1 + lh * rho
    if i == 1 and j == 0:
        return 1 + la * rho
    if i == 1 and j == 1:
        return 1 - rho
    return 1.0


def _fit_rho(model, matches, weights):
    """Grid search for the low-score correction that best fits the results."""
    low = [(m, w, *rates(model, m["home"], m["away"])) for m, w in zip(matches, weights)
           if m["hg"] <= 1 and m["ag"] <= 1]
    best, best_ll = 0.0, -math.inf
    for rho in RHO_GRID:
        taus = [(_tau(m["hg"], m["ag"], lh, la, rho), w) for m, w, lh, la in low]
        if any(t <= 0 for t, _ in taus):
            continue
        ll = sum(w * math.log(t) for t, w in taus)
        if ll > best_ll:
            best, best_ll = rho, ll
    return best


def score_grid(lh, la, rho, size=11):
    """P(home scores i, away scores j) for 0 <= i, j < size, summing to 1."""
    ph = [math.exp(-lh) * lh ** k / math.factorial(k) for k in range(size)]
    pa = [math.exp(-la) * la ** k / math.factorial(k) for k in range(size)]
    grid = np.array([[ph[i] * pa[j] * _tau(i, j, lh, la, rho) for j in range(size)] for i in range(size)])
    return grid / grid.sum()


def forecast(model, home, away):
    """Expected goals, win/draw/loss, the most likely scores and a 6x6 grid."""
    lh, la = rates(model, home, away)
    g = score_grid(lh, la, model["rho"])
    top = sorted(((g[i, j], i, j) for i in range(GRID_SIZE) for j in range(GRID_SIZE)), reverse=True)[:3]
    return {
        "home_xg": round(lh, 2), "away_xg": round(la, 2),
        "outcome": {"home_win": round(float(np.tril(g, -1).sum()), 4), "draw": round(float(np.trace(g)), 4),
                    "away_win": round(float(np.triu(g, 1).sum()), 4)},
        "top": [{"home": i, "away": j, "p": round(float(pr), 4)} for pr, i, j in top],
        "grid": [[round(float(g[i, j]), 4) for j in range(GRID_SIZE)] for i in range(GRID_SIZE)],
        "rho": model["rho"],
    }


def goals_model(today):
    """Fit on the two years of results before `today`."""
    since = (date.fromisoformat(today) - timedelta(days=WINDOW_DAYS)).isoformat()
    return fit_goals(results(since=since, before=today), today)


# ---------- power ratings ----------

def massey(matches):
    """Massey ratings: {team: goal difference per game, adjusted for opponents}."""
    teams = sorted({m["home"] for m in matches} | {m["away"] for m in matches})
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    M, p = np.zeros((n, n)), np.zeros(n)
    for m in matches:
        h, a, d = idx[m["home"]], idx[m["away"]], m["hg"] - m["ag"]
        M[h, h] += 1
        M[a, a] += 1
        M[h, a] -= 1
        M[a, h] -= 1
        p[h] += d
        p[a] -= d
    M[-1, :], p[-1] = 1, 0  # M is singular; pin the ratings to sum to zero
    r = np.linalg.solve(M, p)
    return {t: float(r[i]) for t, i in idx.items()}


# ---------- beat chains ----------

def beat_chain(matches, start, goal):
    """Shortest chain of wins start -> ... -> goal, as a list of matches, or None."""
    wins = {}
    for m in sorted(matches, key=lambda m: m["date"], reverse=True):  # prefer recent results
        if m["hg"] == m["ag"]:
            continue
        winner, loser = (m["home"], m["away"]) if m["hg"] > m["ag"] else (m["away"], m["home"])
        wins.setdefault(winner, []).append((loser, m))
    came_from = {start: None}
    queue = deque([start])
    while queue:
        team = queue.popleft()
        if team == goal:
            break
        for loser, m in wins.get(team, []):
            if loser not in came_from:
                came_from[loser] = (team, m)
                queue.append(loser)
    if goal not in came_from or start == goal:
        return None
    chain, team = [], goal
    while came_from[team]:
        team, m = came_from[team]
        chain.append(m)
    return chain[::-1]
