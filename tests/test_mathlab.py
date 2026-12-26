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


def test_score_grid_is_a_probability_distribution():
    g = mathlab.score_grid(1.4, 1.1, -0.05)
    assert abs(g.sum() - 1) < 1e-12 and (g >= 0).all()


def test_massey_solves_a_small_system_by_hand():
    # A beat B 2-0, B beat C 1-0, A beat C 3-0: ratings 5/3, -1/3, -4/3
    games = [{"home": "A", "away": "B", "hg": 2, "ag": 0}, {"home": "B", "away": "C", "hg": 1, "ag": 0},
             {"home": "A", "away": "C", "hg": 3, "ag": 0}]
    r = mathlab.massey(games)
    assert np.allclose([r["A"], r["B"], r["C"]], [5 / 3, -1 / 3, -4 / 3])


def test_beat_chain_finds_the_shortest_path():
    games = [{"date": "2026-01-0%d" % i, "home": h, "away": a, "hg": hg, "ag": ag}
             for i, (h, a, hg, ag) in enumerate([("A", "B", 1, 0), ("B", "C", 2, 1), ("D", "C", 0, 3),
                                                  ("A", "D", 1, 1)], 1)]
    chain = mathlab.beat_chain(games, "A", "D")
    assert [(m["home"], m["away"]) for m in chain] == [("A", "B"), ("B", "C"), ("D", "C")]  # C won away at D
    assert mathlab.beat_chain(games, "D", "A") is None  # D never beat anyone
    games.append({"date": "2026-01-09", "home": "D", "away": "A", "hg": 0, "ag": 2})
    assert len(mathlab.beat_chain(games, "A", "D")) == 1  # a direct win is shorter
