"""PRE-MATCH's goals model and season simulator.

Goals model (Dixon & Coles, 1997)
    Each side's goals are Poisson, with
        log(rate) = base + home advantage + attack(team) - defence(opponent).
    The parameters are fitted by iteratively reweighted least squares (IRLS):
    every step solves the normal equations (X^T W X + lambda R) b = X^T W z,
    where X is the design matrix (one row per team per match). Recent matches
    weigh more (time decay), the ridge term lambda R keeps the system solvable
    and shrinks teams with few games, and a correction rho fixes how often
    low scores (0-0, 1-0, 0-1, 1-1) happen. The inverse of X^T W X + lambda R
    is the covariance of the parameters: how sure the fit is about each team.

Season simulator
    Every team plays every other team home and away (20 x 19 = 380 games), so
    the games left are the ordered pairs not played yet. Each simulated season
    first draws every team's strength from the fit's uncertainty (a multivariate
    normal, sampled with a Cholesky factor of the covariance), then each game's
    goals from Poisson. Teams are ranked on points, then goal difference, then
    goals scored, as in the Premier League.
"""
import math
from datetime import date, timedelta

import numpy as np

import db

HALF_LIFE_DAYS = 180  # a match half a year old counts half as much
WINDOW_DAYS = 730     # fit on the last two years
RIDGE = 0.5
RHO_GRID = [r / 100 for r in range(-20, 11)]
GRID_SIZE = 6         # score grid shown in the app: 0-5 goals each
SIMS = 10_000
CLUBS, TOP, DOWN = 20, 4, 3
WINS = {"H": lambda i, j: i > j, "D": lambda i, j: i == j, "A": lambda i, j: i < j}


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


