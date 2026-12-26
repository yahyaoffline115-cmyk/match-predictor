"""Turn ESPN's payloads into the shapes PRE-MATCH serves.

Pure functions with no network calls: espn.py fetches, this module reads.
ESPN's feed is undocumented, so every lookup tolerates missing fields.
"""
import re
from collections import Counter

import espn

TLA_FIX = {"MNC": "MCI", "MAN": "MUN"}  # ESPN's codes for the Manchester clubs
LOGO = "https://a.espncdn.com/i/teamlogos/soccer/500/{}.png"  # ESPN's crest for a team id
# ESPN headshots by person id. Not every player or manager has one; the app
# falls back to the shirt number or initials when an image is missing.
HEADSHOT = "https://a.espncdn.com/i/headshots/soccer/players/full/{}.png"
COACH_PHOTO = "https://a.espncdn.com/i/headshots/soccer/coaches/full/{}.png"

STATUS = {
    "STATUS_POSTPONED": "POSTPONED",
    "STATUS_CANCELED": "CANCELLED",
    "STATUS_CANCELLED": "CANCELLED",
    "STATUS_ABANDONED": "ABANDONED",
    "STATUS_SUSPENDED": "SUSPENDED",
    "STATUS_DELAYED": "DELAYED",
    "STATUS_HALFTIME": "HALFTIME",
}
STARTED = {"LIVE", "HALFTIME", "FINISHED", "ABANDONED", "SUSPENDED"}

# Team stats worth showing, in order: ESPN name, label, unit
STATS = [
    ("possessionPct", "Possession", "%"),
    ("totalShots", "Shots", ""),
    ("shotsOnTarget", "Shots on target", ""),
    ("wonCorners", "Corners", ""),
    ("accuratePasses", "Accurate passes", ""),
    ("passPct", "Pass accuracy", "%"),
    ("foulsCommitted", "Fouls", ""),
    ("yellowCards", "Yellow cards", ""),
    ("redCards", "Red cards", ""),
    ("offsides", "Offsides", ""),
    ("saves", "Saves", ""),
]

# Player stats we read: our name -> ESPN stat names or abbreviations to try
PLAYER_STATS = {
    "goals": ("totalGoals", "G"),
    "assists": ("goalAssists", "A"),
    "shots": ("totalShots", "SH"),
    "on_target": ("shotsOnTarget", "ST"),
    "saves": ("saves", "SV"),
    "conceded": ("goalsConceded", "GA"),
    "fouls": ("foulsCommitted", "FC"),
    "fouled": ("foulsSuffered", "FA"),
    "offsides": ("offsides", "OF"),
    "yellow": ("yellowCards", "YC"),
    "red": ("redCards", "RC"),
    "own_goals": ("ownGoals", "OG"),
}
RATED = {"LIVE", "HALFTIME", "FINISHED"}

# Standings columns: our name -> ESPN stat names or abbreviations to try
TABLE = {
    "played": ("gamesPlayed", "GP"),
    "won": ("wins", "W"),
    "draw": ("ties", "draws", "D"),
    "lost": ("losses", "L"),
    "goals_for": ("pointsFor", "goalsFor", "F", "GF"),
    "goals_against": ("pointsAgainst", "goalsAgainst", "A", "GA"),
    "goal_difference": ("pointDifferential", "goalDifference", "GD"),
    "points": ("points", "P", "PTS"),
    "rank": ("rank", "R"),
}


def _int(v):
    if isinstance(v, dict):
        v = v.get("value", v.get("displayValue"))
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _num(v):
    try:
        return float(str(v).strip().rstrip("%"))
    except (TypeError, ValueError):
        return None


def _hex(c):
    c = (c or "").strip().lstrip("#")
    return f"#{c.upper()}" if re.fullmatch(r"[0-9a-fA-F]{6}", c) else None


def _iso(s):
    t = espn.parse_time(s)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else (s or "")


def season_label(text):
    m = re.search(r"(20\d\d)[-/](\d\d)", text or "")
    return f"{m.group(1)}-{m.group(2)}" if m else None


# ---------- teams and matches ----------

