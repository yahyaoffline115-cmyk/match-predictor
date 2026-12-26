# PRE-MATCH

Premier League fixtures, live scores, lineups and the table, with outcome
probabilities from a calibrated random forest trained on 10+ seasons of results.

- **Back end:** FastAPI (`api.py`) on Render
- **Front end:** React + Vite (`frontend/`) on Vercel
- **Live data:** ESPN's public site API (fixtures, live scores, lineups, team stats, key events, table, crests). No key needed.
- **Backup photos:** API-Football (optional, free key) and Wikidata with Wikimedia Commons, for players and managers ESPN has no photo of. Commons photos are openly licensed and credited in the app.
- **Model data:** [football-data.co.uk](https://www.football-data.co.uk) results, including shots on target

## Design

A single page in full Y2K style: a holographic pastel background, frosted-glass
panels, glossy gel buttons, chrome scores, iridescent title bars and neon CRT
screens. A night mode switches to deep-space indigo with neon glows and
remembers the choice.
Every colour is a CSS variable, so a theme is one block of values. Fonts
(Michroma, Chakra Petch, Silkscreen) are self-hosted with @fontsource.

- **Featured match:** the live game, or else the next kick-off, with scorers and the forecast
- **Matches:** a strip of the season's match days; each day lists kick-offs, live clocks, scores and forecast bars, and finished games show whether the model called it
- **Match centre:** open any match (or share its `#match-<id>` link) for the forecast and the numbers behind it, form going in, past meetings, lineups on a pitch with player photos, goals, cards, subs and ratings, each side's manager, team stats and a timeline. Live matches refresh every 30 seconds.
- **Player ratings:** PRE-MATCH's own 3–10 ratings, worked out in `feed.rate()` from ESPN's match stats (goals, assists, shots, saves, cards, fouls, goals conceded) and the result. They're a simple open formula, not official ratings.
- **Table:** live standings with European and relegation zones, recent form and a marker on teams playing now
- **Model:** how it works, headline accuracy, and an "any matchup" predictor

## The math

All in `mathlab.py`, written by hand with NumPy:

- **Goals model (Dixon & Coles, 1997):** each side's goals are Poisson, with `log(rate) = base + home + attack(team) − defence(opponent)`. It's fitted by iteratively reweighted least squares, where each step solves the normal equations `(XᵀWX + λR)β = XᵀWz`, with time-decay weights, a ridge term and a grid-searched correction for low scores. It only uses results from before kick-off. It gives every match a **predicted score** (the likeliest score for the result the main model picks), expected goals, both-teams-to-score, over 2.5 goals, clean sheets and the chance of every exact score.
- **Season projections:** the table's PROJECTED view plays the rest of the season 10,000 times. The games left are every home-and-away pairing not played yet (20 × 19 = 380 in a season). Each simulated season draws every team's strength from the fit's uncertainty, a multivariate normal with covariance `(XᵀWX + λR)⁻¹` sampled through its Cholesky factor, then draws each game's goals from Poisson. Teams are ranked on points, goal difference, then goals scored. That gives each team's average final points, its title, top 4 and relegation chances, and how often it finishes in each place. On 26 December 2024 it gave Liverpool a 68% title chance and had Southampton, Ipswich and Leicester as the three likeliest to go down, which is how 2024-25 ended.

Endpoints: `GET /projections` (add `?date=2024-12-27` to see them as they stood on any day), `predicted` on every fixture and in `/predict`, and `goals` in `GET /match/{id}`.

## How it fits together

| Piece | What it does |
|---|---|
| `espn.py` | ESPN client. Caches every response (20 seconds while a match is live, longer otherwise) and serves the last good copy if ESPN fails. The feed is unofficial, so it can change without notice. |
| `feed.py` | Turns ESPN's payloads into PRE-MATCH's shapes: fixtures, the table, lineups laid out by formation, team stats and the timeline. |
| `apifootball.py` | Optional photos for every squad player and each manager from API-Football. Switches on with `API_FOOTBALL_KEY`; squads are fetched only when a match centre needs them, kept a day, and capped at 90 requests a day to fit the free plan. |
| `photos.py` | Backup photos: Wikidata says who plays for and manages each club, Wikimedia Commons has the openly licensed photos. Loaded in the background, and a photo is only used once its author and licence are known. |
| `history.py` | Recent form and head-to-head from our own results database, the same games the model learns from. |
| `fetch.py` | Downloads results from football-data.co.uk into `matches.db`. Safe to re-run: it only adds matches it doesn't have. |
| `api.py` | On start-up and every 6 hours it re-fetches the current seasons, so forecasts use each team's latest form. |
| `teams.py` | Maps live-feed names ("Manchester United") to the dataset's names ("Man United"). |
| `predict.py` | Builds the 14 features from each team's history before kick-off and runs the model. `explain()` returns the same inputs as readable numbers for the match centre. |

### Endpoints

- `GET /fixtures?date=2026-12-26`: that day's matches with status, live clock, score, scorers, crests and the model's forecast, plus the season's match days. A date without matches moves on to the next match day; finished matches show the pre-match forecast.
- `GET /match/{id}`: the match centre: forecast and model inputs, form, head-to-head, lineups, team stats, timeline, venue and referee
- `GET /standings`: the live table with zones and form
- `GET /predict?home=Arsenal&away=Chelsea`: any matchup "if they met today"
- `GET /teams`, `GET /matches`, `GET /health`

## Setup

### Render (back end)

Deploy from `main`. The start command stays `uvicorn api:app --host 0.0.0.0 --port $PORT`,
and no API key is needed. If ESPN is unreachable, the live endpoints return a
clear 502 (or the last good copy) and the predictor keeps working.

Optional variables: `REFRESH_HOURS` (default 6), `REFRESH_ON_START=0` to turn the refresh off, and
`API_FOOTBALL_KEY` (free at dashboard.api-football.com) for photos of every squad player and each manager.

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
python -m pytest              # tests use sample ESPN-shaped data, no network needed
python dev_server.py          # API on :8000 with sample fixtures, lineups and table
cd frontend && npm install
VITE_API_URL=http://127.0.0.1:8000 npm run dev
```

GitHub Actions runs the tests, the frontend lint and the build on every pull request.

Model results and the calibration study are in [RESULTS.md](RESULTS.md).
