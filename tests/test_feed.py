from datetime import date

import espn
import feed
import sample_feed as S


def events():
    return {e["id"]: feed.event(e) for e in S.scoreboard()["events"]}


def test_event_statuses_and_scores():
    ev = events()
    assert ev["740901"]["status"] == "FINISHED"
    assert ev["740901"]["score"] == {"home": 1, "away": 2}
    assert ev["740902"]["status"] == "LIVE" and ev["740902"]["clock"] == "67'"
    assert ev["740903"]["status"] == "SCHEDULED"
    assert ev["740903"]["score"] == {"home": None, "away": None}  # no 0-0 before kick-off
    assert ev["740905"]["status"] == "POSTPONED"
    assert ev["740903"]["kickoff"] == "2026-12-26T17:30:00Z"


def test_team_fields():
    man = events()["740901"]["home"]
    assert man["name"] == "Manchester United" and man["short_name"] == "Man United"
    assert man["tla"] == "MUN"  # ESPN calls them MAN
    assert man["crest"].endswith("/360.png")
    assert man["color"] == "#DA291C"


def test_crest_falls_back_to_the_espn_logo_for_the_team_id():
    assert feed.team({"id": "359", "displayName": "Arsenal"})["crest"].endswith("/soccer/500/359.png")
    assert feed.team({})["crest"] is None


def test_goals_on_the_scoreboard():
    g = events()["740901"]["goals"]
    assert [(x["minute"], x["side"], x["player"]) for x in g] == [
        ("23'", "home", "B. Fernandes"), ("58'", "away", "M. Salah"), ("84'", "away", "F. Wirtz")]


def test_calendar_days_ignore_time_zones():
    assert espn._calendar_day("2026-12-26T08:00Z") == date(2026, 12, 26)  # midnight Pacific
    assert espn._calendar_day("2026-12-25T23:00Z") == date(2026, 12, 26)  # midnight UK summer time
    assert espn._calendar_day({"startDate": "2026-12-26T05:00Z"}) == date(2026, 12, 26)
    assert espn._calendar_day("not a date") is None


def test_table_sorted_by_rank_with_zones():
    rows, season = feed.table(S.standings())
    assert season == "2026-27"
    assert [r["team"]["tla"] for r in rows[:2]] == ["ARS", "MCI"]
    top = rows[0]
    assert (top["position"], top["played"], top["won"], top["draw"], top["lost"]) == (1, 18, 13, 3, 2)
    assert (top["goals_for"], top["goals_against"], top["goal_difference"], top["points"]) == (37, 12, 25, 42)
    assert [r["zone"] for r in rows[3:7]] == ["ucl", "uel", "uecl", None]
    assert rows[-1]["zone"] == "rel" and rows[-1]["goal_difference"] == -19


def test_lineup_rows_follow_the_formation():
    lu = feed.lineups(S.summary("740901"))
    home, away = lu["home"], lu["away"]
    assert home["formation"] == "4-2-3-1"
    assert [len(r) for r in home["lines"]] == [1, 4, 2, 3, 1]
    # left to right from the team's own point of view
    assert [p["position"] for p in home["lines"][1]] == ["LB", "CD-L", "CD-R", "RB"]
    assert [p["position"] for p in home["lines"][3]] == ["LM", "AM", "RM"]
    assert [p["position"] for p in away["lines"][2]] == ["CM-L", "DM", "CM-R"]
    assert [p["position"] for p in away["lines"][3]] == ["LW", "F", "RW"]
    assert len(home["bench"]) == 5


def test_wing_backs_join_the_midfield_line():
    lu = feed.lineups(S.summary("740902"))
    wol = lu["away"]["lines"]
    assert [len(r) for r in wol] == [1, 3, 4, 2, 1]
    assert [p["position"] for p in wol[2]] == ["LWB", "CM-L", "CM-R", "RWB"]


def test_lines_without_a_formation_still_group_players():
    starters = [{"position": p, "place": i} for i, p in enumerate("G D D D D M M M F F F".split())]
    rows = feed.lines(None, starters)
    assert [len(r) for r in rows] == [1, 4, 3, 3]


def test_players_carry_goals_cards_and_subs():
    data = S.summary("740901")
    lu = feed.annotate(feed.lineups(data), feed.timeline(data, "360"))
    players = {p["name"]: p for side in lu.values() for row in side["lines"] for p in row}
    bench = {p["name"]: p for side in lu.values() for p in side["bench"]}
    assert players["Bruno Fernandes"]["goals"] == 1
    assert players["Casemiro"]["yellow"] == 1 and players["Casemiro"]["sub_off"] == "62'"
    assert bench["Mason Mount"]["sub_on"] == "62'"
    assert bench["Florian Wirtz"]["goals"] == 1
    assert bench["Joshua Zirkzee"]["sub_on"] is None


