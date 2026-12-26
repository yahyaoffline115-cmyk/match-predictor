import math
from datetime import date, timedelta

import numpy as np

import mathlab

TEAMS = ["A", "B", "C", "D", "E", "F"]
ATTACK = {"A": .5, "B": .3, "C": 0, "D": 0, "E": -.3, "F": -.5}
DEFENCE = {"A": .4, "B": .2, "C": 0, "D": 0, "E": -.2, "F": -.4}


def simulate(seed=7, rounds=30):
    """Results drawn from a known model, to check the fit can recover it."""
    rng = np.random.default_rng(seed)
    start, out = date(2026, 1, 1), []
    for r in range(rounds):
        for h in TEAMS:
            for a in TEAMS:
                if h != a:
                    lh = math.exp(.1 + .25 + ATTACK[h] - DEFENCE[a])
                    la = math.exp(.1 + ATTACK[a] - DEFENCE[h])
                    out.append({"date": (start + timedelta(days=r)).isoformat(), "season": "x", "home": h,
                                "away": a, "hg": int(rng.poisson(lh)), "ag": int(rng.poisson(la))})
    return out


def test_goals_model_recovers_known_strengths():
    model = mathlab.fit_goals(simulate(), "2026-02-01")
    assert abs(model["home"] - .25) < .08  # home advantage
    fitted = [model["attack"][t] for t in TEAMS]
    assert np.corrcoef(fitted, [ATTACK[t] for t in TEAMS])[0, 1] > .95
    assert np.corrcoef([model["defence"][t] for t in TEAMS], [DEFENCE[t] for t in TEAMS])[0, 1] > .95
    assert -0.2 <= model["rho"] <= 0.1


def test_forecast_adds_up():
    model = mathlab.fit_goals(simulate(), "2026-02-01")
    f = mathlab.forecast(model, "A", "F")
    assert f["home_xg"] > f["away_xg"]
    assert abs(sum(f["outcome"].values()) - 1) < 1e-3
    assert len(f["grid"]) == 6 and all(len(r) == 6 for r in f["grid"])
    assert sum(map(sum, f["grid"])) < 1  # the grid stops at 5 goals
    best = f["top"][0]
    assert f["grid"][best["home"]][best["away"]] == max(map(max, f["grid"]))
    assert f["predicted"]["home"] > f["predicted"]["away"]  # this model's own pick is a home win
    assert 0 < f["btts"] < 1 and 0 < f["over_2_5"] < 1
    assert f["home_clean_sheet"] > f["away_clean_sheet"]  # F rarely scores against A


def test_predicted_score_follows_the_pick():
    model = mathlab.fit_goals(simulate(), "2026-02-01")
    for pick, rule in (("H", lambda h, a: h > a), ("D", lambda h, a: h == a), ("A", lambda h, a: h < a)):
        s = mathlab.forecast(model, "C", "D", pick)["predicted"]
        assert rule(s["home"], s["away"])


def test_score_grid_is_a_probability_distribution():
    g = mathlab.score_grid(1.4, 1.1, -0.05)
    assert abs(g.sum() - 1) < 1e-12 and (g >= 0).all()




CLUBS = [f"T{i:02d}" for i in range(20)]


def two_seasons(seed=3):
    """A full season, then a new one: strengths fall from T00 to T19."""
    rng = np.random.default_rng(seed)
    strength = {t: .5 - .05 * i for i, t in enumerate(CLUBS)}
    out = []
    for season, start in (("old", date(2025, 8, 1)), ("new", date(2026, 8, 1))):
        pairs = [(h, a) for h in CLUBS for a in CLUBS if h != a]
        for k, i in enumerate(rng.permutation(len(pairs))):
            h, a = pairs[i]
            out.append({"date": (start + timedelta(days=k // 10)).isoformat(), "season": season, "home": h, "away": a,
                        "hg": int(rng.poisson(math.exp(.45 + strength[h] - strength[a]))),
                        "ag": int(rng.poisson(math.exp(.2 + strength[a] - strength[h])))})
    return out


def halfway():
    games = two_seasons()
    new = [m for m in games if m["season"] == "new"]
    played = new[:190]
    model = mathlab.fit_goals([m for m in games if m["season"] == "old"] + played, played[-1]["date"])
    return model, played, new


def test_season_simulation_adds_up():
    model, played, _ = halfway()
    sim = mathlab.simulate_season(model, played, sims=2000, seed=1)
    rows = {r["team"]: r for r in sim["teams"]}
    assert sim["games_left"] == 190 and len(rows) == 20
    assert abs(sum(r["title"] for r in rows.values()) - 1) < 1e-3
    assert abs(sum(r["top4"] for r in rows.values()) - 4) < 1e-3
    assert abs(sum(r["relegation"] for r in rows.values()) - 3) < 1e-3
    assert all(abs(sum(r["positions"]) - 1) < 1e-3 for r in rows.values())
    assert all(r["expected_points"] >= r["points"] for r in rows.values())
    assert max(rows.values(), key=lambda r: r["title"])["team"] == "T00"
    order = [r["team"] for r in sim["teams"]]  # sorted by expected points
    assert set(order[:5]) <= set(CLUBS[:7]) and set(order[-5:]) <= set(CLUBS[13:])  # strong up top, weak at the bottom
    assert mathlab.simulate_season(model, played, sims=2000, seed=1) == sim  # same seed, same answer


def test_a_finished_season_is_certain():
    model, _, new = halfway()
    sim = mathlab.simulate_season(model, new, sims=200)
    assert sim["games_left"] == 0
    rows = sim["teams"]
    assert rows[0]["title"] == 1 and rows[0]["points"] == max(r["points"] for r in rows)
    assert all(p in (0, 1) for r in rows for p in (r["title"], r["top4"], r["relegation"]))
    assert sum(r["relegation"] for r in rows) == 3


def test_simulation_needs_all_twenty_teams():
    model, played, _ = halfway()
    few = [m for m in played if m["home"] != "T07" and m["away"] != "T07"]
    try:
        mathlab.simulate_season(model, few, sims=10)
    except ValueError:
        return
    raise AssertionError("expected a ValueError")