def latest_result(before=None):
    """(date, season) of the newest finished match before `before`, or None."""
    sql, params = "SELECT iso_date, season FROM matches WHERE ftr IS NOT NULL", []
    if before:
        sql += " AND iso_date < ?"
        params.append(before)
    conn = db.get_connection()
    try:
        row = conn.execute(sql + " ORDER BY iso_date DESC LIMIT 1", params).fetchone()
    finally:
        conn.close()
    return (row["iso_date"], row["season"]) if row else None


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

    model = {"teams": teams, "index": idx, "params": b, "cov": np.linalg.inv(A),
             "base": float(b[0]), "home": float(b[1]),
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


def forecast(model, home, away, pick=None):
    """Expected goals, the predicted score and the chances of the usual goal markets.

    `pick` ("H", "D" or "A") is the result to predict a score for, so the score
    agrees with the headline forecast; by default it's this model's own favourite.
    """
    lh, la = rates(model, home, away)
    g = score_grid(lh, la, model["rho"])
    outcome = {"H": float(np.tril(g, -1).sum()), "D": float(np.trace(g)), "A": float(np.triu(g, 1).sum())}
    pick = pick if pick in WINS else max(outcome, key=outcome.get)
    _, ph, pa = max((g[i, j], i, j) for i in range(GRID_SIZE) for j in range(GRID_SIZE) if WINS[pick](i, j))
    top = sorted(((g[i, j], i, j) for i in range(GRID_SIZE) for j in range(GRID_SIZE)), reverse=True)[:3]
    goals = np.add.outer(np.arange(len(g)), np.arange(len(g)))
    return {
        "home_xg": round(lh, 2), "away_xg": round(la, 2),
        "outcome": {"home_win": round(outcome["H"], 4), "draw": round(outcome["D"], 4), "away_win": round(outcome["A"], 4)},
        "predicted": {"home": ph, "away": pa},
        "btts": round(float(g[1:, 1:].sum()), 4),
        "over_2_5": round(float(g[goals >= 3].sum()), 4),
        "home_clean_sheet": round(float(g[:, 0].sum()), 4),
        "away_clean_sheet": round(float(g[0, :].sum()), 4),
        "top": [{"home": i, "away": j, "p": round(float(pr), 4)} for pr, i, j in top],
        "grid": [[round(float(g[i, j]), 4) for j in range(GRID_SIZE)] for i in range(GRID_SIZE)],
        "rho": model["rho"],
    }


def goals_model(today):
    """Fit on the two years of results before `today`."""
    since = (date.fromisoformat(today) - timedelta(days=WINDOW_DAYS)).isoformat()
    return fit_goals(results(since=since, before=today), today)


# ---------- season simulator ----------

def simulate_season(model, played, sims=SIMS, seed=0, chunk=1000):
    """Play the rest of the season `sims` times from this season's results so far.

    Returns each team's average final points, the share of seasons it finishes
    in each position, and from those its title, top 4 and relegation chances.
    """
    teams = sorted({m["home"] for m in played} | {m["away"] for m in played})
    if len(teams) != CLUBS:
        raise ValueError("Projections start once all 20 teams have played")
    missing = [t for t in teams if t not in model["index"]]
    if missing:
        raise ValueError(f"No goals model for {', '.join(missing)}")
    ti = {t: i for i, t in enumerate(teams)}

    pts, gd, gf, games = (np.zeros(CLUBS) for _ in range(4))
    done = set()
    for m in played:
        h, a, d = ti[m["home"]], ti[m["away"]], m["hg"] - m["ag"]
        done.add((h, a))
        pts[h] += 3 if d > 0 else d == 0
        pts[a] += 3 if d < 0 else d == 0
        gd[h], gd[a] = gd[h] + d, gd[a] - d
        gf[h], gf[a] = gf[h] + m["hg"], gf[a] + m["ag"]
        games[h], games[a] = games[h] + 1, games[a] + 1
    left = [(h, a) for h in range(CLUBS) for a in range(CLUBS) if h != a and (h, a) not in done]

    # incidence matrices: games x teams, so per-game totals add up per team with one product
    at_home, away = np.zeros((len(left), CLUBS)), np.zeros((len(left), CLUBS))
    at_home[range(len(left)), [h for h, _ in left]] = 1
    away[range(len(left)), [a for _, a in left]] = 1
    n, col = len(model["teams"]), model["index"]
    hc = np.array([col[teams[h]] for h, _ in left], dtype=int)
    ac = np.array([col[teams[a]] for _, a in left], dtype=int)
    L = np.linalg.cholesky(model["cov"])

    rng = np.random.default_rng(seed)
    finish, total = np.zeros((CLUBS, CLUBS)), np.zeros(CLUBS)
    for start in range(0, sims, chunk):
        s = min(chunk, sims - start)
        b = model["params"] + rng.standard_normal((s, len(model["params"]))) @ L.T  # strengths for each season
        hg = rng.poisson(np.exp(b[:, [0]] + b[:, [1]] + b[:, 2 + hc] - b[:, 2 + n + ac]))
        ag = rng.poisson(np.exp(b[:, [0]] + b[:, 2 + ac] - b[:, 2 + n + hc]))
        hp = np.where(hg > ag, 3, (hg == ag).astype(int))
        ap = np.where(ag > hg, 3, (hg == ag).astype(int))
        P = pts + hp @ at_home + ap @ away
        GD = gd + (hg - ag) @ at_home + (ag - hg) @ away
        GF = gf + hg @ at_home + ag @ away
        key = P * 1e6 + (GD + 500) * 1e3 + GF + rng.random(P.shape)  # last: a coin toss for a dead heat
        order = np.argsort(-key, axis=1)  # team in each finishing position
        for pos in range(CLUBS):
            finish[:, pos] += np.bincount(order[:, pos], minlength=CLUBS)
        total += P.sum(axis=0)
    finish /= sims
    average = finish @ np.arange(1, CLUBS + 1)  # mean finishing position, to order teams level on points

    rows = [{
        "team": t, "played": int(games[i]), "points": int(pts[i]),
        "expected_points": round(float(total[i] / sims), 1),
        "title": round(float(finish[i, 0]), 4),
        "top4": round(float(finish[i, :TOP].sum()), 4),
        "relegation": round(float(finish[i, CLUBS - DOWN:].sum()), 4),
        "positions": [round(float(x), 4) for x in finish[i]],
    } for t, i in ti.items()]
    rows.sort(key=lambda r: (-r["expected_points"], average[ti[r["team"]]]))
    return {"games_left": len(left), "sims": sims, "teams": rows}
