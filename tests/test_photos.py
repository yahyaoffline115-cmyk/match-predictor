import photos
import sample_feed as S


class Reply:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_names_and_clubs_normalise():
    assert photos.norm("Ibrahima Konaté") == "ibrahima konate"
    assert photos.norm("Jørgen Strand Larsen") == "jorgen strand larsen"
    assert photos.club_key("Brighton & Hove Albion F.C.") == photos.club_key("Brighton & Hove Albion")
    assert photos.club_key("A.F.C. Bournemouth") == photos.club_key("AFC Bournemouth") == "bournemouth"


def test_parse_groups_by_club_and_skips_duplicates_and_unnamed():
    squads = photos.parse(S.WIKIDATA)
    assert set(squads) == {"manchester united", "liverpool", "tottenham hotspur", "wolverhampton wanderers"}
    assert [p["file"] for p in squads["manchester united"]["players"]] == ["Bruno Fernandes 2023.jpg"]
    assert squads["liverpool"]["managers"][0]["name"] == "Arne Slot"
    assert [p["name"] for p in squads["wolverhampton wanderers"]["players"]] == ["Jørgen Strand Larsen"]


def test_finding_people():
    liv = photos.parse(S.WIKIDATA)["liverpool"]["players"]
    assert photos.find(liv, "Ibrahima Konate")["name"] == "Ibrahima Konaté"  # accents
    assert photos.find(liv, "Alisson")["name"] == "Alisson Becker"  # one name on ESPN
    assert photos.find(liv, "Virgil van Dijk") is None
    two = [{"name": "Toti Gomes", "file": "a"}, {"name": "Joao Gomes", "file": "b"}]
    assert photos.find(two, "Rodrigo Gomes") is None  # shared surname: no guess


def test_squad_for_matches_espn_names():
    photos.state["squads"] = photos.parse(S.WIKIDATA)
    try:
        assert photos.squad_for({"name": "Wolverhampton Wanderers", "short_name": "Wolves"})
        assert photos.squad_for({"name": "Arsenal"}) is None
    finally:
        photos.state["squads"] = {}


def test_credits_strip_html_skip_missing_and_are_kept(monkeypatch):
    photos._credits.clear()
    calls = []
    monkeypatch.setattr(photos.requests, "get", lambda *a, **k: calls.append(k) or Reply(S.COMMONS))
    got = photos.credits(["Bruno Fernandes 2023.jpg", "Missing photo.jpg"])
    assert got["Bruno Fernandes 2023.jpg"]["author"] == "Jane Doe"
    assert got["Bruno Fernandes 2023.jpg"]["licence"] == "CC BY-SA 4.0"
    assert got["Missing photo.jpg"] is None
    photos.credits(["Bruno Fernandes 2023.jpg"])
    assert len(calls) == 1  # second time comes from memory
    photos._credits.clear()
