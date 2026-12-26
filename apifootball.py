"""Player photos and managers from API-Football (api-sports.io).

Optional: it switches on when API_FOOTBALL_KEY is set on the server. The free
plan allows 100 requests a day, so a club's squad is fetched only when a match
centre needs it, kept for a day, and requests stop at 90 a day.
"""
import os
import threading
import time
from datetime import datetime, timezone

import requests

import photos
import teams as T

BASE = "https://v3.football.api-sports.io"
DAILY_CAP = 90
KEEP = 24 * 3600

status = {"requests_today": 0, "day": None, "error": None}
_ids = {}     # club key -> API-Football team id
_squads = {}  # club key -> (fetched at, [players])
_coaches = {}  # club key -> (fetched at, manager or None)
_lock = threading.Lock()


def enabled():
    return bool(os.environ.get("API_FOOTBALL_KEY"))


def _get(path, params):
    """One API call, counted against the daily cap. None if it can't be made."""
    today = datetime.now(timezone.utc).date().isoformat()
    with _lock:
        if status["day"] != today:
            status.update(day=today, requests_today=0)
        if status["requests_today"] >= DAILY_CAP:
            return None
        status["requests_today"] += 1
    try:
        r = requests.get(f"{BASE}/{path}", params=params, timeout=8,
                         headers={"x-apisports-key": os.environ.get("API_FOOTBALL_KEY", "")})
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        status["error"] = type(e).__name__
        return None
    if data.get("errors"):  # a bad key or a used-up quota is reported here
        status["error"] = str(data["errors"])[:200]
        return None
    return data.get("response") or []


def same_club(api_name, team, known):
    """API-Football says 'Wolves' and 'Newcastle'; ESPN says the full names."""
    ours = team.get("display_name") or T.to_dataset_name(team, known) or team.get("name") or ""
    theirs = T.to_dataset_name(api_name, known) or api_name
    return photos.norm(theirs) == photos.norm(ours)


def club_id(team, known):
    key = photos.club_key(team.get("name") or "")
    if key in _ids:
        return _ids[key]
    word = next((w for w in key.split() if len(w) >= 3), None)
    if not word:
        return None
    for t in _get("teams", {"search": word}) or []:
        info = t.get("team") or {}
        if info.get("country") == "England" and not info.get("national") \
                and same_club(info.get("name") or "", team, known):
            _ids[key] = info["id"]
            return info["id"]
    return None


def squad(team, known):
    """The club's players with photos and shirt numbers, kept for a day."""
    if not enabled():
        return None
    key = photos.club_key(team.get("name") or "")
    hit = _squads.get(key)
    if hit and time.time() - hit[0] < KEEP:
        return hit[1]
    tid = club_id(team, known)
    if not tid:
        return None
    reply = (_get("players/squads", {"team": tid}) or [{}])[0]
    if not same_club((reply.get("team") or {}).get("name") or "", team, known):
        return None
    players = [{"name": p.get("name") or "", "number": p.get("number"), "photo": p.get("photo")}
               for p in reply.get("players") or [] if p.get("photo")]
    _squads[key] = (time.time(), players)
    return players


def coach(team, known):
    """The club's current manager, from API-Football's coach records."""
    if not enabled():
        return None
    key = photos.club_key(team.get("name") or "")
    hit = _coaches.get(key)
    if hit and time.time() - hit[0] < KEEP:
        return hit[1]
    tid = club_id(team, known)
    found = None
    for c in (_get("coachs", {"team": tid}) if tid else None) or []:
        if any((job.get("team") or {}).get("id") == tid and not job.get("end") for job in c.get("career") or []):
            first, last = c.get("firstname"), c.get("lastname")
            found = {"name": f"{first} {last}" if first and last else c.get("name") or "", "photo": c.get("photo")}
            break
    if found and not found["name"]:
        found = None
    _coaches[key] = (time.time(), found)
    return found


def _words(name):
    return {w for w in photos.norm(name).split() if len(w) > 1}


def match(players, name, number):
    """A lineup player in the squad: same shirt number and a shared name, else by name."""
    try:
        num = int(number)
    except (TypeError, ValueError):
        num = None
    same_number = [p for p in players if num is not None and p.get("number") == num]
    if len(same_number) == 1 and _words(same_number[0]["name"]) & _words(name):
        return same_number[0]
    return photos.find(players, name)
