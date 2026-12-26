"""Hand-made payloads shaped like ESPN's Premier League feed.

The tests and dev_server.py use these instead of calling ESPN. The clubs are
real; every score, lineup, stat and table position here is invented.
"""
from datetime import date, timedelta
from urllib.parse import quote

DAY = date(2026, 12, 26)
LOGO = "https://a.espncdn.com/i/teamlogos/soccer/500/{}.png"

# abbreviation: (ESPN id, name, short name, colour, alternate colour)
CLUBS = {
    "ARS": ("359", "Arsenal", "Arsenal", "e20520", "132257"),
    "AVL": ("362", "Aston Villa", "Aston Villa", "660e36", "95bfe5"),
    "BOU": ("349", "AFC Bournemouth", "Bournemouth", "d71920", "000000"),
    "BRE": ("337", "Brentford", "Brentford", "e30613", "fbb800"),
    "BHA": ("331", "Brighton & Hove Albion", "Brighton", "0057b8", "ffcd00"),
    "CHE": ("363", "Chelsea", "Chelsea", "034694", "dba111"),
    "COV": ("388", "Coventry City", "Coventry", "6cabdd", "ffffff"),
    "CRY": ("384", "Crystal Palace", "Crystal Palace", "1b458f", "c4122e"),
    "EVE": ("368", "Everton", "Everton", "003399", "ffffff"),
    "FUL": ("370", "Fulham", "Fulham", "ffffff", "000000"),
    "LEE": ("357", "Leeds United", "Leeds", "ffffff", "1d428a"),
    "LIV": ("364", "Liverpool", "Liverpool", "d11317", "f6eb61"),
    "MNC": ("382", "Manchester City", "Man City", "6cabdd", "1c2c5b"),
    "MAN": ("360", "Manchester United", "Man United", "da291c", "fbe122"),
    "NEW": ("361", "Newcastle United", "Newcastle", "241f20", "41b6e6"),
    "NFO": ("393", "Nottingham Forest", "Nottm Forest", "dd0000", "ffffff"),
    "SUN": ("366", "Sunderland", "Sunderland", "eb172b", "211e1e"),
    "TOT": ("367", "Tottenham Hotspur", "Tottenham", "132257", "ffffff"),
    "WHU": ("371", "West Ham United", "West Ham", "7a263a", "1bb1e7"),
    "WOL": ("380", "Wolverhampton Wanderers", "Wolves", "fdb913", "231f20"),
}


def team(abbr, logos=False):
    tid, name, short, color, alt = CLUBS[abbr]
    t = {"id": tid, "abbreviation": abbr, "displayName": name, "shortDisplayName": short,
         "name": name, "location": name, "color": color, "alternateColor": alt, "isActive": True}
    if logos:
        t["logos"] = [{"href": LOGO.format(tid), "rel": ["full", "default"]}]
    else:
        t["logo"] = LOGO.format(tid)
    return t


def status(state, name, short, clock="0'", completed=False):
    return {"clock": 0.0, "displayClock": clock, "period": 0,
            "type": {"id": "1", "name": name, "state": state, "completed": completed,
                     "description": name.title(), "detail": short, "shortDetail": short}}


PRE = status("pre", "STATUS_SCHEDULED", "Sat, December 26th")
FT = status("post", "STATUS_FULL_TIME", "FT", "90'+5'", True)
LIVE = status("in", "STATUS_SECOND_HALF", "67'", "67'")
PPD = status("post", "STATUS_POSTPONED", "Postponed")


def goal(minute, abbr, scorer, short):
    return {"type": {"id": "70", "text": "Goal"}, "clock": {"value": minute * 60, "displayValue": f"{minute}'"},
            "team": {"id": CLUBS[abbr][0]}, "scoreValue": 1, "scoringPlay": True, "redCard": False,
            "yellowCard": False, "penaltyKick": False, "ownGoal": False,
            "athletesInvolved": [{"displayName": scorer, "shortName": short}]}


