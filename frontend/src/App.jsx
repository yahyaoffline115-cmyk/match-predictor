import { useState, useEffect } from 'react'
import './App.css'

const API = 'https://match-predictor-on9s.onrender.com'

export default function App() {
  const [teams, setTeams] = useState([])
  const [home, setHome] = useState('')
  const [away, setAway] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch(`${API}/teams`)
      .then(r => r.json())
      .then(d => setTeams(d.teams))
      .catch(() => setError('Could not load teams'))
  }, [])

  async function predict() {
    if (!home || !away || home === away) return
    setLoading(true)
    setError(null)
    try {
      const r = await fetch(`${API}/predict?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}`)
      if (!r.ok) throw new Error('Prediction failed')
      setResult(await r.json())
    } catch (e) {
      setError(e.message)
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main>
      <h1>Match Predictor</h1>
      <p className="sub">Premier League outcome probabilities</p>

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

      <button onClick={predict} disabled={!home || !away || home === away || loading}>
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
    </main>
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