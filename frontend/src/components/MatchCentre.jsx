import { useCallback, useEffect, useRef, useState } from 'react'
import { getJSON, usePoll } from '../api'
import { Ico, Orb, Scorers, Verdict } from './ui'
import Pitch, { Manager } from './Pitch'
import { isDone, isLive, isUpcoming, kickoff, kits, pct, shortDate, showsScore, teamName } from '../util'

const TABS = [['forecast', 'FORECAST'], ['lineups', 'LINEUPS'], ['stats', 'STATS'], ['timeline', 'TIMELINE']]
const GOALS = ['goal', 'pen', 'og']

const num = v => (v == null ? '–' : Number.isInteger(v) ? v : v.toFixed(1))

function Chip({ m, time }) {
  if (isLive(m)) return <span className="live-chip gel"><span className="pulse" />{m.status === 'HALFTIME' ? 'HALF TIME' : `LIVE · ${m.clock || ''}`}</span>
  if (isDone(m)) return <span className="state-chip">FULL TIME</span>
  return <span className="state-chip">{m.status === 'SCHEDULED' ? `KICK-OFF ${time}` : m.status}</span>
}

function Head({ d }) {
  const m = d.match
  const k = kickoff(m.kickoff)
  const fromTimeline = d.timeline.filter(e => GOALS.includes(e.type) || e.type === 'red')
  const goals = fromTimeline.length ? fromTimeline : m.goals
  const meta = [k.date, d.venue || m.venue, d.referee && `Referee ${d.referee}`,
    d.attendance && `${d.attendance.toLocaleString()} fans`].filter(Boolean)

  return (
    <div className="mc-head screen scr">
      <div className="mc-teams">
        <div className="mc-team">
          <Orb team={m.home} size={60} />
          <div className="mc-name">{teamName(m.home)}</div>
          <Scorers goals={goals} side="home" />
        </div>
        <div className="mc-mid">
          <div className="chrome mc-score">{showsScore(m) ? `${m.score.home}–${m.score.away}` : 'VS'}</div>
          <Chip m={m} time={k.time} />
        </div>
        <div className="mc-team">
          <Orb team={m.away} size={60} />
          <div className="mc-name">{teamName(m.away)}</div>
          <Scorers goals={goals} side="away" />
        </div>
      </div>
      <div className="mc-meta">{meta.join(' · ')}</div>
    </div>
  )
}

function Split({ home, away }) {
  const total = (home || 0) + (away || 0)
  const h = total > 0 ? (home || 0) / total : 0.5
  return (
    <div className="split" aria-hidden="true">
      <span className="h" style={{ flex: h }} />
      <span className="a" style={{ flex: 1 - h }} />
    </div>
  )
}

function Compare({ r }) {
  const known = r.home != null && r.away != null && r.home !== r.away
  const lead = r.better && known ? ((r.better === 'high') === (r.home > r.away) ? 'home' : 'away') : null
  return (
    <div className="cmp">
      <div className="cmp-nums">
        <b className={lead === 'home' ? 'lead h' : ''}>{num(r.home)}</b>
        <span>{r.label}</span>
        <b className={lead === 'away' ? 'lead a' : ''}>{num(r.away)}</b>
      </div>
      <Split home={r.home} away={r.away} />
    </div>
  )
}

function FormList({ team, items }) {
  return (
    <div className="flist">
      <div className="flist-head"><Orb team={team} size={22} /><b>{teamName(team)}</b></div>
      {items.length ? (
        <ol>
          {[...items].reverse().map(r => (
            <li key={r.date}>
              <span className={`fchip f-${r.result}`}>{r.result}</span>
              <span className="fscore">{r.gf}–{r.ga}</span>
              <span className="fopp">
                <Orb team={{ display_name: r.opponent, crest: r.crest }} size={18} />
                <span>{r.venue === 'H' ? 'v' : '@'} {r.opponent}</span>
              </span>
              <span className="fdate">{shortDate(r.date)}</span>
            </li>
          ))}
        </ol>
      ) : <p className="muted small">No Premier League games in our data yet.</p>}
    </div>
  )
}

