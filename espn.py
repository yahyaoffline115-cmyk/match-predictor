"""Live Premier League data from ESPN's public site API.

No key is needed, but the API is unofficial and undocumented: ESPN can change
or block it at any time. Every response is cached, and when a call fails the
last good copy is served instead, so a blip upstream doesn't blank the site.
"""
import threading
import time
from datetime import datetime, timedelta, timezone

import requests

SITE = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1"
STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer/eng.1/standings"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; PRE-MATCH; "
                  "+https://github.com/yahyaoffline115-cmyk/match-predictor)",
    "Accept": "application/json",
}
TIMEOUT = 10
MAX_ENTRIES = 300

status = {"last_ok": None, "last_error": None}
_cache = {}  # (url, params) -> (expires_at, payload)
_lock = threading.Lock()


class UpstreamError(Exception):
    """ESPN didn't answer and there is no earlier copy to fall back on."""


class NotFound(Exception):
    """ESPN has no such match."""


def clear_cache():
    with _lock:
        _cache.clear()


def _now():
    return datetime.now(timezone.utc)


def _get(url, params=None, ttl=60, timeout=TIMEOUT):
    """GET JSON through the cache. ttl: seconds, or a function of the payload."""
    key = (url, tuple(sorted((params or {}).items())))
    with _lock:
        hit = _cache.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
        if r.status_code in (400, 404):
            raise NotFound(url)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        status["last_error"] = f"{_now():%Y-%m-%dT%H:%M:%SZ} {type(e).__name__}"
        if hit:
            return hit[1]  # stale, but better than nothing
        raise UpstreamError(type(e).__name__) from e

    seconds = ttl(data) if callable(ttl) else ttl
    with _lock:
        if len(_cache) >= MAX_ENTRIES:  # drop the entries closest to expiring
            for k in sorted(_cache, key=lambda k: _cache[k][0])[:MAX_ENTRIES // 4]:
                del _cache[k]
        _cache[key] = (time.time() + seconds, data)
    status["last_ok"] = f"{_now():%Y-%m-%dT%H:%M:%SZ}"
    return data


def parse_time(s):
    """ESPN timestamps look like 2026-12-26T12:30Z."""
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


# ---------- how long to keep things ----------

def _events_ttl(events):
    """Live or about to kick off: 20 seconds. Later today: 5 minutes. Done: 1 hour."""
    soon = _now() + timedelta(minutes=15)
    pre = False
    for e in events:
        state = (((e.get("status") or {}).get("type")) or {}).get("state")
        if state == "in":
            return 20
        if state == "pre":
            pre = True
            ko = parse_time(e.get("date"))
            if ko and ko <= soon:
                return 20
    return 300 if pre else 3600


def _scoreboard_ttl(data):
    return _events_ttl(data.get("events") or [])


def _summary_ttl(data):
    comp = (((data.get("header") or {}).get("competitions")) or [{}])[0]
    return _events_ttl([{"status": comp.get("status"), "date": comp.get("date")}])


# ---------- the calls ----------

def scoreboard(day):
    """All Premier League matches on one date, with live scores."""
    return _get(f"{SITE}/scoreboard", {"dates": day.strftime("%Y%m%d"), "limit": 50},
                _scoreboard_ttl)


def summary(event_id):
    """One match: header, lineups, team stats and key events."""
    return _get(f"{SITE}/summary", {"event": str(event_id)}, _summary_ttl)


def standings():
    return _get(STANDINGS, None, 60)


def team_roster(team_id):
    """A club's squad page. PRE-MATCH only reads the manager from it, so it's
    kept for 12 hours and given a short timeout."""
    return _get(f"{SITE}/teams/{team_id}/roster", None, 12 * 3600, timeout=5)


def _calendar_day(entry):
    raw = entry.get("startDate") if isinstance(entry, dict) else entry
    t = parse_time(raw)
    # Entries mark midnight in a US or UK time zone. Shift to midday before
    # taking the date so the zone doesn't matter.
    return (t + timedelta(hours=12)).date() if t else None


def _days_near_today():
    today = _now().date()
    span = f"{today - timedelta(days=28):%Y%m%d}-{today + timedelta(days=28):%Y%m%d}"
    data = _get(f"{SITE}/scoreboard", {"dates": span, "limit": 200}, 3600)
    times = (parse_time(e.get("date")) for e in data.get("events") or [])
    return sorted({t.date() for t in times if t})


def match_days():
    """(sorted dates with Premier League matches this season, label like '2026-27')."""
    data = _get(f"{SITE}/scoreboard", None, 6 * 3600)
    league = (data.get("leagues") or [{}])[0]
    days = sorted({d for d in map(_calendar_day, league.get("calendar") or []) if d})
    if not days:
        days = _days_near_today()
    year = (league.get("season") or {}).get("year")
    label = f"{year}-{(year + 1) % 100:02d}" if isinstance(year, int) else None
    return days, label