def team(t):
    t = t or {}
    tid = str(t.get("id") or "")
    logos = t.get("logos") or [{}]
    tla = t.get("abbreviation")
    return {
        "id": tid,
        "name": t.get("displayName") or t.get("name") or "TBD",
        "short_name": t.get("shortDisplayName") or t.get("name"),
        "tla": TLA_FIX.get(tla, tla),
        "crest": t.get("logo") or logos[0].get("href") or (LOGO.format(tid) if tid else None),
        "color": _hex(t.get("color")),
        "alt_color": _hex(t.get("alternateColor")),
    }


def match_status(st):
    kind = (st or {}).get("type") or {}
    name, state = kind.get("name") or "", kind.get("state")
    if name in STATUS:
        return STATUS[name]
    if state == "in":
        return "LIVE"
    if state == "post":
        return "FINISHED" if kind.get("completed", True) else "POSTPONED"
    return "SCHEDULED"


def kind_of(text, flags=None):
    """Classify a key event or scoreboard detail: goal, pen, og, yellow, red, sub, ht, ft."""
    t = (text or "").lower()
    f = flags or {}
    if "disallowed" in t or t.startswith("var"):
        return None
    if f.get("ownGoal") or "own goal" in t:
        return "og"
    if "penalty" in t and ("miss" in t or "saved" in t):
        return "pen_miss"
    if (f.get("penaltyKick") and f.get("scoringPlay")) or ("penalty" in t and ("scored" in t or "goal" in t)):
        return "pen"
    if f.get("scoringPlay") or "goal" in t:
        return "goal"
    if f.get("redCard") or "red card" in t or "second yellow" in t:
        return "red"
    if f.get("yellowCard") or "yellow" in t:
        return "yellow"
    if "substitution" in t:
        return "sub"
    if "halftime" in t or "half time" in t:
        return "ht"
    if any(w in t for w in ("end regular time", "full time", "game end", "end of game", "match end")):
        return "ft"
    return None


def goals(details, home_id):
    """Goals and red cards from a scoreboard event, for the score line."""
    out = []
    for d in details or []:
        kind = kind_of((d.get("type") or {}).get("text"), d)
        if kind not in ("goal", "pen", "og", "red"):
            continue
        who = (d.get("athletesInvolved") or [{}])[0]
        out.append({
            "minute": (d.get("clock") or {}).get("displayValue"),
            "type": kind,
            "side": "home" if str((d.get("team") or {}).get("id")) == home_id else "away",
            "player": who.get("shortName") or who.get("displayName"),
        })
    return out


def event(ev):
    """A scoreboard event (or a summary header) -> fixture dict; None if unusable."""
    comp = (ev.get("competitions") or [{}])[0]
    sides = {c.get("homeAway"): c for c in comp.get("competitors") or []}
    if "home" not in sides or "away" not in sides:
        return None
    st = comp.get("status") or ev.get("status") or {}
    status = match_status(st)
    started = status in STARTED
    home, away = team(sides["home"].get("team")), team(sides["away"].get("team"))
    return {
        "id": str(ev.get("id") or comp.get("id") or ""),
        "kickoff": _iso(comp.get("date") or ev.get("date")),
        "status": status,
        "clock": st.get("displayClock") if status == "LIVE" else None,
        "detail": (st.get("type") or {}).get("shortDetail"),
        "home": home,
        "away": away,
        "score": {
            "home": _int(sides["home"].get("score")) if started else None,
            "away": _int(sides["away"].get("score")) if started else None,
        },
        "goals": goals(comp.get("details"), home["id"]),
        "venue": (comp.get("venue") or {}).get("fullName"),
    }


# ---------- the table ----------

def _zone(desc):
    d = (desc or "").lower()
    if "champions league" in d:
        return "ucl"
    if "europa league" in d:
        return "uel"
    if "conference" in d:
        return "uecl"
    if "relegat" in d:
        return "rel"
    return None


def _entries(data):
    for child in data.get("children") or []:
        entries = (child.get("standings") or {}).get("entries")
        if entries:
            return entries, child.get("name") or child.get("abbreviation")
    return (data.get("standings") or {}).get("entries") or [], data.get("name")


