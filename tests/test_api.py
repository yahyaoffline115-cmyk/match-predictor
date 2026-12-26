from datetime import date

import pytest
import requests
from fastapi.testclient import TestClient

import api
import espn
import photos
import sample_feed as S


@pytest.fixture
def client():
    espn.clear_cache()
    api.cached_predict.cache_clear()
    api.known_teams.cache_clear()
    api.form_guide.cache_clear()
    api.crest_book.clear()
    api._crest_checked[0] = 0.0
    return TestClient(api.app)


@pytest.fixture
def fake_espn(monkeypatch):
    days = sorted({espn._calendar_day(c) for c in S.calendar()})
    seen = []

    def board(day):
        seen.append(day)
        return S.scoreboard(day)

    monkeypatch.setattr(espn, "match_days", lambda: (days, "2026-27"))
    monkeypatch.setattr(espn, "scoreboard", board)
    monkeypatch.setattr(espn, "standings", S.standings)
    monkeypatch.setattr(espn, "summary", lambda eid: S.summary(eid))
    monkeypatch.setattr(espn, "team_roster", S.team_roster)
    return seen


def test_fixtures_have_forecasts(client, fake_espn):
    body = client.get("/fixtures", params={"date": "2026-12-26"}).json()
    assert body["date"] == "2026-12-26" and body["season"] == "2026-27"
    assert "2027-01-02" in body["days"]
    by_id = {f["id"]: f for f in body["fixtures"]}

    upcoming = by_id["740903"]
    assert upcoming["home"]["display_name"] == "Arsenal"
    p = upcoming["forecast"]
    assert abs(p["home_win"] + p["draw"] + p["away_win"] - 1) < 0.01
    assert upcoming["most_likely"] in {"H", "D", "A"}
    s = upcoming["predicted"]  # the predicted score agrees with the forecast's pick
    assert {"H": s["home"] > s["away"], "D": s["home"] == s["away"], "A": s["home"] < s["away"]}[upcoming["most_likely"]]

    finished = by_id["740901"]
    assert finished["home"]["display_name"] == "Man United"
    assert finished["score"] == {"home": 1, "away": 2}
    assert finished["forecast"] is not None  # the pre-match forecast
    assert len(finished["goals"]) == 3

    assert by_id["740902"]["away"]["display_name"] == "Wolves"
    assert [f["kickoff"] for f in body["fixtures"]] == sorted(f["kickoff"] for f in body["fixtures"])


def test_a_day_without_matches_moves_to_the_next_match_day(client, fake_espn):
    body = client.get("/fixtures", params={"date": "2026-12-23"}).json()
    assert body["date"] == "2026-12-25"
    assert fake_espn[-1] == date(2026, 12, 25)
    after_season = client.get("/fixtures", params={"date": "2027-06-01"}).json()
    assert after_season["date"] == body["days"][-1]


def test_unknown_team_gets_a_note_not_an_error(client, fake_espn):
    f = {x["id"]: x for x in client.get("/fixtures", params={"date": "2026-12-26"}).json()["fixtures"]}
    assert f["740904"]["forecast"] is None  # Coventry: no Premier League history in our data
    assert "history" in f["740904"]["note"]


def test_match_centre(client, fake_espn):
    r = client.get("/match/740901")
    assert r.status_code == 200
    body = r.json()
    assert body["match"]["status"] == "FINISHED" and body["match"]["forecast"]
    assert body["venue"] == "Old Trafford" and body["referee"] == "Michael Oliver"
    home = body["lineups"]["home"]
    assert home["formation"] == "4-2-3-1" and [len(x) for x in home["lines"]] == [1, 4, 2, 3, 1]
    assert body["best"] == {"name": "Mohamed Salah", "side": "away", "rating": 8.3}
    assert body["stats"][0]["label"] == "Possession"
    assert body["timeline"][0]["player"] == "Bruno Fernandes"
    assert [row["label"] for row in body["inputs"]["rows"]][0] == "Points per game, last 5"
    assert len(body["form"]["home"]) == 5 and body["form"]["home"][-1]["result"] in "WDL"
    assert body["h2h"] and {body["h2h"][0]["home_team"], body["h2h"][0]["away_team"]} == {"Man United", "Liverpool"}