# id: (home, away, kick-off hour:min UTC, status, home score, away score, venue, goals)
MATCHES = {
    "740901": ("MAN", "LIV", "12:30", FT, "1", "2", "Old Trafford",
               [goal(23, "MAN", "Bruno Fernandes", "B. Fernandes"), goal(58, "LIV", "Mohamed Salah", "M. Salah"),
                goal(84, "LIV", "Florian Wirtz", "F. Wirtz")]),
    "740902": ("TOT", "WOL", "15:00", LIVE, "1", "1", "Tottenham Hotspur Stadium",
               [goal(31, "TOT", "Dominic Solanke", "D. Solanke"), goal(52, "WOL", "Jørgen Strand Larsen", "J. Strand Larsen")]),
    "740903": ("ARS", "CHE", "17:30", PRE, "0", "0", "Emirates Stadium", []),
    "740904": ("COV", "EVE", "20:00", PRE, "0", "0", "Coventry Building Society Arena", []),
    "740905": ("BRE", "FUL", "15:00", PPD, "0", "0", "Gtech Community Stadium", []),
}


def kickoff(day, hm):
    return f"{day.isoformat()}T{hm}Z"


def competition(eid, day, logos=False):
    home, away, hm, st, hs, as_, venue, details = MATCHES[eid]
    return {"id": eid, "date": kickoff(day, hm), "status": st, "venue": {"fullName": venue},
            "competitors": [
                {"id": CLUBS[home][0], "homeAway": "home", "order": 0, "score": hs, "form": "WDWLW",
                 "team": team(home, logos)},
                {"id": CLUBS[away][0], "homeAway": "away", "order": 1, "score": as_, "form": "LWDWW",
                 "team": team(away, logos)},
            ],
            "details": details}


def calendar(day=DAY):
    offsets = [-7, -6, -1, 0, 1, 2, 6, 7]
    return [f"{day + timedelta(days=o)}T08:00Z" for o in offsets]


def scoreboard(day=DAY):
    events = []
    for eid, (home, away, hm, st, *_rest) in MATCHES.items():
        comp = competition(eid, day)
        events.append({"id": eid, "date": comp["date"], "name": f"{CLUBS[away][1]} at {CLUBS[home][1]}",
                       "shortName": f"{away} @ {home}", "status": st, "competitions": [comp]})
    return {"leagues": [{"id": "700", "name": "English Premier League", "abbreviation": "ENG.1",
                         "season": {"year": 2026, "displayName": "2026-27 English Premier League"},
                         "calendarType": "day", "calendarIsWhitelist": True, "calendar": calendar(day)}],
            "events": events}


# ---------- the table ----------

# abbreviation, won, drawn, lost, goals for, goals against (invented)
TABLE = [
    ("ARS", 13, 3, 2, 37, 12), ("MNC", 12, 3, 3, 40, 18), ("LIV", 11, 4, 3, 35, 20),
    ("CHE", 10, 5, 3, 33, 17), ("AVL", 9, 5, 4, 26, 21), ("NEW", 8, 6, 4, 27, 20),
    ("MAN", 8, 5, 5, 28, 24), ("TOT", 8, 4, 6, 30, 25), ("BHA", 7, 6, 5, 28, 26),
    ("CRY", 7, 5, 6, 22, 21), ("BRE", 7, 4, 7, 27, 28), ("FUL", 6, 6, 6, 23, 24),
    ("EVE", 6, 5, 7, 19, 22), ("BOU", 6, 4, 8, 24, 30), ("NFO", 5, 5, 8, 20, 27),
    ("SUN", 5, 4, 9, 18, 28), ("LEE", 4, 6, 8, 19, 29), ("WHU", 4, 4, 10, 20, 34),
    ("COV", 3, 5, 10, 17, 31), ("WOL", 2, 5, 11, 14, 33),
]
NOTES = {1: "Champions League", 2: "Champions League", 3: "Champions League", 4: "Champions League",
         5: "Europa League", 6: "Conference League qualifying", 18: "Relegation", 19: "Relegation",
         20: "Relegation"}