def table(data):
    entries, name = _entries(data)
    rows = []
    for e in entries:
        stats = {}
        for s in e.get("stats") or []:
            for k in (s.get("name"), s.get("abbreviation")):
                if k and k not in stats:
                    stats[k] = s.get("value", s.get("displayValue"))

        def stat(col):
            return next((_int(stats[k]) for k in TABLE[col] if _int(stats.get(k)) is not None), None)

        note = e.get("note") or {}
        row = {col: stat(col) or 0 for col in TABLE if col != "rank"}
        row.update(rank=stat("rank"), team=team(e.get("team")),
                   zone=_zone(note.get("description")), zone_label=note.get("description"))
        rows.append(row)

    rows.sort(key=lambda r: (r["rank"] or 99, -r["points"], -r["goal_difference"], -r["goals_for"]))
    for i, r in enumerate(rows, 1):
        r["position"] = r.pop("rank") or i
    return rows, season_label(name)


# ---------- one match ----------

def summary_event(data):
    header = data.get("header") or {}
    if not header.get("competitions"):
        return None
    return event({"id": header.get("id"), "competitions": header["competitions"]})


def game_info(data):
    info = data.get("gameInfo") or {}
    venue = info.get("venue") or {}
    where = ", ".join(x for x in [venue.get("fullName"), (venue.get("address") or {}).get("city")] if x)
    referee = None
    for o in info.get("officials") or []:
        pos = o.get("position") or {}
        if "referee" in str(pos.get("displayName") or pos.get("name") or "").lower():
            referee = o.get("displayName") or o.get("fullName")
            break
    return {"venue": where or None, "referee": referee, "attendance": _int(info.get("attendance")) or None}


def stats(data, home_id):
    sides = {}
    for t in (data.get("boxscore") or {}).get("teams") or []:
        tid = str((t.get("team") or {}).get("id") or "")
        side = t.get("homeAway") or ("home" if tid == home_id else "away")
        sides[side] = {s.get("name"): s.get("displayValue", s.get("value")) for s in t.get("statistics") or []}
    if set(sides) != {"home", "away"}:
        return []
    rows = []
    for key, label, unit in STATS:
        h, a = _num(sides["home"].get(key)), _num(sides["away"].get(key))
        if h is None or a is None:
            continue
        if unit == "%" and 0 < h + a <= 2:  # given as fractions
            h, a = h * 100, a * 100
        rows.append({"key": key, "label": label, "home": round(h, 1), "away": round(a, 1), "unit": unit})
    return rows


def _seconds(k):
    return _num((k.get("clock") or {}).get("value"))


def timeline(data, home_id):
    """Goals, cards and substitutions in match order, plus half- and full-time marks."""
    items = data.get("keyEvents") or []
    out = []
    for k in items:
        t = k.get("type") or {}
        kind = kind_of(f'{t.get("text") or ""} {t.get("type") or ""}', k)
        if not kind:
            continue
        if kind in ("ht", "ft"):
            if not any(e["type"] == kind for e in out):
                out.append({"type": kind, "minute": None, "side": None, "player": None, "detail": None})
            continue
        tid = str((k.get("team") or {}).get("id") or "")
        names = [(p.get("athlete") or {}).get("displayName") for p in k.get("participants") or []]
        names = [n for n in names if n]
        text = k.get("text") or ""
        item = {"type": kind, "minute": (k.get("clock") or {}).get("displayValue"),
                "side": ("home" if tid == home_id else "away") if tid else None,
                "player": names[0] if names else None, "detail": None}
        if kind in ("goal", "pen"):
            m = re.search(r"Assisted by (.+?)(?: with| following|\.|$)", text)
            item["detail"] = f"Assist: {m.group(1).strip()}" if m else ("Penalty" if kind == "pen" else None)
        elif kind == "og":
            item["detail"] = "Own goal"
        elif kind == "pen_miss":
            item["detail"] = "Missed penalty"
        elif kind == "sub":
            m = re.search(r"([^.]+?) replaces ([^.]+?)(?:\.|$)", text)
            if m:
                item["player"], item["detail"] = m.group(1).strip(), f"Off: {m.group(2).strip()}"
            elif len(names) >= 2:
                item["detail"] = f"Off: {names[1]}"
        out.append(item)

    secs = [s for s in map(_seconds, items) if s is not None]
    if len(secs) > 1 and secs[0] > secs[-1]:  # came newest first
        out.reverse()
    if not out:  # no key events: fall back to the goals in the header
        comp = (((data.get("header") or {}).get("competitions")) or [{}])[0]
        out = [{"type": g["type"], "minute": g["minute"], "side": g["side"], "player": g["player"],
                "detail": None} for g in goals(comp.get("details"), home_id)]
    return out