def test_match_centre_goals_model(client, fake_espn):
    body = client.get("/match/740901").json()
    goals = body["goals"]
    assert goals["home_xg"] > 0 and goals["away_xg"] > 0
    assert len(goals["grid"]) == 6 and len(goals["top"]) == 3
    assert 0 < goals["btts"] < 1 and 0 < goals["over_2_5"] < 1
    assert 0 < goals["home_clean_sheet"] < 1 and 0 < goals["away_clean_sheet"] < 1
    assert goals["predicted"] == body["match"]["predicted"]  # one predicted score everywhere


def test_projections_mid_season(client, fake_espn):
    body = client.get("/projections", params={"date": "2024-12-27"}).json()
    teams = body["teams"]
    assert body["season"] == "2024-25" and body["through"] == "2024-12-26" and body["sims"] == 10000
    assert len(teams) == 20 and [t["position"] for t in teams] == list(range(1, 21))
    assert body["games_left"] == 380 - sum(t["played"] for t in teams) // 2
    assert abs(sum(t["title"] for t in teams) - 1) < 1e-3
    assert abs(sum(t["top4"] for t in teams) - 4) < 1e-3
    assert abs(sum(t["relegation"] for t in teams) - 3) < 1e-3
    assert all(t["expected_points"] >= t["points"] for t in teams)
    assert teams[0]["team"] == "Liverpool" and teams[0]["title"] > 0.5
    # the three most likely to go down that Boxing Day were the three that did
    down = sorted(teams, key=lambda t: -t["relegation"])[:3]
    assert {t["team"] for t in down} == {"Southampton", "Ipswich", "Leicester"}


def test_projections_after_the_season_match_the_final_table(client, fake_espn):
    body = client.get("/projections").json()  # the bundled data ends with 2024-25
    assert body["games_left"] == 0
    assert body["teams"][0]["team"] == "Liverpool" and body["teams"][0]["title"] == 1
    assert {t["team"] for t in body["teams"] if t["relegation"] == 1} == {"Southampton", "Ipswich", "Leicester"}
    assert client.get("/projections", params={"date": "1990-01-01"}).status_code == 404


def test_match_centre_managers_and_photos(client, fake_espn):
    body = client.get("/match/740901").json()
    assert body["managers"]["home"]["name"] == "Ruben Amorim"
    assert body["managers"]["away"]["name"] == "Arne Slot"
    keeper = body["lineups"]["home"]["lines"][0][0]
    assert keeper["photo"].endswith("/players/full/36031.png")
    spurs = client.get("/match/740902").json()
    assert spurs["managers"] == {"home": None, "away": None}  # not listed: left out, no error


def test_backup_photos_and_managers_from_wikidata(client, fake_espn, monkeypatch):
    monkeypatch.setitem(photos.state, "squads", photos.parse(S.WIKIDATA))
    credit = {"author": "Jane Doe", "licence": "CC BY-SA 4.0", "licence_url": None, "page": "https://commons/x"}
    monkeypatch.setattr(photos, "credits", lambda files: {f: credit for f in files})
    body = client.get("/match/740902").json()  # Spurs v Wolves: ESPN lists no managers
    assert body["managers"]["home"]["name"] == "Thomas Frank"
    assert body["managers"]["home"]["photo_alt"].startswith("https://commons.wikimedia.org/wiki/Special:FilePath/")
    assert body["managers"]["home"]["photo_credit"]["author"] == "Jane Doe"
    striker = [p for p in body["lineups"]["away"]["lines"][-1]][0]
    assert striker["name"] == "Jorgen Strand Larsen" and striker["photo_alt"]  # ø matched to o
    assert client.get("/health").json()["photo_clubs"] == 4