def _stat(name, abbr, value):
    return {"name": name, "abbreviation": abbr, "value": float(value), "displayValue": str(value)}


def standings():
    entries = []
    for rank, (abbr, w, d, l, gf, ga) in enumerate(TABLE, 1):
        e = {"team": team(abbr, logos=True), "stats": [
            _stat("gamesPlayed", "GP", w + d + l), _stat("losses", "L", l),
            _stat("pointDifferential", "GD", gf - ga), _stat("points", "P", 3 * w + d),
            _stat("pointsAgainst", "A", ga), _stat("pointsFor", "F", gf), _stat("rank", "R", rank),
            _stat("ties", "D", d), _stat("wins", "W", w)]}
        if rank in NOTES:
            e["note"] = {"color": "#81D6AC", "description": NOTES[rank], "rank": rank}
        entries.append(e)
    entries.reverse()  # ESPN's order isn't guaranteed; the parser sorts by rank
    return {"name": "English Premier League", "children": [{
        "name": "2026-27 English Premier League",
        "standings": {"season": 2026, "seasonDisplayName": "2026-27", "entries": entries}}]}


# ---------- one match ----------

SQUADS = {  # number name position[*goals][+assists][y][r]; then the bench
    "MAN": ("4-2-3-1",
            "31 Senne Lammens G|23 Luke Shaw LB|4 Matthijs de Ligt CD-L|15 Leny Yoro CD-R|2 Diogo Dalot RB|"
            "37 Kobbie Mainoo CM-L|18 Casemiro CM-R y|10 Matheus Cunha LM|8 Bruno Fernandes AM *|"
            "19 Bryan Mbeumo RM +|30 Benjamin Sesko F",
            "7 Mason Mount|16 Amad|11 Joshua Zirkzee|5 Harry Maguire|1 Altay Bayindir"),
    "LIV": ("4-3-3",
            "1 Alisson G|6 Milos Kerkez LB|4 Virgil van Dijk CD-L|5 Ibrahima Konate CD-R|30 Jeremie Frimpong RB|"
            "8 Dominik Szoboszlai CM-L +|38 Ryan Gravenberch DM|10 Alexis Mac Allister CM-R y|18 Cody Gakpo LW|"
            "9 Alexander Isak F|11 Mohamed Salah RW *+",
            "7 Florian Wirtz *|22 Hugo Ekitike|17 Curtis Jones|2 Joe Gomez|25 Giorgi Mamardashvili"),
    "TOT": ("4-2-3-1",
            "1 Guglielmo Vicario G|13 Destiny Udogie LB|37 Micky van de Ven CD-L|17 Cristian Romero CD-R|"
            "23 Pedro Porro RB +|30 Rodrigo Bentancur CM-L|8 Yves Bissouma CM-R y|21 Dejan Kulusevski LM|"
            "7 Xavi Simons AM|20 Mohammed Kudus RM|19 Dominic Solanke F *",
            "28 Wilson Odobert|10 James Maddison|24 Djed Spence|14 Archie Gray|40 Brandon Austin"),
    "WOL": ("3-4-2-1",
            "1 Jose Sa G|24 Toti Gomes CD-L|4 Emmanuel Agbadou CD|15 Santiago Bueno CD-R|3 Hugo Bueno LWB|"
            "8 Joao Gomes CM-L|7 Andre CM-R +|2 Matt Doherty RWB|10 Jhon Arias AM-L|11 Hwang Hee-chan AM-R|"
            "9 Jorgen Strand Larsen F *",
            "21 Fer Lopez|17 Rodrigo Gomes|22 Ki-Jana Hoever|5 Yerson Mosquera|25 Daniel Bentley"),
}

