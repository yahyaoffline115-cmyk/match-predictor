"""Backup photos for players and managers, from Wikidata and Wikimedia Commons.

ESPN doesn't have a headshot for everyone. Wikidata knows who currently plays
for and manages each Premier League club, and links many of them to an openly
licensed photo on Wikimedia Commons. Those licences require credit, so a
photo is only used once its author and licence are known.
"""
import html
import re
import threading
import time
import unicodedata
from urllib.parse import quote, unquote

import requests

SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
HEADERS = {
    "User-Agent": "PRE-MATCH/0.4 (https://github.com/yahyaoffline115-cmyk/match-predictor; student project)",
}

# Current players (club membership with no end date) and current managers of
# clubs whose league is the Premier League (Q9448), where Wikidata has a photo.
QUERY = """
SELECT ?clubLabel ?personLabel ?role ?image WHERE {
  ?club wdt:P118 wd:Q9448 .
  {
    ?person p:P54 ?member . ?member ps:P54 ?club .
    FILTER NOT EXISTS { ?member pq:P582 ?left }
    BIND("player" AS ?role)
  } UNION {
    ?club p:P286 ?coach . ?coach ps:P286 ?person .
    FILTER NOT EXISTS { ?coach pq:P582 ?left }
    BIND("manager" AS ?role)
  }
  ?person wdt:P18 ?image .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
LIMIT 5000
"""

SPECIAL = str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "ß": "ss", "ł": "l",
                         "Ł": "L", "đ": "d", "Đ": "D", "ı": "i", "þ": "th"})
CLUB_WORDS = {"fc", "afc", "football", "club"}

state = {"squads": {}, "loaded_at": None, "error": None}
_credits = {}  # Commons file name -> credit dict, or None if it can't be credited
_lock = threading.Lock()


def norm(name):
    """Lower case, no accents or punctuation: 'Ibrahima Konaté' -> 'ibrahima konate'."""
    s = unicodedata.normalize("NFKD", (name or "").translate(SPECIAL))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace(".", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def club_key(name):
    """'Brighton & Hove Albion F.C.' and 'Brighton & Hove Albion' -> 'brighton hove albion'."""
    return " ".join(w for w in norm(name).split() if w not in CLUB_WORDS)


def thumb(file, width=120):
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(file.replace(' ', '_'))}?width={width}"


def parse(rows):
    """SPARQL result rows -> {club key: {"players": [...], "managers": [...]}}."""
    squads = {}
    for b in rows:
        try:
            club, person, role, image = (b[k]["value"] for k in ("clubLabel", "personLabel", "role", "image"))
        except (KeyError, TypeError):
            continue
        if re.fullmatch(r"Q\d+", person):  # no English name on Wikidata
            continue
        squad = squads.setdefault(club_key(club), {"players": [], "managers": []})
        group = squad["managers" if role == "manager" else "players"]
        if any(norm(p["name"]) == norm(person) for p in group):
            continue  # one photo per person is enough
        group.append({"name": person, "file": unquote(image.rsplit("/", 1)[-1]).replace("_", " ")})
    return squads


def refresh():
    """Reload who plays for whom from Wikidata. Slow (seconds), so it runs in
    the background refresh, never during a request."""
    try:
        r = requests.get(SPARQL, params={"query": QUERY, "format": "json"},
                         headers={**HEADERS, "Accept": "application/sparql-results+json"}, timeout=90)
        r.raise_for_status()
        squads = parse(r.json()["results"]["bindings"])
    except (requests.RequestException, ValueError, KeyError) as e:
        state["error"] = type(e).__name__
        return False
    with _lock:
        state.update(squads=squads, loaded_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), error=None)
    return True


def squad_for(team):
    """The Wikidata squad for a team dict from the live feed, matched on club name."""
    squads = state["squads"]
    for name in (team.get("name"), team.get("short_name"), team.get("display_name")):
        key = club_key(name or "")
        if key and key in squads:
            return squads[key]
    return None


def find(people, name):
    """A person by name: an exact match first, then a unique partial match
    (ESPN's 'Alisson' is Wikidata's 'Alisson Becker'), then a unique surname."""
    target = norm(name)
    if not target or not people:
        return None
    exact = [p for p in people if norm(p["name"]) == target]
    if exact:
        return exact[0]
    words = set(target.split())
    partial = [p for p in people if words <= set(norm(p["name"]).split())
               or set(norm(p["name"]).split()) <= words]
    if len(partial) == 1:
        return partial[0]
    surname = [p for p in people if norm(p["name"]).split()[-1:] == target.split()[-1:]]
    return surname[0] if len(surname) == 1 else None


def _plain(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return " ".join(text.split())[:80]


def credits(files):
    """Author and licence for each Commons file (50 per request, then kept)."""
    need = [f for f in dict.fromkeys(files) if f not in _credits]
    for i in range(0, len(need), 50):
        batch = need[i:i + 50]
        try:
            r = requests.get(COMMONS, headers=HEADERS, timeout=8, params={
                "action": "query", "format": "json", "formatversion": "2", "prop": "imageinfo",
                "iiprop": "extmetadata", "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl",
                "titles": "|".join(f"File:{f}" for f in batch)})
            r.raise_for_status()
            data = r.json()["query"]
        except (requests.RequestException, ValueError, KeyError):
            continue  # try again on the next request
        asked = {n["to"]: n["from"] for n in data.get("normalized", [])}
        for page in data.get("pages", []):
            title = page.get("title", "")
            file = asked.get(title, title).split(":", 1)[-1]
            meta = ((page.get("imageinfo") or [{}])[0].get("extmetadata")) or {}
            licence = (meta.get("LicenseShortName") or {}).get("value")
            _credits[file] = {
                "author": _plain((meta.get("Artist") or {}).get("value")) or "Unknown",
                "licence": licence,
                "licence_url": (meta.get("LicenseUrl") or {}).get("value"),
                "page": "https://commons.wikimedia.org/wiki/File:" + quote(file.replace(" ", "_")),
            } if licence else None
    return {f: _credits.get(f) for f in files}
