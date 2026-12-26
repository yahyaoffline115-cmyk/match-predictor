import { useEffect, useState } from 'react'
import { getJSON } from '../api'
import { Orb, Section } from './ui'
import { shortDate } from '../util'

function Ratings({ data, crests }) {
  const max = Math.max(...data.teams.map(t => Math.abs(t.rating)), 0.01)
  return (
    <ol className="ratings">
      {data.teams.map(t => (
        <li key={t.team}>
          <span className="rk">{t.rank}</span>
          <Orb team={{ display_name: t.team, crest: crests[t.team] }} size={22} />
          <span className="rt-name">{t.team}</span>
          <span className="rbar" aria-hidden="true">
            <span className={t.rating >= 0 ? 'pos' : 'neg'} style={{ width: `${(Math.abs(t.rating) / max) * 50}%` }} />
          </span>
          <b className="rv">{t.rating > 0 ? '+' : ''}{t.rating.toFixed(2)}</b>
        </li>
      ))}
    </ol>
  )
}

function Step({ s }) {
  const home = s.winner === s.home_team
  const score = home ? `${s.home_goals}–${s.away_goals}` : `${s.away_goals}–${s.home_goals}`
  return (
    <li>
      <b>{s.winner}</b> {home ? 'beat' : 'won at'} {s.loser} <span className="cs">{score}</span>
      <small>{shortDate(s.date)}</small>
    </li>
  )
}

export default function MathLab() {
  const [ratings, setRatings] = useState(null)
  const [teams, setTeams] = useState([])
  const [crests, setCrests] = useState({})
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [chain, setChain] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    getJSON('/ratings').then(setRatings).catch(e => setError(e.message))
    getJSON('/teams').then(d => { setTeams(d.teams); setCrests(d.crests || {}) }).catch(() => {})
  }, [])

  async function findChain() {
    if (!from || !to || from === to) return
    setBusy(true)
    try {
      setChain(await getJSON(`/chain?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`))
    } catch (e) {
      setChain({ error: e.message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Section id="math" label={ratings?.season ? `MATH LAB · ${ratings.season}` : 'MATH LAB'} title="The math behind the numbers">
      <div className="lab-grid">
        <div className="lab-card">
          <h3>Power ratings <span className="tag">LINEAR ALGEBRA</span></h3>
          <p className="muted small">
            Massey ratings solve the linear system <i>Mr</i> = <i>p</i>: one equation per team, where <i>M</i> counts
            the games between teams and <i>p</i> is goal difference. A rating is goals per game better than average,
            adjusted for who each team has played.
          </p>
          {ratings && <Ratings data={ratings} crests={crests} />}
          {!ratings && <p className="muted">{error || 'Solving…'}</p>}
        </div>

        <div className="lab-card">
          <h3>Beat chains <span className="tag">GRAPH THEORY</span></h3>
          <p className="muted small">
            Every result this season is an arrow from winner to loser. A breadth-first search finds the shortest chain
            of wins from one team to another, so you can "prove" any team is better than any other.
          </p>
          <div className="chain-pick">
            <select value={from} onChange={e => setFrom(e.target.value)} aria-label="From team">
              <option value="">From…</option>
              {teams.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
            <span aria-hidden="true">→</span>
            <select value={to} onChange={e => setTo(e.target.value)} aria-label="To team">
              <option value="">To…</option>
              {teams.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
            <button type="button" className="go gel" onClick={findChain} disabled={!from || !to || from === to || busy}>
              {busy ? 'SEARCHING…' : 'FIND CHAIN'}
            </button>
          </div>
          {chain?.error && <p className="status-msg err">{chain.error}</p>}
          {chain?.steps && (chain.steps.length
            ? (
              <>
                <p className="chain-sum">{chain.start} → {chain.goal} in <b>{chain.steps.length}</b> {chain.steps.length === 1 ? 'step' : 'steps'}</p>
                <ol className="chain">{chain.steps.map(s => <Step key={`${s.date}${s.winner}`} s={s} />)}</ol>
              </>
            )
            : <p className="muted">No chain of wins connects {chain.start} to {chain.goal} this season.</p>)}
        </div>
      </div>
      <p className="muted small lab-note">
        Each match centre also has the <b>goals model</b>: a Dixon–Coles Poisson model fitted with iteratively reweighted
        least squares, giving expected goals and the chance of every exact score.
      </p>
    </Section>
  )
}
