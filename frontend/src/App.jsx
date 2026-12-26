import { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import './App.css'

const API = import.meta.env.VITE_API_URL || 'https://match-predictor-on9s.onrender.com'

const LIVE = ['IN_PLAY', 'PAUSED', 'LIVE']
const UPCOMING = ['SCHEDULED', 'TIMED']
const FILTERS = [
  ['all', 'ALL'],
  ['live', 'LIVE'],
  ['next', 'UPCOMING'],
  ['ft', 'RESULTS'],
]

async function getJSON(path) {
  const r = await fetch(`${API}${path}`)
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${r.status})`)
  return body
}

// Render's free tier sleeps; the first request can take 30-60 seconds.
function useSlowFlag(loading) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!loading) return
    const t = setTimeout(() => setSlow(true), 5000)
    return () => { clearTimeout(t); setSlow(false) }
  }, [loading])
  return loading && slow
}

const pct = v => Math.round(v * 100)
const isLive = f => LIVE.includes(f.status)
const kind = f => (isLive(f) ? 'live' : f.status === 'FINISHED' ? 'ft' : UPCOMING.includes(f.status) ? 'next' : 'other')
const teamName = t => t.display_name || t.short_name || t.name

function outcome(score) {
  if (score.home == null || score.away == null) return null
  return score.home > score.away ? 'H' : score.home < score.away ? 'A' : 'D'
}

function kickoffParts(iso) {
  const d = new Date(iso)
  return {
    day: d.toLocaleDateString([], { weekday: 'short' }).toUpperCase(),
    date: d.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase(),
    time: d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }),
  }
}

// Live first, then the next kick-off, then the latest result.
function pickFeatured(fixtures) {
  const byTime = [...fixtures].sort((a, b) => a.kickoff.localeCompare(b.kickoff))
  return byTime.find(isLive)
    || byTime.find(f => UPCOMING.includes(f.status) && f.forecast)
    || byTime.filter(f => f.status === 'FINISHED').pop()
    || byTime[0]
}

/* ---------- shared bits ---------- */

function Orb({ team, size = 30 }) {
  return (
    <span className="orb" style={{ width: size, height: size }} aria-hidden="true">
      {team.crest
        ? <img src={team.crest} alt="" loading="lazy" />
        : <span className="orb-tla" style={{ fontSize: size * 0.3 }}>{team.tla || teamName(team).slice(0, 3)}</span>}
    </span>
  )
}

function Section({ id, label, title, aside, children, className = '' }) {
  return (
    <section id={id} className={`panel ${className}`} aria-labelledby={`${id}-title`}>
      <div className="panel-head">
        <div>
          <div className="px-label">{label}</div>
          <h2 id={`${id}-title`}>{title}</h2>
        </div>
        {aside}
      </div>
      {children}
    </section>
  )
}

function Logo() {
  return (
    <svg width="32" height="32" viewBox="0 0 34 34" aria-hidden="true">
      <circle cx="17" cy="17" r="15" fill="#DCE5F3" stroke="var(--accent)" strokeWidth="2" />
      <ellipse cx="17" cy="9" rx="9" ry="4.5" fill="#FFFFFF" opacity="0.85" />
      <path d="M17 8.5l2.1 6.4H26l-5.5 4 2.1 6.4L17 21.3l-5.6 4 2.1-6.4-5.5-4h6.9z" fill="var(--accent)" />
    </svg>
  )
}

/* ---------- app ---------- */

export default function App() {
  const [matchday, setMatchday] = useState(null) // null = current
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const slow = useSlowFlag(loading)
  const timer = useRef(null)

  const load = useCallback(async (md, quiet = false) => {
    try {
      setData(await getJSON(md ? `/fixtures?matchday=${md}` : '/fixtures'))
      setError(null)
    } catch (e) {
      if (!quiet) setError(e.message)
    } finally {
      if (!quiet) setLoading(false)
    }
  }, [])

  useEffect(() => { load(matchday) }, [matchday, load])

  // While anything is live, refresh the scores every minute.
  useEffect(() => {
    clearInterval(timer.current)
    if (data?.fixtures?.some(isLive)) {
      timer.current = setInterval(() => load(matchday, true), 60000)
    }
    return () => clearInterval(timer.current)
  }, [data, matchday, load])

  function go(md) {
    setLoading(true)
    setMatchday(md)
  }

  const fixtures = useMemo(() => data?.fixtures ?? [], [data])
  const featured = useMemo(() => pickFeatured(fixtures), [fixtures])
  const feed = error ? 'OFFLINE' : loading ? 'CONNECTING' : 'LIVE FEED'

  return (
    <div className="page" id="top">
      <div className="wrap">
        <header className="topbar">
          <a href="#top" className="brand">
            <Logo />
            <span className="wordmark">PRE-MATCH</span>
          </a>
          <nav aria-label="Sections" className="pills">
            <a href="#matches" className="pill on gel">MATCHES</a>
            <a href="#table" className="pill">TABLE</a>
            <a href="#model" className="pill">MODEL</a>
          </nav>
          <span className={`feed ${error ? 'off' : ''}`}>{feed}</span>
        </header>

        {loading && !data && (
          <p className="status-msg">{slow ? 'Waking up the server. This can take up to a minute…' : 'Loading fixtures…'}</p>
        )}
        {error && <p className="status-msg err">{error}</p>}

        {featured && <Featured f={featured} matchday={data.matchday} />}

        <Matches
          data={data}
          fixtures={fixtures}
          loading={loading}
          onPrev={() => go(data.matchday - 1)}
          onNext={() => go(data.matchday + 1)}
          onCurrent={() => go(null)}
        />

        <Standings />

        <Model />

        <footer className="foot">
          <span><span className="px">PRE-MATCH</span> · Built by Yahya Ali · Python, FastAPI, scikit-learn, React · Data from football-data.org and football-data.co.uk</span>
          <span>A machine-learning project for football analysis. It does not offer or promote betting.</span>
        </footer>
      </div>
    </div>
  )
}

/* ---------- featured match ---------- */

function Featured({ f, matchday }) {
  const live = isLive(f)
  const finished = f.status === 'FINISHED'
  const k = kickoffParts(f.kickoff)
  const result = finished ? outcome(f.score) : null
  const hasScore = (live || finished) && f.score.home != null

  return (
    <section className="window" aria-labelledby="hero-title">
      <div className="titlebar bar">
        <span className="px">PRE-MATCH // FEATURED MATCH</span>
        <span className="dots" aria-hidden="true"><i /><i /><i /></span>
      </div>
      <div className="screen scr">
        <div className="hero-top">
          <h1 id="hero-title">MATCHWEEK {matchday} · {k.date} · PREMIER LEAGUE</h1>
          {live && <span className="live-chip gel"><span className="pulse" />LIVE</span>}
          {finished && <span className="state-chip">FULL TIME</span>}
          {!live && !finished && <span className="state-chip">KICK-OFF {k.time}</span>}
        </div>

        <div className="hero-teams">
          <div className="hero-team">
            <Orb team={f.home} size={88} />
            <div className="hero-name">{teamName(f.home)}</div>
          </div>
          <div className="hero-mid">
            <div className="chrome hero-score">{hasScore ? `${f.score.home}–${f.score.away}` : 'VS'}</div>
            <div className="hero-sub">{hasScore ? (live ? 'IN PLAY' : 'FINAL SCORE') : k.time}</div>
          </div>
          <div className="hero-team right">
            <div className="hero-name">{teamName(f.away)}</div>
            <Orb team={f.away} size={88} />
          </div>
        </div>

        {f.forecast ? (
          <div className="hero-fc">
            <div className="hero-fc-label">
              {finished || live ? 'PRE-MATCH FORECAST' : 'FORECAST'}
              {result && (result === f.most_likely
                ? <span className="hit"> · MODEL CALLED IT ✓</span>
                : <span className="miss"> · MODEL MISSED ✗</span>)}
            </div>
            <div className="hero-bar" role="img"
              aria-label={`${teamName(f.home)} win ${pct(f.forecast.home_win)} percent, draw ${pct(f.forecast.draw)} percent, ${teamName(f.away)} win ${pct(f.forecast.away_win)} percent`}>
              <span className="gel" style={{ flex: f.forecast.home_win, backgroundColor: 'var(--home)' }} />
              <span className="gel" style={{ flex: f.forecast.draw, backgroundColor: '#C9D2E0' }} />
              <span className="gel" style={{ flex: f.forecast.away_win, backgroundColor: 'var(--away)' }} />
            </div>
            <div className="hero-fc-nums">
              <span><b>{pct(f.forecast.home_win)}%</b> {teamName(f.home)}</span>
              <span><b>{pct(f.forecast.draw)}%</b> Draw</span>
              <span><b>{pct(f.forecast.away_win)}%</b> {teamName(f.away)}</span>
            </div>
          </div>
        ) : (
          <p className="hero-note">{f.note || 'No forecast for this match'}</p>
        )}
      </div>
    </section>
  )
}

/* ---------- matches ---------- */

function Matches({ data, fixtures, loading, onPrev, onNext, onCurrent }) {
  const [filter, setFilter] = useState('all')
  const md = data?.matchday
  const current = data?.current_matchday
  const rows = [...fixtures]
    .sort((a, b) => a.kickoff.localeCompare(b.kickoff))
    .filter(f => filter === 'all' || kind(f) === filter)

  const aside = (
    <div className="head-tools">
      <div className="md-nav">
        <button className="round" onClick={onPrev} disabled={!md || md <= 1 || loading} aria-label="Previous matchweek">‹</button>
        <button className="round" onClick={onNext} disabled={!md || md >= 38 || loading} aria-label="Next matchweek">›</button>
        {md && current && md !== current && <button className="link" onClick={onCurrent}>Back to current</button>}
      </div>
      <div role="group" aria-label="Filter matches" className="pills small">
        {FILTERS.map(([id, label]) => (
          <button key={id} className={filter === id ? 'pill on gel' : 'pill'} aria-pressed={filter === id} onClick={() => setFilter(id)}>
            {label}
          </button>
        ))}
      </div>
    </div>
  )

  return (
    <Section id="matches" label={md ? `MATCHWEEK ${md}` : 'MATCHWEEK'} title="Matches" aside={aside}>
      <div className="mhead" aria-hidden="true">
        <span /><span className="r">HOME</span><span /><span>AWAY</span>
        <span className="mhead-fc"><span>HOME WIN</span><span className="c">DRAW</span><span className="r">AWAY WIN</span></span>
      </div>
      <ul className="mlist">
        {rows.map(f => <MatchRow key={f.id} f={f} />)}
      </ul>
      {!loading && data && rows.length === 0 && <p className="empty">No matches here.</p>}
    </Section>
  )
}

function MatchRow({ f }) {
  const k = kickoffParts(f.kickoff)
  const live = isLive(f)
  const finished = f.status === 'FINISHED'
  const hasScore = (live || finished) && f.score.home != null
  const result = finished ? outcome(f.score) : null

  let status
  if (live) status = <span className="st live"><span className="pulse" />LIVE</span>
  else if (finished) status = <span className="st">FT</span>
  else if (f.status === 'POSTPONED') status = <span className="st">PPD</span>
  else status = <span className="st">{k.day}{' '}<br />{k.time}</span>

  return (
    <li className={`mrow ${live ? 'is-live' : ''}`}>
      <div className="m-status">{status}</div>
      <div className="m-team home"><span className="nm">{teamName(f.home)}</span><Orb team={f.home} /></div>
      <div className="m-score">
        {hasScore
          ? <span className={`score ${live ? 'live' : ''}`}>{f.score.home}–{f.score.away}</span>
          : <span className="vs">VS</span>}
      </div>
      <div className="m-team away"><Orb team={f.away} /><span className="nm">{teamName(f.away)}</span></div>
      {f.forecast ? (
        <div className="m-fc" role="img"
          aria-label={`Forecast: home win ${pct(f.forecast.home_win)}%, draw ${pct(f.forecast.draw)}%, away win ${pct(f.forecast.away_win)}%`}>
          <div className="m-fc-nums">
            <span className="h">{pct(f.forecast.home_win)}%</span>
            <span className="c">{pct(f.forecast.draw)}%</span>
            <span className="a">{pct(f.forecast.away_win)}%</span>
          </div>
          <div className="m-fc-bar">
            <span className="gel h" style={{ flex: f.forecast.home_win }} />
            <span className="d" style={{ flex: f.forecast.draw }} />
            <span className="gel a" style={{ flex: f.forecast.away_win }} />
          </div>
          {result && (
            <div className={result === f.most_likely ? 'call hit' : 'call miss'}>
              {result === f.most_likely ? 'Model called it ✓' : 'Model missed ✗'}
            </div>
          )}
        </div>
      ) : (
        <div className="m-fc none">{f.note || 'No forecast'}</div>
      )}
    </li>
  )
}

/* ---------- standings ---------- */

function Standings() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    getJSON('/standings').then(d => setRows(d.table)).catch(e => setError(e.message))
  }, [])

  const played = rows?.length ? Math.max(...rows.map(r => r.played)) : null
  const showForm = rows?.some(r => r.form)

  return (
    <Section id="table" label="STANDINGS" title="Premier League table"
      aside={played ? <span className="muted">After {played} matches</span> : null}>
      {error && <p className="status-msg err">{error}</p>}
      {!rows && !error && <p className="muted">Loading the table…</p>}
      {rows && (
        <>
          <div className="tscroll">
            <table className="t">
              <thead>
                <tr>
                  <th className="l">POS</th><th className="l">CLUB</th>
                  <th>P</th><th className="hide-sm">W</th><th className="hide-sm">D</th><th className="hide-sm">L</th><th>GD</th><th>PTS</th>
                  {showForm && <th className="hide-sm">FORM</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map(r => {
                  const zone = r.position <= 4 ? 'ucl' : r.position > rows.length - 3 ? 'rel' : ''
                  return (
                    <tr key={r.position}>
                      <td className="l"><span className="pos"><span className={`zone ${zone}`} />{r.position}</span></td>
                      <th scope="row" className="l club"><span className="club-in"><Orb team={r.team} size={26} />{teamName(r.team)}</span></th>
                      <td>{r.played}</td><td className="hide-sm">{r.won}</td><td className="hide-sm">{r.draw}</td><td className="hide-sm">{r.lost}</td>
                      <td>{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
                      <td><span className="pts">{r.points}</span></td>
                      {showForm && (
                        <td className="hide-sm"><span className="form">
                          {(r.form || '').split(',').filter(Boolean).map((x, i) => <span key={i} className={`f-${x}`}>{x}</span>)}
                        </span></td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <div className="legend">
            <span><span className="zone ucl" />Champions League</span>
            <span><span className="zone rel" />Relegation</span>
          </div>
        </>
      )}
    </Section>
  )
}

/* ---------- model + any matchup ---------- */

function Model() {
  return (
    <Section id="model" label="THE MODEL" title="How the forecasts work">
      <div className="model-grid">
        <div className="model-copy">
          <p>
            A random forest trained on 3,800 matches across 10 seasons. Its 14 rolling-window features are built
            in strict time order, so no future data leaks into training, and its probabilities are calibrated to
            match how often results really happen. This season's results are pulled in every few hours, so each
            forecast uses the latest form.
          </p>
          <div className="stats">
            <div className="stat scr"><div className="v cyan">52.7<small>%</small></div><div className="k">ACCURACY</div></div>
            <div className="stat scr"><div className="v">43.5<small>%</small></div><div className="k">NAIVE BASELINE</div></div>
            <div className="stat scr"><div className="v pink">+9.2</div><div className="k">PTS OVER BASELINE</div></div>
          </div>
          <div className="muted">3,800 matches · 10 seasons · 14 rolling features</div>
        </div>
        <Predictor />
      </div>
    </Section>
  )
}

function Predictor() {
  const [teams, setTeams] = useState([])
  const [home, setHome] = useState('')
  const [away, setAway] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getJSON('/teams').then(d => setTeams(d.teams)).catch(() => setError('Could not load teams'))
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
    <div className="predictor scr">
      <div className="pred-head">
        <h3>Any matchup</h3>
        <span className="pred-tag">IF THEY MET TODAY</span>
      </div>
      <div className="picker">
        <select value={home} onChange={e => setHome(e.target.value)} aria-label="Home team">
          <option value="">Home team</option>
          {teams.map(t => <option key={t} value={t}>{t}</option>)}
        </select>
        <span className="v">VS</span>
        <select value={away} onChange={e => setAway(e.target.value)} aria-label="Away team">
          <option value="">Away team</option>
          {teams.map(t => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>
      <button className="go gel" onClick={predict} disabled={!home || !away || home === away || loading}>
        {loading ? 'PREDICTING…' : 'PREDICT'}
      </button>
      {error && <p className="pred-err">{error}</p>}
      {result && (
        <div className="pred-out">
          <PredBar label={result.home_team} value={result.probabilities.home_win} color="var(--home)" />
          <PredBar label="Draw" value={result.probabilities.draw} color="#C9D2E0" />
          <PredBar label={result.away_team} value={result.probabilities.away_win} color="var(--away)" />
        </div>
      )}
    </div>
  )
}

function PredBar({ label, value, color }) {
  return (
    <div className="pbar">
      <span className="pl">{label}</span>
      <span className="pt"><span className="pf gel" style={{ width: `${value * 100}%`, backgroundColor: color }} /></span>
      <span className="pp">{pct(value)}%</span>
    </div>
  )
}