# ---------- lineups ----------

def _photo(person, pattern):
    """A headshot URL: ESPN's own if it sends one, else built from a numeric id."""
    shot = person.get("headshot")
    href = shot.get("href") if isinstance(shot, dict) else shot if isinstance(shot, str) else None
    pid = str(person.get("id") or "")
    return href or (pattern.format(pid) if pid.isdigit() else None)


def manager(data):
    """The manager from a roster payload (a summary roster or a team's squad), if listed."""
    for source in (data, data.get("team") or {}):
        for key in ("coach", "coaches", "manager"):
            c = source.get(key)
            if isinstance(c, list):
                c = c[0] if c else None
            if not isinstance(c, dict):
                continue
            name = c.get("displayName") or c.get("fullName") or " ".join(
                x for x in (c.get("firstName"), c.get("lastName")) if x)
            if name:
                return {"name": name, "photo": _photo(c, COACH_PHOTO)}
    return None


def _flag(v):
    return bool(v.get("didSub", True)) if isinstance(v, dict) else bool(v)


def _short(name):
    parts = (name or "").split()
    return f"{parts[0][0]}. {' '.join(parts[1:])}" if len(parts) > 1 else (name or "")


def player(p):
    a = p.get("athlete") or {}
    pos = p.get("position") or {}
    st = {}
    for s in p.get("stats") or []:
        for k in (s.get("name"), s.get("abbreviation")):
            if k and k not in st:
                st[k] = s.get("value", s.get("displayValue"))
    counts = {key: next((_int(st[n]) for n in names if _int(st.get(n)) is not None), None)
              for key, names in PLAYER_STATS.items()}
    subs = [(x.get("clock") or {}).get("displayValue") or "" for x in p.get("plays") or []
            if x.get("substitution")]
    name = a.get("displayName") or a.get("fullName") or "Unknown"
    return {
        "name": name,
        "photo": _photo(a, HEADSHOT),
        "short": a.get("shortName") or _short(name),
        "number": str(p.get("jersey") or ""),
        "position": pos.get("abbreviation"),
        "starter": bool(p.get("starter")),
        "place": _int(p.get("formationPlace")) or 0,
        **{k: v or 0 for k, v in counts.items()},
        "has_stats": any(v is not None for v in counts.values()),
        "sub_on": (subs[0] if subs else "") if _flag(p.get("subbedIn")) else None,
        "sub_off": (subs[-1] if subs else "") if _flag(p.get("subbedOut")) else None,
    }


def _depth(pos):
    """How far up the pitch a position sits: 0 keeper ... 7 striker."""
    p = (pos or "").upper()
    if p in ("G", "GK"):
        return 0
    if p.startswith("CD") or p in ("D", "LB", "RB", "CB", "SW", "DF"):
        return 1
    if p in ("LWB", "RWB", "WB"):
        return 2
    if p.startswith("DM") or p == "CDM":
        return 3
    if p.startswith("CM") or p in ("M", "MF"):
        return 4
    if p in ("LM", "RM"):
        return 4.5
    if p.startswith("AM") or p == "CAM":
        return 5
    if p in ("LW", "RW", "W"):
        return 6
    if p.startswith("CF") or p in ("F", "ST", "FW", "S"):
        return 7
    return 4


def _side(pos):
    """Left to right from the team's own point of view: -2 wide left ... 2 wide right."""
    p = (pos or "").upper()
    if p in ("LB", "LWB", "LM", "LW"):
        return -2
    if p in ("RB", "RWB", "RM", "RW"):
        return 2
    if p.endswith("-L"):
        return -1
    if p.endswith("-R"):
        return 1
    return 0


