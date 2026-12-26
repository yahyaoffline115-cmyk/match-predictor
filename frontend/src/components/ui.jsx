import { useState } from 'react'
import { isDone, outcome, pct, teamName } from '../util'

// Club crest in a glossy orb; the club's initials if there's no crest or it won't load
export function Orb({ team, size = 30 }) {
  const [broken, setBroken] = useState(null)
  const crest = team.crest && team.crest !== broken ? team.crest : null
  return (
    <span className="orb" style={{ width: size, height: size }} aria-hidden="true">
      {crest
        ? <img src={crest} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(crest)} />
        : <span className="orb-tla" style={{ fontSize: size * 0.3 }}>{team.tla || teamName(team).slice(0, 3).toUpperCase()}</span>}
    </span>
  )
}

export function Section({ id, label, title, aside, children, className = '' }) {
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

export function Logo() {
  return (
    <svg width="32" height="32" viewBox="0 0 34 34" aria-hidden="true">
      <circle cx="17" cy="17" r="15" fill="var(--logo-fill)" stroke="var(--accent)" strokeWidth="2" />
      <ellipse cx="17" cy="9" rx="9" ry="4.5" fill="var(--logo-hi)" opacity="0.85" />
      <path d="M17 8.5l2.1 6.4H26l-5.5 4 2.1 6.4L17 21.3l-5.6 4 2.1-6.4-5.5-4h6.9z" fill="var(--accent)" />
    </svg>
  )
}

// Forecast bar on the dark screens
export function HeroBar({ fc, home, away }) {
  return (
    <>
      <div className="hero-bar" role="img"
        aria-label={`${teamName(home)} win ${pct(fc.home_win)} percent, draw ${pct(fc.draw)} percent, ${teamName(away)} win ${pct(fc.away_win)} percent`}>
        <span className="gel" style={{ flex: fc.home_win, backgroundColor: 'var(--home)' }} />
        <span className="gel" style={{ flex: fc.draw, backgroundColor: 'var(--draw)' }} />
        <span className="gel" style={{ flex: fc.away_win, backgroundColor: 'var(--away)' }} />
      </div>
      <div className="hero-fc-nums">
        <span><b>{pct(fc.home_win)}%</b> {teamName(home)}</span>
        <span><b>{pct(fc.draw)}%</b> Draw</span>
        <span><b>{pct(fc.away_win)}%</b> {teamName(away)}</span>
      </div>
    </>
  )
}

// "Model called it" once a match with a forecast has finished
export function Verdict({ f }) {
  const result = isDone(f) && f.forecast ? outcome(f.score) : null
  if (!result) return null
  return result === f.most_likely
    ? <span className="hit"> · MODEL CALLED IT ✓</span>
    : <span className="miss"> · MODEL MISSED ✗</span>
}

const LABEL = { goal: 'Goal', pen: 'Penalty goal', og: 'Own goal', yellow: 'Yellow card', red: 'Red card', sub: 'Substitution', pen_miss: 'Missed penalty' }

export function Ico({ type }) {
  const label = LABEL[type] || type
  if (type === 'yellow' || type === 'red') return <span className={`ico card ${type}`} role="img" aria-label={label} />
  if (type === 'sub') return <span className="ico sub" role="img" aria-label={label}>⇄</span>
  if (type === 'pen_miss') return <span className="ico miss" role="img" aria-label={label}>✕</span>
  return <span className={`ico ball ${type === 'og' ? 'og' : ''}`} role="img" aria-label={label}>⚽</span>
}

// Goal scorers (and red cards) under a team name: "B. Fernandes 23', 67' (P)"
export function Scorers({ goals, side }) {
  const rows = new Map()
  for (const g of goals || []) {
    if (g.side !== side) continue
    const red = g.type === 'red'
    const key = `${g.player}|${red}`
    if (!rows.has(key)) rows.set(key, { player: g.player || 'Unknown', red, minutes: [] })
    rows.get(key).minutes.push(`${g.minute || ''}${g.type === 'pen' ? ' (P)' : g.type === 'og' ? ' (OG)' : ''}`)
  }
  if (!rows.size) return null
  return (
    <ul className={`scorers ${side}`}>
      {[...rows.values()].map(r => (
        <li key={`${r.player}${r.red}`}>
          <Ico type={r.red ? 'red' : 'goal'} />
          <span>{r.player} {r.minutes.join(', ')}</span>
        </li>
      ))}
    </ul>
  )
}