# minute, kind, club, text, participants
MOMENTS = {
    "740901": [
        (0, "Kickoff", None, "First Half begins.", []),
        (23, "Goal", "MAN", "Goal! Manchester United 1, Liverpool 0. Bruno Fernandes (Manchester United) right "
                            "footed shot from outside the box. Assisted by Bryan Mbeumo.",
         ["Bruno Fernandes", "Bryan Mbeumo"]),
        (38, "Yellow Card", "MAN", "Casemiro (Manchester United) is shown the yellow card for a bad foul.", ["Casemiro"]),
        (45, "Yellow Card", "LIV", "Alexis Mac Allister (Liverpool) is shown the yellow card.", ["Alexis Mac Allister"]),
        (45, "Halftime", None, "First Half ends, Manchester United 1, Liverpool 0.", []),
        (58, "Goal", "LIV", "Goal! Manchester United 1, Liverpool 1. Mohamed Salah (Liverpool) left footed shot from "
                            "the centre of the box. Assisted by Dominik Szoboszlai with a through ball.",
         ["Mohamed Salah", "Dominik Szoboszlai"]),
        (62, "Substitution", "MAN", "Substitution, Manchester United. Mason Mount replaces Casemiro.",
         ["Mason Mount", "Casemiro"]),
        (70, "Substitution", "LIV", "Substitution, Liverpool. Florian Wirtz replaces Cody Gakpo.",
         ["Florian Wirtz", "Cody Gakpo"]),
        (75, "Substitution", "MAN", "Substitution, Manchester United. Amad replaces Bryan Mbeumo.",
         ["Amad", "Bryan Mbeumo"]),
        (80, "Substitution", "LIV", "Substitution, Liverpool. Hugo Ekitike replaces Alexander Isak.",
         ["Hugo Ekitike", "Alexander Isak"]),
        (84, "Goal", "LIV", "Goal! Manchester United 1, Liverpool 2. Florian Wirtz (Liverpool) right footed shot "
                            "from the centre of the box. Assisted by Mohamed Salah.",
         ["Florian Wirtz", "Mohamed Salah"]),
        (95, "End Regular Time", None, "Second Half ends, Manchester United 1, Liverpool 2.", []),
    ],
    "740902": [
        (31, "Goal", "TOT", "Goal! Tottenham Hotspur 1, Wolverhampton Wanderers 0. Dominic Solanke (Tottenham "
                            "Hotspur) header from the centre of the box. Assisted by Pedro Porro with a cross.",
         ["Dominic Solanke", "Pedro Porro"]),
        (40, "Yellow Card", "TOT", "Yves Bissouma (Tottenham Hotspur) is shown the yellow card.", ["Yves Bissouma"]),
        (45, "Halftime", None, "First Half ends.", []),
        (52, "Goal", "WOL", "Goal! Tottenham Hotspur 1, Wolverhampton Wanderers 1. Jorgen Strand Larsen "
                            "(Wolverhampton Wanderers) right footed shot. Assisted by Andre.",
         ["Jorgen Strand Larsen", "Andre"]),
        (61, "Substitution", "TOT", "Substitution, Tottenham Hotspur. Wilson Odobert replaces Dejan Kulusevski.",
         ["Wilson Odobert", "Dejan Kulusevski"]),
    ],
}

STATS = {  # name, label, home, away
    "740901": [("possessionPct", "Possession", "46.3", "53.7"), ("totalShots", "SHOTS", "11", "15"),
               ("shotsOnTarget", "ON GOAL", "4", "7"), ("wonCorners", "Corner Kicks", "5", "6"),
               ("accuratePasses", "Accurate Passes", "371", "455"), ("passPct", "Pass Completion %", "0.81", "0.86"),
               ("foulsCommitted", "Fouls", "12", "9"), ("yellowCards", "Yellow Cards", "1", "1"),
               ("redCards", "Red Cards", "0", "0"), ("offsides", "Offsides", "2", "1"), ("saves", "Saves", "5", "3")],
    "740902": [("possessionPct", "Possession", "58.1", "41.9"), ("totalShots", "SHOTS", "10", "6"),
               ("shotsOnTarget", "ON GOAL", "4", "2"), ("wonCorners", "Corner Kicks", "6", "2"),
               ("foulsCommitted", "Fouls", "7", "10"), ("yellowCards", "Yellow Cards", "1", "0")],
}