def test_api_football_photos_and_manager(client, fake_espn, monkeypatch):
    import apifootball
    monkeypatch.setattr(apifootball, "enabled", lambda: True)
    monkeypatch.setattr(apifootball, "squad", lambda team, known: [
        {"name": "D. Solanke", "number": 19, "photo": "https://media.api-sports.io/football/players/3.png"}]
        if team["name"].startswith("Tottenham") else [])
    monkeypatch.setattr(apifootball, "coach", lambda team, known: {"name": "Thomas Frank", "photo": "https://x/70.png"}
                        if team["name"].startswith("Tottenham") else None)
    body = client.get("/match/740902").json()
    solanke = body["lineups"]["home"]["lines"][-1][0]
    assert solanke["name"] == "Dominic Solanke" and solanke["photo_api"].endswith("/3.png")
    assert body["managers"]["home"] == {"name": "Thomas Frank", "photo": None, "photo_api": "https://x/70.png",
                                        "photo_alt": None, "photo_credit": None}
    assert client.get("/health").json()["api_football"]["on"] is True


def test_uncredited_photos_are_not_used(client, fake_espn, monkeypatch):
    monkeypatch.setitem(photos.state, "squads", photos.parse(S.WIKIDATA))
    monkeypatch.setattr(photos, "credits", lambda files: {f: None for f in files})
    body = client.get("/match/740902").json()
    assert body["managers"]["home"]["photo_alt"] is None
    assert all(p["photo_alt"] is None for row in body["lineups"]["home"]["lines"] for p in row)


def test_managers_are_optional_when_espn_fails(client, fake_espn, monkeypatch):
    def down(team_id):
        raise espn.UpstreamError("timeout")

    monkeypatch.setattr(espn, "team_roster", down)
    r = client.get("/match/740901")
    assert r.status_code == 200 and r.json()["managers"]["home"] is None


def test_match_centre_before_kick_off(client, fake_espn):
    body = client.get("/match/740903").json()
    assert body["lineups"] is None and body["stats"] == [] and body["timeline"] == []
    assert body["inputs"]["rows"] and body["form"]["away"]


def test_crests_for_form_meetings_and_the_predictor(client, fake_espn):
    body = client.get("/match/740901").json()
    assert any(r["crest"] for r in body["form"]["home"])
    first = body["h2h"][0]
    assert first["home_crest"].endswith(".png") and first["away_crest"].endswith(".png")
    teams = client.get("/teams").json()
    assert teams["crests"]["Arsenal"].endswith("/359.png")


def test_match_ids_are_checked(client, fake_espn):
    assert client.get("/match/not-a-number").status_code == 422


def test_standings(client, fake_espn):
    body = client.get("/standings").json()
    rows = body["table"]
    assert body["season"] == "2026-27"
    assert rows[0]["team"]["display_name"] == "Arsenal" and rows[0]["points"] == 42
    assert rows[0]["zone"] == "ucl" and rows[-1]["zone"] == "rel"
    assert all(len(r["form"]) <= 5 for r in rows)
    assert rows[0]["form"], "form comes from our results database"


def test_upstream_failure_is_a_502(client, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(espn.requests, "get", boom)
    assert client.get("/standings").status_code == 502
    assert client.get("/fixtures").status_code == 502


def test_unknown_match_is_a_404(client, monkeypatch):
    class Missing:
        status_code = 404

    monkeypatch.setattr(espn.requests, "get", lambda *a, **k: Missing())
    assert client.get("/match/123").status_code == 404


def test_stale_cache_is_served_when_espn_fails(client, monkeypatch):
    class Ok:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return S.standings()

    monkeypatch.setattr(espn.requests, "get", lambda *a, **k: Ok())
    assert len(client.get("/standings").json()["table"]) == 20

    # expire the cache, then make ESPN fail: the last good copy comes back
    for k, (exp, data) in list(espn._cache.items()):
        espn._cache[k] = (0, data)
    monkeypatch.setattr(espn.requests, "get",
                        lambda *a, **k: (_ for _ in ()).throw(requests.Timeout("slow")))
    assert len(client.get("/standings").json()["table"]) == 20
    assert espn.status["last_error"].endswith("Timeout")


def test_health_and_predict_still_work(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["matches"] >= 3800 and h["live_source"] == "ESPN"
    p = client.get("/predict", params={"home": "Arsenal", "away": "Chelsea"})
    assert p.status_code == 200 and p.json()["predicted"] is not None
