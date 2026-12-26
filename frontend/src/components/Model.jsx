import { useEffect, useState } from 'react'
import { getJSON } from '../api'
import { Orb, Section } from './ui'
import { pct } from '../util'

export default function Model() {
  return (
    <Section id="model" label="THE MODEL" title="How the forecasts work">
      <div className="model-grid">
        <div className="model-copy">
          <p>
            A random forest trained on 3,800 matches across 10 seasons. Its 14 rolling-window features are built
            in strict time order, so no future data leaks into training, and its probabilities are calibrated to
            match how often results really happen. This season's results are pulled in every few hours, so each
            forecast uses the latest form. Open any match to see the numbers it looked at.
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
  const [crests, setCrests] = useState({})
  const [home, setHome] = useState('')
  const [away, setAway] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getJSON('/teams').then(d => { setTeams(d.teams); setCrests(d.crests || {}) }).catch(() => setError('Could not load teams'))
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
      <button type="button" className="go gel" onClick={predict} disabled={!home || !away || home === away || loading}>
        {loading ? 'PREDICTING…' : 'PREDICT'}
      </button>
      {error && <p className="pred-err">{error}</p>}
      {result && (
        <div className="pred-out">
          <PredBar label={result.home_team} crest={crests[result.home_team] ?? null} value={result.probabilities.home_win} color="var(--home)" />
          <PredBar label="Draw" value={result.probabilities.draw} color="var(--draw)" />
          <PredBar label={result.away_team} crest={crests[result.away_team] ?? null} value={result.probabilities.away_win} color="var(--away)" />
          {result.predicted && (
            <p className="pred-score">Predicted score <b>{result.home_team} {result.predicted.home}–{result.predicted.away} {result.away_team}</b></p>
          )}
        </div>
      )}
    </div>
  )
}

function PredBar({ label, value, color, crest }) {
  return (
    <div className="pbar">
      <span className="pl">{crest !== undefined && <Orb team={{ display_name: label, crest }} size={20} />}<span>{label}</span></span>
      <span className="pt"><span className="pf gel" style={{ width: `${value * 100}%`, backgroundColor: color }} /></span>
      <span className="pp">{pct(value)}%</span>
    </div>
  )
}
