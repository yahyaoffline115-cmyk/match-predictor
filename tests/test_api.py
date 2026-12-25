import json
from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient

import api
import live

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def client():
    live.clear_cache()
    api.cached_predict.cache_clear()
    api.known_teams.cache_clear()
    return TestClient(api.app)


@pytest.fixture
def fake_live(monkeypatch):
    monkeypatch.setattr(live, "current_matchday", lambda: 20)
    monkeypatch.setattr(live, "matches", lambda md: load("matches.json")["matches"])
    monkeypatch.setattr(live, "standings",
                        lambda: load("standings.json")["standings"][0]["table"])


def test_fixtures_have_forecasts(client, fake_live):
    r = client.get("/fixtures")
    assert r.status_code == 200
    body = r.json()
    assert body["matchday"] == 20 and body["current_matchday"] == 20
    by_id = {f["id"]: f for f in body["fixtures"]}

    upcoming = by_id[1001]
    assert upcoming["home"]["name"] == "Arsenal FC"
    assert upcoming["home"]["crest"].endswith("57.png")
    p = upcoming["forecast"]
    assert abs(p["home_win"] + p["draw"] + p["away_win"] - 1) < 0.01
    assert upcoming["most_likely"] in {"H", "D", "A"}

    finished = by_id[1002]
    assert finished["status"] == "FINISHED"
    assert finished["score"] == {"home": 1, "away": 2}
    assert finished["forecast"] is not None  # pre-match forecast

    assert by_id[1003]["forecast"] is not None  # Wolverhampton -> Wolves
    assert by_id[1003]["away"]["display_name"] == "Wolves"
    assert by_id[1004]["home"]["display_name"] == "Coventry"  # not in our data yet


def test_unknown_team_gets_a_note_not_an_error(client, fake_live):
    f = {x["id"]: x for x in client.get("/fixtures").json()["fixtures"]}[1004]
    assert f["forecast"] is None
    assert "history" in f["note"]


def test_standings(client, fake_live):
    rows = client.get("/standings").json()["table"]
    assert rows[0]["team"]["short_name"] == "Liverpool"
    assert rows[0]["points"] == 45 and rows[0]["goal_difference"] == 25
    assert rows[1]["form"] is None


def test_missing_key_is_a_clear_503(client, monkeypatch):
    monkeypatch.delenv("FOOTBALL_DATA_API_KEY", raising=False)
    r = client.get("/fixtures")
    assert r.status_code == 503
    assert "FOOTBALL_DATA_API_KEY" in r.json()["detail"]


def test_upstream_failure_is_a_502(client, monkeypatch):
    monkeypatch.setenv("FOOTBALL_DATA_API_KEY", "test-key")

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(live.requests, "get", boom)
    assert client.get("/standings").status_code == 502


def test_stale_cache_is_served_when_api_fails(client, monkeypatch):
    monkeypatch.setenv("FOOTBALL_DATA_API_KEY", "test-key")

    class Ok:
        status_code = 200
        def json(self):
            return load("standings.json")

    monkeypatch.setattr(live.requests, "get", lambda *a, **k: Ok())
    assert len(live.standings()) == 2

    # expire the cache, then make the API fail: last good copy comes back
    for k, (exp, data) in list(live._cache.items()):
        live._cache[k] = (0, data)
    monkeypatch.setattr(live.requests, "get",
                        lambda *a, **k: (_ for _ in ()).throw(requests.Timeout("slow")))
    assert len(live.standings()) == 2


def test_health_and_predict_still_work(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["matches"] >= 3800
    p = client.get("/predict", params={"home": "Arsenal", "away": "Chelsea"})
    assert p.status_code == 200
