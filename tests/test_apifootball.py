import pytest

import apifootball
import sample_feed as S

KNOWN = frozenset({"Tottenham", "Wolves", "Arsenal", "Man United"})
SPURS = {"name": "Tottenham Hotspur", "short_name": "Tottenham", "display_name": "Tottenham"}
WOLVES = {"name": "Wolverhampton Wanderers", "short_name": "Wolves", "display_name": "Wolves"}


class Reply:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


@pytest.fixture
def api(monkeypatch):
    calls = []

    def get(url, params=None, **kw):
        calls.append((url.rsplit("/", 1)[-1], params))
        path = url.split("api-sports.io/")[1]
        if path == "teams":
            return Reply(S.api_reply(S.API_TEAMS.get(params["search"], [])))
        if path == "players/squads":
            return Reply(S.api_reply([S.API_SQUADS[params["team"]]]))
        return Reply(S.api_reply(S.API_COACHES.get(params["team"], [])))

    monkeypatch.setenv("API_FOOTBALL_KEY", "test-key")
    monkeypatch.setattr(apifootball.requests, "get", get)
    for d in (apifootball._ids, apifootball._squads, apifootball._coaches):
        d.clear()
    apifootball.status.update(day=None, requests_today=0, error=None)
    return calls


def test_off_without_a_key(monkeypatch):
    monkeypatch.delenv("API_FOOTBALL_KEY", raising=False)
    assert not apifootball.enabled()
    assert apifootball.squad(SPURS, KNOWN) is None


def test_squad_found_by_search_and_kept(api):
    squad = apifootball.squad(SPURS, KNOWN)
    assert [p["name"] for p in squad][:2] == ["G. Vicario", "Cristian Romero"]
    assert apifootball._ids["tottenham hotspur"] == 47  # not the under-21s
    apifootball.squad(SPURS, KNOWN)
    assert [c[0] for c in api] == ["teams", "squads"]  # second time from memory


def test_matching_by_shirt_number_and_name(api):
    squad = apifootball.squad(SPURS, KNOWN)
    assert apifootball.match(squad, "Guglielmo Vicario", "1")["photo"].endswith("/1.png")
    assert apifootball.match(squad, "Dominic Solanke", "19")["photo"].endswith("/3.png")
    assert apifootball.match(squad, "Yves Bissouma", "8") is None  # number 8 is someone else
    assert apifootball.match(squad, "Cristian Romero", None)["photo"].endswith("/2.png")  # by name


def test_current_coach_only(api):
    assert apifootball.coach(SPURS, KNOWN) == {
        "name": "Thomas Frank", "photo": "https://media.api-sports.io/football/coachs/70.png"}
    assert apifootball.coach(WOLVES, KNOWN) is None  # their listed coach has left


def test_daily_cap(api, monkeypatch):
    monkeypatch.setattr(apifootball, "DAILY_CAP", 1)
    apifootball.squad(SPURS, KNOWN)  # uses the one request on the team search
    assert apifootball.squad(SPURS, KNOWN) is None
    assert apifootball.status["requests_today"] == 1


def test_api_errors_are_reported(api, monkeypatch):
    monkeypatch.setattr(apifootball.requests, "get",
                        lambda *a, **k: Reply({"errors": {"token": "Error/Missing application key"}, "response": []}))
    assert apifootball.squad(SPURS, KNOWN) is None
    assert "application key" in apifootball.status["error"]
