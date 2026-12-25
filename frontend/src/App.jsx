import { useState, useEffect, useCallback, useRef } from 'react'
import './App.css'

const API = import.meta.env.VITE_API_URL || 'https://match-predictor-on9s.onrender.com'

const LIVE = ['IN_PLAY', 'PAUSED', 'LIVE']
const OUTCOME_LABEL = { H: 'Home win', D: 'Draw', A: 'Away win' }

async function getJSON(path) {
  const r = await fetch(`${API}${path}`)
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(body.detail || `Request failed (${r.status})`)
  return body
}

// Render's free tier sleeps; the first request can take ~30-60s.
function useSlowFlag(loading) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!loading) return
    const t = setTimeout(() => setSlow(true), 5000)
    return () => { clearTimeout(t); setSlow(false) }
  }, [loading])
  return loading && slow
}

export default function App() {
  const [tab, setTab] = useState('matches')

  return (
    <main>
      <header className="top">
        <div>
          <h1>PRE-MATCH</h1>
          <p className="sub">Premier League fixtures, the live table, and what the model expects</p>
        </div>
        <nav className="tabs">
          {[['matches', 'Matches'], ['table', 'Table'], ['predict', 'Predict']].map(([id, label]) => (
            <button key={id} className={tab === id ? 'tab on' : 'tab'} onClick={() => setTab(id)}>
              {label}
            </button>
          ))}
        </nav>
      </header>

      {tab === 'matches' && <Matchweek />}
      {tab === 'table' && <Standings />}
      {tab === 'predict' && <Predictor />}

      <footer>
        Fixtures, scores and table from football-data.org (free-plan scores can lag a few minutes).
        Forecasts come from a calibrated random forest trained on 10+ seasons of results from
        football-data.co.uk. A data project, not betting advice.
      </footer>
    </main>
  )
}

/* ---------- Matches ---------- */

function Matchweek() {
  const [matchday, setMatchday] = useState(null) // null = current
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const slow = useSlowFlag(loading)
  const timer = useRef(null)

  const load = useCallback(async (md, quiet = false) => {
    try {
      const d = await getJSON(md ? `/fixtures?matchday=${md}` : '/fixtures')
      setData(d)
      setError(null)
    } catch (e) {
      if (!quiet) setError(e.message)
    } finally {
      if (!quiet) setLoading(false)
    }
  }, [])

  useEffect(() => { load(matchday) }, [matchday, load])

  function go(md) {
    setLoading(true)
    setMatchday(md)
  }

  // While anything is live, refresh the scores every minute.
  useEffect(() => {
    clearInterval(timer.current)
    if (data?.fixtures?.some(f => LIVE.includes(f.status))) {
      timer.current = setInterval(() => load(matchday, true), 60000)
    }
    return () => clearInterval(timer.current)
  }, [data, matchday, load])

  const md = data?.matchday
  const current = data?.current_matchday

  return (
    <section>
      <div className="mdbar">
        <button className="ghost" disabled={!md || md <= 1 || loading} onClick={() => go(md - 1)} aria-label="Previous matchweek">←</button>
        <div className="mdlabel">
          {md ? `Matchweek ${md}` : 'Matchweek'}
          {md && current && md !== current && (
            <button className="link" onClick={() => go(null)}>back to current</button>
          )}
        </div>
        <button className="ghost" disabled={!md || md >= 38 || loading} onClick={() => go(md + 1)} aria-label="Next matchweek">→</button>
      </div>

      {loading && <p className="muted">{slow ? 'Waking up the server, this can take up to a minute…' : 'Loading fixtures…'}</p>}
      {error && !loading && <p className="error">{error}</p>}

      {!loading && !error && data && (
        <div className="fixtures">
          {groupByDay(data.fixtures).map(([day, list]) => (
            <div key={day}>
              <h3 className="day">{day}</h3>
              {list.map(f => <FixtureCard key={f.id} f={f} />)}
            </div>
          ))}
          {data.fixtures.length === 0 && <p className="muted">No fixtures for this matchweek.</p>}
        </div>
      )}
    </section>
  )
}

function groupByDay(fixtures) {
  const groups = new Map()
  for (const f of [...fixtures].sort((a, b) => a.kickoff.localeCompare(b.kickoff))) {
    const day = new Date(f.kickoff).toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' })
    if (!groups.has(day)) groups.set(day, [])
    groups.get(day).push(f)
  }
  return [...groups.entries()]
}

function actualOutcome(score) {
  if (score.home == null || score.away == null) return null
  return score.home > score.away ? 'H' : score.home < score.away ? 'A' : 'D'
}