// the goals model: a predicted score, the usual goal markets and the chance of every score
function ScoreCard({ g, home, away }) {
  const max = Math.max(...g.grid.flat())
  const markets = [
    ['Both teams score', g.btts],
    ['Over 2.5 goals', g.over_2_5],
    [`${teamName(home)} clean sheet`, g.home_clean_sheet],
    [`${teamName(away)} clean sheet`, g.away_clean_sheet],
  ]
  return (
    <div className="mc-card">
      <h3>Score prediction</h3>
      <div className="pscore">
        <span className="nm">{teamName(home)}</span>
        <b>{g.predicted.home}–{g.predicted.away}</b>
        <span className="nm">{teamName(away)}</span>
      </div>
      <p className="xg-line">Expected goals <b className="h">{g.home_xg.toFixed(1)}</b> – <b className="a">{g.away_xg.toFixed(1)}</b></p>
      <ul className="markets">
        {markets.map(([label, p]) => <li key={label}><span>{label}</span><b>{pct(p)}%</b></li>)}
      </ul>
      <h4 className="heat-title">Chance of each score</h4>
      <div className="heat" role="table" aria-label={`Chance of each score, ${teamName(home)} goals by row, ${teamName(away)} goals by column`}>
        <div className="heat-row" role="row">
          <span className="heat-corner" aria-hidden="true" />
          {g.grid[0].map((_, j) => <span key={j} className="heat-head" role="columnheader">{j}</span>)}
        </div>
        {g.grid.map((row, i) => (
          <div className="heat-row" role="row" key={i}>
            <span className="heat-head" role="rowheader">{i}</span>
            {row.map((p, j) => (
              <span key={j} role="cell" className="heat-cell" style={{ '--a': (p / max).toFixed(3) }}
                title={`${teamName(home)} ${i}–${j} ${teamName(away)}: ${(p * 100).toFixed(1)}%`}>
                {p >= 0.01 ? `${Math.round(p * 100)}` : ''}
              </span>
            ))}
          </div>
        ))}
      </div>
      <p className="muted small">Rows are {teamName(home)} goals, columns {teamName(away)} goals, in %.</p>
    </div>
  )
}

function ForecastTab({ d }) {
  const m = d.match
  const fc = m.forecast
  return (
    <div className="mc-grid">
      <div className="mc-card">
        <h3>{showsScore(m) ? 'Pre-match forecast' : 'Forecast'}<Verdict f={m} /></h3>
        {fc ? (
          <>
            <div className="lbar" role="img"
              aria-label={`${teamName(m.home)} ${pct(fc.home_win)}%, draw ${pct(fc.draw)}%, ${teamName(m.away)} ${pct(fc.away_win)}%`}>
              <span className="gel h" style={{ flex: fc.home_win }} />
              <span className="d" style={{ flex: fc.draw }} />
              <span className="gel a" style={{ flex: fc.away_win }} />
            </div>
            <div className="lbar-nums">
              <span><b className="h">{pct(fc.home_win)}%</b> {teamName(m.home)}</span>
              <span><b>{pct(fc.draw)}%</b> Draw</span>
              <span><b className="a">{pct(fc.away_win)}%</b> {teamName(m.away)}</span>
            </div>
          </>
        ) : <p className="muted">{m.note || 'No forecast for this match.'}</p>}
        {d.inputs && (
          <>
            <h4>What the model looked at</h4>
            {d.inputs.rows.map(r => <Compare key={r.label} r={r} />)}
            {d.inputs.h2h != null && (
              <p className="muted small">
                Head-to-head: {teamName(m.home)} won {d.inputs.h2h > 0 ? 'more' : d.inputs.h2h < 0 ? 'fewer' : 'as many'} of
                the last {d.inputs.meetings} meetings {d.inputs.h2h === 0 ? 'as they lost' : 'than they lost'}.
              </p>
            )}
          </>
        )}
      </div>
      {d.goals?.predicted && <ScoreCard g={d.goals} home={m.home} away={m.away} />}
      <div className="mc-card">
        <h3>Form going in</h3>
        <div className="form2">
          <FormList team={m.home} items={d.form.home} />
          <FormList team={m.away} items={d.form.away} />
        </div>
        {d.h2h.length > 0 && (
          <>
            <h4>Last meetings</h4>
            <ul className="h2h">
              {d.h2h.map(x => (
                <li key={x.date}>
                  <span className="fdate">{shortDate(x.date)}</span>
                  <span className="tm r"><span>{x.home_team}</span><Orb team={{ display_name: x.home_team, crest: x.home_crest }} size={18} /></span>
                  <span className="hs">{x.home_goals}–{x.away_goals}</span>
                  <span className="tm"><Orb team={{ display_name: x.away_team, crest: x.away_crest }} size={18} /><span>{x.away_team}</span></span>
                </li>
              ))}
            </ul>
          </>
        )}
        <p className="muted small">Form and meetings are league games from our results data, the same games the model learns from.</p>
      </div>
    </div>
  )
}