def _roster(abbr, side, eid):
    formation, xi, bench = SQUADS[abbr]
    moments = MOMENTS.get(eid, [])
    subs_on = {p[0]: m for m, k, _, _, p in moments if k == "Substitution"}
    subs_off = {p[1]: m for m, k, _, _, p in moments if k == "Substitution"}
    roster = []
    for i, spec in enumerate(xi.split("|") + bench.split("|")):
        starter = i < 11
        parts = spec.split()
        number, flags = parts[0], set()
        if starter:
            while parts[-1] in ("*", "+", "*+", "y", "r"):
                flags.add(parts.pop())
            pos, name = parts[-1], " ".join(parts[1:-1])
        else:
            if parts[-1] == "*":
                flags.add(parts.pop())
            pos, name = "SUB", " ".join(parts[1:])
        goals = 1 if ("*" in flags or "*+" in flags) else 0
        assists = 1 if ("+" in flags or "*+" in flags) else 0
        on, off = subs_on.get(name), subs_off.get(name)
        plays = [{"substitution": True, "clock": {"displayValue": f"{m}'"}} for m in (on, off) if m is not None]
        roster.append({
            "active": True, "starter": starter, "jersey": number,
            "athlete": {"id": f"{CLUBS[abbr][0]}{int(number):02d}", "displayName": name, "fullName": name},
            "position": {"name": pos, "displayName": pos, "abbreviation": pos},
            "formationPlace": str(i + 1) if starter else "0",
            "subbedIn": on is not None, "subbedOut": off is not None, "plays": plays,
            "stats": [{"name": "totalGoals", "value": goals}, {"name": "goalAssists", "value": assists},
                      {"name": "yellowCards", "value": int("y" in flags)}, {"name": "redCards", "value": 0}],
        })
    return {"homeAway": side, "formation": formation, "team": team(abbr), "roster": roster}


# Two clubs list their manager (in ESPN's two shapes); the others don't.
MANAGERS = {
    "360": {"coach": [{"id": "9101", "firstName": "Ruben", "lastName": "Amorim"}]},
    "364": {"team": {"coach": {"id": "9102", "displayName": "Arne Slot"}}},
}


def _wd(club, person, role, file):
    return {"clubLabel": {"value": club}, "personLabel": {"value": person}, "role": {"value": role},
            "image": {"value": "http://commons.wikimedia.org/wiki/Special:FilePath/" + quote(file)}}


# Rows shaped like Wikidata's SPARQL results (the photo file names are made up)
WIKIDATA = [
    _wd("Manchester United F.C.", "Bruno Fernandes", "player", "Bruno Fernandes 2023.jpg"),
    _wd("Manchester United F.C.", "Bruno Fernandes", "player", "Bruno Fernandes 2019.jpg"),
    _wd("Liverpool F.C.", "Alisson Becker", "player", "Alisson Becker 2022.jpg"),
    _wd("Liverpool F.C.", "Ibrahima Konaté", "player", "Ibrahima Konaté.jpg"),
    _wd("Liverpool F.C.", "Arne Slot", "manager", "Arne Slot 2024.jpg"),
    _wd("Tottenham Hotspur F.C.", "Dominic Solanke", "player", "Dominic Solanke 2024.jpg"),
    _wd("Tottenham Hotspur F.C.", "Thomas Frank", "manager", "Thomas Frank 2025.jpg"),
    _wd("Wolverhampton Wanderers F.C.", "Jørgen Strand Larsen", "player", "Jørgen Strand Larsen.jpg"),
    _wd("Wolverhampton Wanderers F.C.", "Q123456", "player", "Nameless.jpg"),
]

