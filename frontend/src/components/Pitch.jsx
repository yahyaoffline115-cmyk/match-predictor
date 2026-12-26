import { Ico } from './ui'
import { inkOn, kits, teamName } from '../util'

const surname = p => (p.short || p.name).replace(/^\p{Lu}\.\s+/u, '')
const band = r => (r >= 8 ? 'r8' : r >= 7 ? 'r7' : r >= 6 ? 'r6' : 'r5')

function Rating({ value }) {
  if (value == null) return null
  return <span className={`rt ${band(value)}`} title="PRE-MATCH rating">{value.toFixed(1)}</span>
}

function Star({ p }) {
  return p.potm ? <span className="potm" role="img" aria-label="Top rated">★</span> : null
}

function Marks({ p, showOff = true }) {
  const card = p.red > 0 ? 'red' : p.yellow > 0 ? 'yellow' : null
  return (
    <span className="marks">
      {Array.from({ length: p.goals }, (_, i) => <Ico key={`g${i}`} type="goal" />)}
      {Array.from({ length: p.own_goals }, (_, i) => <Ico key={`o${i}`} type="og" />)}
      {card && <Ico type={card} />}
      {showOff && p.sub_off != null && <span className="off" title="Substituted">▼{p.sub_off}</span>}
    </span>
  )
}

function Man({ p, kit }) {
  return (
    <div className="man">
      <span className="shirt gel" style={{ backgroundColor: kit, color: inkOn(kit) }}>{p.number}<Rating value={p.rating} /></span>
      <span className="man-name" title={p.name}><Star p={p} />{surname(p)}</span>
      <Marks p={p} />
    </div>
  )
}

// Home attacks up the screen and away attacks down it, so the away rows run
// keeper-first from the top and each row is mirrored.
function Half({ side, lineup, kit }) {
  const rows = side === 'home' ? [...lineup.lines].reverse() : lineup.lines
  return (
    <div className={`half ${side}`}>
      {rows.map((row, i) => (
        <div className="prow" key={i}>
          {(side === 'away' ? [...row].reverse() : row).map(p => <Man key={`${p.number}-${p.name}`} p={p} kit={kit} />)}
        </div>
      ))}
    </div>
  )
}

function Bench({ team, players }) {
  return (
    <div className="bench-col">
      <div className="bench-head">{teamName(team)} bench</div>
      <ul>
        {players.map(p => (
          <li key={`${p.number}-${p.name}`} className={p.sub_on != null ? 'used' : ''}>
            <span className="bn">{p.number}</span>
            <span className="bname"><Star p={p} />{p.name}</span>
            {p.sub_on != null && <span className="on" title="Came on">▲{p.sub_on}</span>}
            <Marks p={p} />
            <Rating value={p.rating} />
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function Pitch({ lineups, home, away, best, live }) {
  const kit = kits(home, away)
  return (
    <div className="lineups">
      <div className="pitch-col">
      {best && (
        <p className="best">
          <span className="potm" aria-hidden="true">★</span>
          {live ? 'Top rated so far' : 'Player of the match'}: <b>{best.name}</b> <Rating value={best.rating} />
        </p>
      )}
      <div className="pitch scr">
        <i className="pl-mid" aria-hidden="true" />
        <i className="pl-circle" aria-hidden="true" />
        <i className="pl-box top" aria-hidden="true" />
        <i className="pl-box bottom" aria-hidden="true" />
        <div className="pitch-tag top">{teamName(away).toUpperCase()} · {lineups.away.formation || 'XI'}</div>
        <Half side="away" lineup={lineups.away} kit={kit.away} />
        <Half side="home" lineup={lineups.home} kit={kit.home} />
        <div className="pitch-tag bottom">{teamName(home).toUpperCase()} · {lineups.home.formation || 'XI'}</div>
      </div>
      {best && (
        <p className="muted small rate-note">
          Ratings are PRE-MATCH's own, worked out from ESPN's match stats (goals, assists, shots, saves, cards)
          and the result. They aren't official.
        </p>
      )}
      </div>
      <div className="bench">
        <Bench team={home} players={lineups.home.bench} />
        <Bench team={away} players={lineups.away.bench} />
      </div>
    </div>
  )
}
