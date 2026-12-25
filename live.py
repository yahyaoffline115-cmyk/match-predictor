"""football-data.org (v4) client for fixtures, scores, the table and crests.

The free plan allows 10 requests a minute and its scores are delayed. Every
response is cached in memory, so the API is called at most once per cache
window however many people load the site, and if football-data.org is down
or rate-limits us we keep serving the last good copy.

Set the key in the environment (on Render: Environment > Add variable):
    FOOTBALL_DATA_API_KEY=your-key
"""
import os
import threading
import time

import requests

BASE = "https://api.football-data.org/v4"
COMPETITION = "PL"


class NotConfigured(RuntimeError):
    """No API key is set."""


class UpstreamError(RuntimeError):
    """football-data.org failed and there is no cached copy to fall back on."""


_cache = {}
_lock = threading.Lock()


def api_key():
    return os.environ.get("FOOTBALL_DATA_API_KEY", "").strip()


def configured():
    return bool(api_key())


def clear_cache():
    with _lock:
        _cache.clear()


def _get(path, params=None, ttl=300):
    key = (path, tuple(sorted((params or {}).items())))
    now = time.time()
    with _lock:
        hit = _cache.get(key)
    if hit and hit[0] > now:
        return hit[1]

    if not configured():
        raise NotConfigured(
            "Live data isn't set up yet: add FOOTBALL_DATA_API_KEY on the server.")

    try:
        r = requests.get(f"{BASE}{path}", params=params, timeout=10,
                         headers={"X-Auth-Token": api_key()})
        if r.status_code != 200:
            raise UpstreamError(f"football-data.org returned HTTP {r.status_code}")
        data = r.json()
    except (requests.RequestException, UpstreamError, ValueError) as e:
        if hit:  # stale, but better than nothing
            return hit[1]
        raise UpstreamError(str(e)) from e

    with _lock:
        _cache[key] = (now + ttl, data)
    return data


def competition():
    return _get(f"/competitions/{COMPETITION}", ttl=3600)


def current_matchday():
    return (competition().get("currentSeason") or {}).get("currentMatchday")


def matches(matchday):
    data = _get(f"/competitions/{COMPETITION}/matches",
                {"matchday": matchday}, ttl=60)
    return data.get("matches", [])


def standings():
    data = _get(f"/competitions/{COMPETITION}/standings", ttl=600)
    for table in data.get("standings", []):
        if table.get("type") == "TOTAL":
            return table.get("table", [])
    return []