function StatsTab({ d }) {
  if (!d.stats.length) {
    return <p className="mc-empty">{isUpcoming(d.match) ? 'Team stats appear once the match kicks off.' : 'No stats for this match.'}</p>
  }
  const fmt = (v, unit) => (unit === '%' ? `${Math.round(v)}%` : num(v))
  return (
    <div className="mc-card">
      <div className="stats-head"><b className="h">{teamName(d.match.home)}</b><b className="a">{teamName(d.match.away)}</b></div>
      {d.stats.map(s => (
        <div className="cmp" key={s.key}>
          <div className="cmp-nums">
            <b className={s.home > s.away ? 'lead h' : ''}>{fmt(s.home, s.unit)}</b>
            <span>{s.label}</span>
            <b className={s.away > s.home ? 'lead a' : ''}>{fmt(s.away, s.unit)}</b>
          </div>
          <Split home={s.home} away={s.away} />
        </div>
      ))}
    </div>
  )
}

function Moment({ e }) {
  return (
    <span className="mo">
      <Ico type={e.type} />
      <span><b>{e.player || 'Unknown'}</b>{e.detail && <small>{e.detail}</small>}</span>
    </span>
  )
}

function TimelineTab({ d }) {
  if (!d.timeline.length) {
    return <p className="mc-empty">{isUpcoming(d.match) ? 'Goals, cards and substitutions show up here during the match.' : 'No events recorded for this match.'}</p>
  }
  return (
    <ol className="tl mc-card">
      {d.timeline.map((e, i) => (e.type === 'ht' || e.type === 'ft'
        ? <li key={i} className="tl-mark"><span>{e.type === 'ht' ? 'HALF TIME' : 'FULL TIME'}</span></li>
        : (
          <li key={i} className="tl-row">
            <div className="tl-side home">{e.side !== 'away' && <Moment e={e} />}</div>
            <div className="tl-min"><span>{e.minute}</span></div>
            <div className="tl-side away">{e.side === 'away' && <Moment e={e} />}</div>
          </li>
        )))}
    </ol>
  )
}

function LineupsTab({ d }) {
  if (!d.lineups) {
    const kit = kits(d.match.home, d.match.away)
    return (
      <>
        {(d.managers?.home || d.managers?.away) && (
          <div className="mgr-row">
            <Manager m={d.managers.home} kit={kit.home} />
            <Manager m={d.managers.away} kit={kit.away} />
          </div>
        )}
      <p className="mc-empty">
        {isUpcoming(d.match)
          ? 'Lineups usually come out about an hour before kick-off. This page checks for them while it is open.'
          : 'No lineups for this match.'}
      </p>
      </>
    )
  }
  return <Pitch lineups={d.lineups} home={d.match.home} away={d.match.away} best={d.best} live={isLive(d.match)} managers={d.managers} />
}

export default function MatchCentre({ id, onClose }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState(null)
  const closeBtn = useRef(null)

  const load = useCallback(() => getJSON(`/match/${id}`)
    .then(d => { setData(d); setError(null) })
    .catch(e => setError(e.message)), [id])

  useEffect(() => { load() }, [load])

  // keep a live match up to date, and watch for lineups before kick-off
  const m = data?.match
  usePoll(load, m && isLive(m) ? 30000 : 60000, Boolean(m && (isLive(m) || isUpcoming(m))))

  // Esc closes, the page behind stops scrolling, focus goes back afterwards
  useEffect(() => {
    const back = document.activeElement
    const onKey = e => { if (e.key === 'Escape') onClose() }
    const overflow = document.body.style.overflow
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    closeBtn.current?.focus()
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = overflow
      back?.focus?.()
    }
  }, [onClose])

  const current = tab || (m && !isUpcoming(m) && data.lineups ? 'lineups' : 'forecast')

  return (
    <div className="mc-back" onClick={e => { if (e.target === e.currentTarget) onClose() }}>
      <div className="mc window" role="dialog" aria-modal="true" aria-label="Match centre">
        <div className="titlebar bar">
          <span className="px">MATCH CENTRE{m ? ` // ${teamName(m.home).toUpperCase()} V ${teamName(m.away).toUpperCase()}` : ''}</span>
          <button type="button" ref={closeBtn} className="mc-close" onClick={onClose} aria-label="Close match centre">✕</button>
        </div>
        <div className="mc-scroll">
          {!data && (
            <div className="mc-loading screen scr">
              {error ? <>{error} <button type="button" className="link light" onClick={load}>Try again</button></> : 'Loading the match…'}
            </div>
          )}
          {data && (
            <>
              <Head d={data} />
              <div className="mc-tabs pills" role="tablist" aria-label="Match centre sections">
                {TABS.map(([key, label]) => (
                  <button key={key} type="button" role="tab" aria-selected={current === key}
                    className={current === key ? 'pill on gel' : 'pill'} onClick={() => setTab(key)}>
                    {label}
                  </button>
                ))}
              </div>
              <div className="mc-body" role="tabpanel">
                {current === 'forecast' && <ForecastTab d={data} />}
                {current === 'lineups' && <LineupsTab d={data} />}
                {current === 'stats' && <StatsTab d={data} />}
                {current === 'timeline' && <TimelineTab d={data} />}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
