import { useEffect, useRef } from 'react'
import { Orb, Section } from './ui'
import { dayParts, isDone, isLive, kickoff, outcome, pct, showsScore, statusText, teamName, todayISO } from '../util'

function DayStrip({ days, date, onDay }) {
  const box = useRef(null)
  const first = useRef(true)
  const today = todayISO()

  // keep the chosen day in the middle of the strip
  useEffect(() => {
    const b = box.current
    const el = b?.querySelector('[aria-current="date"]')
    if (!el) return
    b.scrollTo({ left: el.offsetLeft - b.clientWidth / 2 + el.offsetWidth / 2, behavior: first.current ? 'auto' : 'smooth' })
    first.current = false
  }, [date, days.length])

  return (
    <div className="strip" ref={box} role="group" aria-label="Match days">
      {days.map(d => {
        const p = dayParts(d)
        const on = d === date
        return (
          <button key={d} type="button" className={`day ${on ? 'on gel' : ''} ${d === today ? 'today' : ''}`}
            aria-current={on ? 'date' : undefined} aria-label={p.long} onClick={() => onDay(d)}>
            <span className="wd">{d === today ? 'TODAY' : p.wd}</span>
            <span className="dm">{p.dm}</span>
          </button>
        )
      })}
    </div>
  )
}

function MatchRow({ f }) {
  const live = isLive(f)
  const scored = showsScore(f)
  const result = isDone(f) ? outcome(f.score) : null
  const st = statusText(f)
  const pred = f.predicted ? `${f.predicted.home}–${f.predicted.away}` : null
  const exact = Boolean(result && f.predicted && f.score.home === f.predicted.home && f.score.away === f.predicted.away)

  return (
    <li>
      <a className={`mrow ${live ? 'is-live' : ''}`} href={`#match-${f.id}`}>
        <div className="m-status">
          {live
            ? <span className="st live"><span className="pulse" />{st}</span>
            : <span className="st">{st || kickoff(f.kickoff).time}</span>}
        </div>
        <div className="m-team home"><span className="nm">{teamName(f.home)}</span><Orb team={f.home} /></div>
        <div className="m-score">
          {scored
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
            {result ? (
              <div className={result === f.most_likely ? 'call hit' : 'call miss'}>
                {exact ? 'Exact score ✓' : result === f.most_likely ? 'Model called it ✓' : 'Model missed ✗'}
                {pred && !exact && <span className="was"> · predicted {pred}</span>}
              </div>
            ) : pred && <div className="call pred">Predicted score <b>{pred}</b></div>}
          </div>
        ) : (
          <div className="m-fc none">{f.note || 'No forecast'}</div>
        )}
        <span className="m-go" aria-hidden="true">›</span>
      </a>
    </li>
  )
}

export default function Matches({ data, homeDay, busy, onDay }) {
  const { date, days, fixtures } = data
  const i = days.indexOf(date)

  const aside = (
    <div className="md-nav">
      {homeDay && date !== homeDay && <button type="button" className="link" onClick={() => onDay(homeDay)}>Back to today</button>}
      <button type="button" className="round" onClick={() => onDay(days[i - 1])} disabled={i <= 0 || busy} aria-label="Previous match day">‹</button>
      <button type="button" className="round" onClick={() => onDay(days[i + 1])} disabled={i < 0 || i >= days.length - 1 || busy} aria-label="Next match day">›</button>
    </div>
  )

  return (
    <Section id="matches" label={dayParts(date).long.toUpperCase()} title="Matches" aside={aside} className={busy ? 'is-busy' : ''}>
      {days.length > 0 && <DayStrip days={days} date={date} onDay={onDay} />}
      <div className="mhead" aria-hidden="true">
        <span /><span className="r">HOME</span><span /><span>AWAY</span>
        <span className="mhead-fc"><span>HOME WIN</span><span className="c">DRAW</span><span className="r">AWAY WIN</span></span>
      </div>
      <ul className="mlist">
        {fixtures.map(f => <MatchRow key={f.id} f={f} />)}
      </ul>
      {fixtures.length === 0 && <p className="empty">No Premier League matches on this day.</p>}
      <p className="hint">Pick a match for lineups, stats, the timeline and why the model leans the way it does.</p>
    </Section>
  )
}
