"""Run the API locally with sample live data, so the frontend can be worked
on without a football-data.org key:

    python dev_server.py            # http://127.0.0.1:8000
    cd frontend && VITE_API_URL=http://127.0.0.1:8000 npm run dev

Fixtures and the table come from tests/fixtures/*.json (hand-written
samples, not real results); forecasts are real model output.
"""
import json
import os
from pathlib import Path

os.environ.setdefault("REFRESH_ON_START", "0")

import uvicorn  # noqa: E402

import api  # noqa: E402
import live  # noqa: E402

SAMPLES = Path(__file__).parent / "tests" / "fixtures"


def sample(name):
    return json.loads((SAMPLES / name).read_text())


live.current_matchday = lambda: 20
live.matches = lambda md: sample("matches.json")["matches"]
live.standings = lambda: sample("standings.json")["standings"][0]["table"]
live.configured = lambda: True

if __name__ == "__main__":
    uvicorn.run(api.app, host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