def test_player_photos_come_from_the_player_id():
    p = feed.player({"athlete": {"id": "12345", "displayName": "Bukayo Saka"}, "starter": True})
    assert p["photo"].endswith("/headshots/soccer/players/full/12345.png")
    own = feed.player({"athlete": {"id": "1", "displayName": "X", "headshot": {"href": "https://x/1.png"}}})
    assert own["photo"] == "https://x/1.png"  # ESPN's own link wins
    assert feed.player({"athlete": {"id": "MAN8", "displayName": "Y"}})["photo"] is None


def test_managers_in_either_shape():
    assert feed.manager(S.team_roster("360")) == {
        "name": "Ruben Amorim", "photo": "https://a.espncdn.com/i/headshots/soccer/coaches/full/9101.png"}
    assert feed.manager(S.team_roster("364"))["name"] == "Arne Slot"
    assert feed.manager(S.team_roster("367")) is None
    assert feed.manager({}) is None


def test_player_ratings():
    data = S.summary("740901")
    lu = feed.annotate(feed.lineups(data), feed.timeline(data, "360"))
    best = feed.rate(lu, {"home": 1, "away": 2}, "FINISHED")
    assert best == {"name": "Mohamed Salah", "side": "away", "rating": 8.3}  # goal, assist, win
    xi = {p["name"]: p for side in lu.values() for row in side["lines"] for p in row}
    bench = {p["name"]: p for side in lu.values() for p in side["bench"]}
    assert xi["Mohamed Salah"]["potm"] and not xi["Bruno Fernandes"]["potm"]
    assert xi["Bruno Fernandes"]["rating"] > xi["Casemiro"]["rating"]  # a goal beats a yellow card
    assert xi["Alisson"]["rating"] < 6.3  # keeper conceded
    assert bench["Florian Wirtz"]["rating"] == 7.5  # came on and scored
    assert bench["Joshua Zirkzee"]["rating"] is None  # never came on
    assert all(3.0 <= p["rating"] <= 10.0 for p in xi.values())


def test_no_ratings_before_kick_off():
    lu = feed.lineups(S.summary("740901"))
    assert feed.rate(lu, {"home": None, "away": None}, "SCHEDULED") is None


def test_timeline():
    tl = feed.timeline(S.summary("740901"), "360")
    kinds = [m["type"] for m in tl]
    assert kinds == ["goal", "yellow", "yellow", "ht", "goal", "sub", "sub", "sub", "sub", "goal", "ft"]
    first = tl[0]
    assert (first["minute"], first["side"], first["player"], first["detail"]) == (
        "23'", "home", "Bruno Fernandes", "Assist: Bryan Mbeumo")
    sub = tl[5]
    assert (sub["player"], sub["detail"], sub["side"]) == ("Mason Mount", "Off: Casemiro", "home")
    assert tl[4]["detail"] == "Assist: Dominik Szoboszlai"


def test_event_kinds():
    assert feed.kind_of("Goal - Header") == "goal"
    assert feed.kind_of("Own Goal") == "og"
    assert feed.kind_of("Penalty - Scored") == "pen"
    assert feed.kind_of("Penalty - Missed") == "pen_miss"
    assert feed.kind_of("Red Card") == "red"
    assert feed.kind_of("Second Yellow Card") == "red"
    assert feed.kind_of("VAR - Goal disallowed") is None
    assert feed.kind_of("Kickoff") is None


def test_stats_pair_home_and_away():
    rows = {r["key"]: r for r in feed.stats(S.summary("740901"), "360")}
    assert rows["possessionPct"]["home"] == 46.3 and rows["possessionPct"]["label"] == "Possession"
    assert rows["passPct"]["home"] == 81.0  # fractions become percentages
    assert rows["shotsOnTarget"]["away"] == 7


def test_header_and_game_info():
    data = S.summary("740901")
    ev = feed.summary_event(data)
    assert ev["home"]["crest"].endswith("/360.png")  # header teams use "logos"
    assert ev["score"] == {"home": 1, "away": 2}
    info = feed.game_info(data)
    assert info["venue"] == "Old Trafford" and info["referee"] == "Michael Oliver"
    assert info["attendance"] == 73812


def test_missing_sections_are_empty_not_errors():
    data = S.summary("740903")  # before kick-off: header only
    assert feed.lineups(data) is None
    assert feed.stats(data, "359") == []
    assert feed.timeline(data, "359") == []
    assert feed.table({}) == ([], None)
    assert feed.event({}) is None