function FixtureCard({ f }) {
  const live = LIVE.includes(f.status)
  const finished = f.status === 'FINISHED'
  const hasScore = (live || finished) && f.score.home != null
  const time = new Date(f.kickoff).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  const result = finished ? actualOutcome(f.score) : null

  let middle
  if (hasScore) middle = <span className="score">{f.score.home} – {f.score.away}</span>
  else if (f.status === 'POSTPONED') middle = <span className="chip">Postponed</span>
  else middle = <span className="kick">{time}</span>

  return (
    <article className={live ? 'card live' : 'card'}>
      <div className="line">
        <TeamCell team={f.home} />
        <div className="mid">
          {middle}
          {live && <span className="chip red">LIVE</span>}
          {finished && <span className="chip">FT</span>}
        </div>
        <TeamCell team={f.away} right />
      </div>

      {f.forecast ? (
        <div className="forecast">
          <div className="stack" role="img"
            aria-label={`Home ${pct(f.forecast.home_win)}, draw ${pct(f.forecast.draw)}, away ${pct(f.forecast.away_win)}`}>
            <span className="seg h" style={{ width: `${f.forecast.home_win * 100}%` }} />
            <span className="seg d" style={{ width: `${f.forecast.draw * 100}%` }} />
            <span className="seg a" style={{ width: `${f.forecast.away_win * 100}%` }} />
          </div>
          <div className="legend">
            <span>{pct(f.forecast.home_win)}</span>
            <span className="fc-label">
              {finished || live ? 'Pre-match forecast' : 'Forecast'}: {OUTCOME_LABEL[f.most_likely]}
              {result && (result === f.most_likely
                ? <b className="hit"> ✓</b>
                : <b className="miss"> ✗</b>)}
            </span>
            <span>{pct(f.forecast.away_win)}</span>
          </div>
          <div className="drawline">Draw {pct(f.forecast.draw)}</div>
        </div>
      ) : (
        <p className="note">{f.note || 'No forecast for this match'}</p>
      )}
    </article>
  )
}

function TeamCell({ team, right }) {
  return (
    <div className={right ? 'team right' : 'team'}>
      {team.crest && <img src={team.crest} alt="" width="28" height="28" loading="lazy" />}
      <span>{team.display_name || team.short_name || team.name}</span>
    </div>
  )
}

const pct = v => `${Math.round(v * 100)}%`

/* ---------- Table ---------- */

function Standings() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const slow = useSlowFlag(loading)

  useEffect(() => {
    getJSON('/standings')
      .then(d => setRows(d.table))
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p className="muted">{slow ? 'Waking up the server, this can take up to a minute…' : 'Loading the table…'}</p>
  if (error) return <p className="error">{error}</p>

  return (
    <div className="tablewrap">
      <table className="standings">
        <thead>
          <tr><th>#</th><th className="l">Club</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GD</th><th>Pts</th></tr>
        </thead>
        <tbody>
          {rows.map(r => (
            <tr key={r.position}>
              <td className="muted">{r.position}</td>
              <td className="l">
                <span className="club">
                  {r.team.crest && <img src={r.team.crest} alt="" width="20" height="20" loading="lazy" />}
                  {r.team.display_name || r.team.short_name || r.team.name}
                </span>
              </td>
              <td>{r.played}</td><td>{r.won}</td><td>{r.draw}</td><td>{r.lost}</td>
              <td>{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
              <td className="pts">{r.points}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/* ---------- Custom matchup ---------- */

function Predictor() {
  const [teams, setTeams] = useState([])
  const [home, setHome] = useState('')
  const [away, setAway] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getJSON('/teams')
      .then(d => setTeams(d.teams))
      .catch(() => setError('Could not load teams'))
  }, [])

  async function predict() {
    if (!home || !away || home === away) return
    setLoading(true)
    setError(null)
    try {
      setResult(await getJSON(`/predict?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}`))
    } catch (e) {
      setError(e.message)
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="predictor">
      <p className="muted">Pick any two clubs to see what the model expects if they met today.</p>
      <div className="picker">
        <select value={home} onChange={e => setHome(e.target.value)}>
          <option value="">Home team</option>
          {teams.map(t => <option key={t} value={t}>{t}</option>)}
        </select>
        <span className="v">v</span>
        <select value={away} onChange={e => setAway(e.target.value)}>
          <option value="">Away team</option>
          {teams.map(t => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>

      <button className="primary" onClick={predict} disabled={!home || !away || home === away || loading}>
        {loading ? 'Predicting…' : 'Predict'}
      </button>

      {error && <p className="error">{error}</p>}

      {result && (
        <div className="result">
          <Bar label={result.home_team} value={result.probabilities.home_win} cls="h" />
          <Bar label="Draw" value={result.probabilities.draw} cls="d" />
          <Bar label={result.away_team} value={result.probabilities.away_win} cls="a" />
        </div>
      )}
    </section>
  )
}

function Bar({ label, value, cls }) {
  return (
    <div className="row">
      <span className="label">{label}</span>
      <div className="track">
        <div className={`fill ${cls}`} style={{ width: `${value * 100}%` }} />
      </div>
      <span className="pct">{(value * 100).toFixed(0)}%</span>
    </div>
  )
}