# Commons API reply for credits: one file credited, one missing
COMMONS = {"query": {"pages": [
    {"title": "File:Bruno Fernandes 2023.jpg", "imageinfo": [{"extmetadata": {
        "Artist": {"value": '<a href="//commons.wikimedia.org/wiki/User:JD">Jane&nbsp;Doe</a>'},
        "LicenseShortName": {"value": "CC BY-SA 4.0"},
        "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"}}}]},
    {"title": "File:Missing photo.jpg", "missing": True},
]}}


# API-Football replies (photos are made-up links)
def api_reply(response):
    return {"get": "x", "errors": [], "results": len(response), "response": response}


API_TEAMS = {"tottenham": [{"team": {"id": 47, "name": "Tottenham", "country": "England", "national": False}},
                           {"team": {"id": 9047, "name": "Tottenham U21", "country": "England", "national": False}}],
             "wolverhampton": [{"team": {"id": 39, "name": "Wolves", "country": "England", "national": False}}]}
API_SQUADS = {
    47: {"team": {"id": 47, "name": "Tottenham"}, "players": [
        {"id": 1, "name": "G. Vicario", "number": 1, "photo": "https://media.api-sports.io/football/players/1.png"},
        {"id": 2, "name": "Cristian Romero", "number": 17, "photo": "https://media.api-sports.io/football/players/2.png"},
        {"id": 3, "name": "D. Solanke", "number": 19, "photo": "https://media.api-sports.io/football/players/3.png"},
        {"id": 4, "name": "Someone Else", "number": 8, "photo": "https://media.api-sports.io/football/players/4.png"}]},
    39: {"team": {"id": 39, "name": "Wolves"}, "players": [
        {"id": 5, "name": "J. Strand Larsen", "number": 9, "photo": "https://media.api-sports.io/football/players/5.png"}]},
}
API_COACHES = {47: [{"id": 70, "name": "T. Frank", "firstname": "Thomas", "lastname": "Frank",
                     "photo": "https://media.api-sports.io/football/coachs/70.png",
                     "career": [{"team": {"id": 47}, "start": "2025-06-12", "end": None},
                                {"team": {"id": 55}, "start": "2018-10-16", "end": "2025-06-11"}]}],
               39: [{"id": 71, "name": "Old Boss", "firstname": "Old", "lastname": "Boss",
                     "photo": "https://media.api-sports.io/football/coachs/71.png",
                     "career": [{"team": {"id": 39}, "start": "2020-01-01", "end": "2024-01-01"}]}]}


def team_roster(team_id):
    return {"team": {"id": team_id}, "athletes": [], **MANAGERS.get(str(team_id), {})}


def summary(eid, day=DAY):
    home, away, *_ = MATCHES[eid]
    out = {"header": {"id": eid, "competitions": [competition(eid, day, logos=True)]},
           "gameInfo": {"venue": {"fullName": MATCHES[eid][6]},
                        "officials": [{"displayName": "Michael Oliver", "position": {"name": "Referee",
                                                                                    "displayName": "Referee"}}]}}
    if eid in MOMENTS:
        out["rosters"] = [_roster(home, "home", eid), _roster(away, "away", eid)]
        out["keyEvents"] = [{
            "id": str(i), "type": {"text": kind}, "text": text, "clock": {"value": m * 60.0, "displayValue": f"{m}'"},
            "scoringPlay": kind == "Goal", "team": {"id": CLUBS[club][0]} if club else {},
            "participants": [{"athlete": {"displayName": p}} for p in names],
        } for i, (m, kind, club, text, names) in enumerate(MOMENTS[eid])]
        out["boxscore"] = {"teams": [
            {"team": {"id": CLUBS[abbr][0]},
             "statistics": [{"name": n, "label": lab, "displayValue": vals[k]} for n, lab, *vals in STATS[eid]]}
            for k, abbr in ((0, home), (1, away))]}
        out["gameInfo"]["attendance"] = 73812 if eid == "740901" else 61204
    return out