def lines(formation, starters):
    """Starters as rows from the keeper forward, each ordered left to right."""
    keepers = [p for p in starters if _depth(p["position"]) == 0][:1] or starters[:1]
    rest = sorted((p for p in starters if p not in keepers), key=lambda p: (_depth(p["position"]), p["place"]))
    counts = [int(c) for c in re.findall(r"\d", formation or "")]
    if counts and sum(counts) == len(rest):
        rows, i = [], 0
        for c in counts:
            rows.append(rest[i:i + c])
            i += c
    else:  # no usable formation: group by position instead
        bands = {}
        for p in rest:
            bands.setdefault(min(int(_depth(p["position"])) // 2, 3), []).append(p)
        rows = [bands[b] for b in sorted(bands)]
    return [keepers] + [sorted(r, key=lambda p: _side(p["position"])) for r in rows if r]


def lineups(data):
    out = {}
    for r in data.get("rosters") or []:
        side = r.get("homeAway")
        players = [player(p) for p in r.get("roster") or []]
        starters = [p for p in players if p["starter"]]
        if side not in ("home", "away") or len(starters) < 7:
            continue
        out[side] = {"formation": r.get("formation"), "lines": lines(r.get("formation"), starters),
                     "bench": [p for p in players if not p["starter"]]}
    return out if len(out) == 2 else None


def annotate(lineups_, moments):
    """Fill gaps in the lineups (sub minutes, goals, cards) from the timeline."""
    on, off = {}, {}
    count = {k: Counter() for k in ("goals", "own_goals", "yellow", "red")}
    for m in moments:
        name = m.get("player")
        if m["type"] == "sub":
            on.setdefault(name, m["minute"])
            if (m.get("detail") or "").startswith("Off: "):
                off.setdefault(m["detail"][5:], m["minute"])
        elif m["type"] in ("goal", "pen"):
            count["goals"][name] += 1
        elif m["type"] in count:
            count[m["type"]][name] += 1
    for side in lineups_.values():
        for p in [x for row in side["lines"] for x in row] + side["bench"]:
            if p["sub_on"] == "" or (p["sub_on"] is None and p["name"] in on and not p["starter"]):
                p["sub_on"] = on.get(p["name"], "")
            if p["sub_off"] == "" or (p["sub_off"] is None and p["name"] in off):
                p["sub_off"] = off.get(p["name"], "")
            for k, c in count.items():
                p[k] = max(p[k], c[p["name"]])
    return lineups_


# ---------- player ratings ----------

def _minute(text):
    m = re.match(r"\s*(\d+)", text or "")
    return int(m.group(1)) if m else None


def rate(lineups_, score, status):
    """PRE-MATCH's own player ratings, 3 to 10, from ESPN's match stats.

    Not an official rating: a simple, open formula. Everyone who plays starts
    at 6.0. Goals, assists, shots on target and saves add; cards, fouls, own
    goals and goals conceded take away; a win adds 0.3 and a loss takes 0.3.
    Marks the top-rated player and returns them, or None if nothing is rated.
    """
    if not lineups_ or status not in RATED or score.get("home") is None:
        return None
    best = None
    for side, lu in lineups_.items():
        gf, ga = score[side], score["away" if side == "home" else "home"]
        result = 0.3 if gf > ga else -0.3 if gf < ga else 0.0
        for p in [x for row in lu["lines"] for x in row] + lu["bench"]:
            p["rating"], p["potm"] = None, False
            came_on = p["sub_on"] is not None
            if not p.get("has_stats") or not (p["starter"] or came_on):
                continue
            start = (_minute(p["sub_on"]) or 0) if came_on else 0
            if status == "FINISHED" and (_minute(p["sub_off"]) or 90) - start < 10:
                continue  # too little time to judge
            role = _depth(p["position"]) if p["starter"] else None
            r = 6.0 + result
            r += 1.2 * p["goals"] + 0.8 * p["assists"]
            r += 0.25 * p["on_target"] + 0.05 * max(p["shots"] - p["on_target"], 0)
            r += 0.1 * p["fouled"] - 0.1 * p["fouls"] - 0.1 * p["offsides"]
            r -= 0.4 * min(p["yellow"], 1) + 1.5 * min(p["red"], 1) + 1.0 * p["own_goals"]
            if role == 0:  # keeper
                r += 0.3 * p["saves"] - 0.4 * ga + (0.8 if ga == 0 else 0)
            elif role in (1, 2):  # defenders and wing-backs
                r += (0.5 if ga == 0 else 0) - 0.15 * ga
            p["rating"] = round(min(10.0, max(3.0, r)), 1)
            if best is None or p["rating"] > best[0]["rating"]:
                best = (p, side)
    if not best:
        return None
    best[0]["potm"] = True
    return {"name": best[0]["name"], "side": best[1], "rating": best[0]["rating"]}
