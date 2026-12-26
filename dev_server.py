"""Run the API locally with sample live data, so the frontend can be worked on
without calling ESPN:

    python dev_server.py            # http://127.0.0.1:8000
    cd frontend && VITE_API_URL=http://127.0.0.1:8000 npm run dev

Fixtures, lineups, stats and the table come from tests/sample_feed.py
(hand-made samples, not real results), moved to today's date. Forecasts,
form and head-to-head are real output from the model and database.
"""
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("REFRESH_ON_START", "0")
sys.path.insert(0, str(Path(__file__).parent / "tests"))

import uvicorn  # noqa: E402

import api  # noqa: E402
import espn  # noqa: E402
import photos  # noqa: E402
import sample_feed as S  # noqa: E402

TODAY = date.today()

espn.match_days = lambda: (sorted({espn._calendar_day(c) for c in S.calendar(TODAY)}), "2026-27")
espn.scoreboard = lambda day: S.scoreboard(day)
espn.summary = lambda eid: S.summary(eid, TODAY)
espn.standings = S.standings
espn.team_roster = S.team_roster
photos.state["squads"] = photos.parse(S.WIKIDATA)
photos.credits = lambda files: {f: {"author": "Sample photographer", "licence": "CC BY-SA 4.0",
                                    "licence_url": None, "page": "https://commons.wikimedia.org"} for f in files}

if __name__ == "__main__":
    uvicorn.run(api.app, host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
