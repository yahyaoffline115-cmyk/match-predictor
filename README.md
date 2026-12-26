# PRE-MATCH

Premier League fixtures, scores and the table, with outcome probabilities
from a calibrated random forest trained on 10+ seasons of results.

- **Back end:** FastAPI (`api.py`) on Render
- **Front end:** React + Vite (`frontend/`) on Vercel
- **Live data:** [football-data.org](https://www.football-data.org) (fixtures, scores, table, crests)
- **Model data:** [football-data.co.uk](https://www.football-data.co.uk) results, including shots on target

## Design

A single page in a Y2K style: chrome Michroma headings, Chakra Petch text,
Silkscreen pixel labels, gel buttons and CRT-blue screens. Fonts are
self-hosted with @fontsource, so nothing loads from Google.

- **Featured match:** the live game, or else the next kick-off, with the score and forecast
- **Matches:** the matchweek with status, crests, scores and forecast bars, filterable by live, upcoming or results; finished games show whether the model called it
- **Table:** standings with Champions League and relegation zones and recent form
- **Model:** how it works, headline accuracy, and an "any matchup" predictor

## How it fits together

| Piece | What it does |
|---|---|
| `live.py` | football-data.org client. Caches every response, so the free plan's 10 requests a minute is never a problem, and serves the last good copy if the API fails. |
| `fetch.py` | Downloads results from football-data.co.uk into `matches.db`. Safe to re-run: it only adds matches it doesn't have. |
| `api.py` | On start-up and every 6 hours it re-fetches the current seasons, so forecasts use each team's latest form. |
| `teams.py` | Maps football-data.org names ("Manchester United FC") to the dataset's names ("Man United"). |
| `predict.py` | Builds the 14 features from each team's history before kick-off and runs the model. |

### Endpoints

- `GET /fixtures?matchday=20`: the matchweek's fixtures with status, score, crests and the model's forecast (defaults to the current matchweek; finished matches show the pre-match forecast)
- `GET /standings`: the league table
- `GET /predict?home=Arsenal&away=Chelsea`: any matchup "if they met today"
- `GET /teams`, `GET /matches`, `GET /health`

## Setup

### Render (back end)

1. Get a free key at https://www.football-data.org/client/register
2. Render dashboard → the service → **Environment** → add `FOOTBALL_DATA_API_KEY` = your key
3. Deploy. The start command stays `uvicorn api:app --host 0.0.0.0 --port $PORT`.

Without the key, `/fixtures` and `/standings` return a clear 503 and the rest of the API still works.

Optional variables: `REFRESH_HOURS` (default 6), `REFRESH_ON_START=0` to turn the refresh off.

### Vercel (front end)

Optional: set `VITE_API_URL` if the API moves. It defaults to the Render URL.

## Updating the model

The forecasts update automatically as new results come in. To retrain the
forest itself with the newest complete season:

```bash
pip install -r requirements.txt
python fetch.py          # all seasons
python features.py
python build_model.py    # fits on earlier seasons, calibrates on the latest complete one
```

Commit the new `matches.db` and `model.joblib`. Keep `scikit-learn` at the
version pinned in `requirements.txt`, the one the model was saved with.

## Developing locally

```bash
pip install -r requirements-dev.txt
python -m pytest              # tests use sample data, no API key needed
python dev_server.py          # API on :8000 with sample fixtures
cd frontend && npm install
VITE_API_URL=http://127.0.0.1:8000 npm run dev
```

Model results and the calibration study are in [RESULTS.md](RESULTS.md).
