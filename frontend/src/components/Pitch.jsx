import { useCallback, useState } from 'react'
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

// Photos to try in order: ESPN's headshot, API-Football's, then the Wikimedia Commons backup.
function usePhotos(person) {
  const sources = [person?.photo, person?.photo_api, person?.photo_alt].filter(Boolean)
  const [tried, setTried] = useState(0)
  const src = sources[tried] || null
  return { src, backup: Boolean(src) && src === person?.photo_alt, next: () => setTried(n => n + 1) }
}

const creditText = c => (c ? `Photo: ${c.author}, ${c.licence} (Wikimedia Commons)` : undefined)

// A small round photo, or the fallback text (shirt number, initials) if there's none or it won't load
function Thumb({ person, kit, label, big = false, onBackup }) {
  const { src, backup, next } = usePhotos(person)
  return (
    <span className={`thumb ${big ? 'big' : ''}`} style={{ backgroundColor: kit, color: inkOn(kit) }}
      title={backup ? creditText(person.photo_credit) : undefined}>
      {src
        ? <img src={src} alt="" loading="lazy" referrerPolicy="no-referrer" onError={next}
            onLoad={() => backup && onBackup?.(person)} />
        : label}
    </span>
  )
}

export function Manager({ m, kit }) {
  const [credit, setCredit] = useState(null)
  if (!m) return null
  const initials = m.name.split(/\s+/).map(w => w[0]).filter(Boolean).slice(0, 2).join('').toUpperCase()
  return (
    <div className="mgr">
      <Thumb person={m} kit={kit} label={initials} big onBackup={x => setCredit(x.photo_credit)} />
      <span className="mgr-text">
        <small>Manager</small><b>{m.name}</b>
        {credit && (
          <small className="credit">
            Photo: {credit.author}, <a href={credit.page} target="_blank" rel="noreferrer">{credit.licence}</a>
          </small>
        )}
      </span>
    </div>
  )
}

function Man({ p, kit, onBackup }) {
  const { src, backup, next } = usePhotos(p)
  const ink = inkOn(kit)
  return (
    <div className="man">
      <span className={`shirt gel ${src ? 'has-face' : ''}`} style={{ backgroundColor: kit, color: ink, borderColor: kit }}
        title={backup ? creditText(p.photo_credit) : undefined}>
        {src
          ? <img className="face" src={src} alt="" loading="lazy" referrerPolicy="no-referrer" onError={next}
              onLoad={() => backup && onBackup?.(p)} />
          : p.number}
        {src && <span className="num" style={{ backgroundColor: kit, color: ink }}>{p.number}</span>}
        <Rating value={p.rating} />
      </span>
      <span className="man-name" title={p.name}><Star p={p} />{surname(p)}</span>
      <Marks p={p} />
    </div>
  )
}

// Home attacks up the screen and away attacks down it, so the away rows run
// keeper-first from the top and each row is mirrored.
function Half({ side, lineup, kit, onBackup }) {
  const rows = side === 'home' ? [...lineup.lines].reverse() : lineup.lines
  return (
    <div className={`half ${side}`}>
      {rows.map((row, i) => (
        <div className="prow" key={i}>
          {(side === 'away' ? [...row].reverse() : row).map(p => <Man key={`${p.number}-${p.name}`} p={p} kit={kit} onBackup={onBackup} />)}
        </div>
      ))}
    </div>
  )
}

function Bench({ team, players, kit, manager, onBackup }) {
  return (
    <div className="bench-col">
      <Manager m={manager} kit={kit} />
      <div className="bench-head">{teamName(team)} bench</div>
      <ul>
        {players.map(p => (
          <li key={`${p.number}-${p.name}`} className={p.sub_on != null ? 'used' : ''}>
            <Thumb person={p} kit={kit} label={p.number} onBackup={onBackup} />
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

export default function Pitch({ lineups, home, away, best, live, managers }) {
  const kit = kits(home, away)
  // Wikimedia photos need credit: list every backup photo that actually shows
  const [credits, setCredits] = useState({})
  const onBackup = useCallback(p => setCredits(c => (c[p.name] || !p.photo_credit ? c : { ...c, [p.name]: p.photo_credit })), [])
  const credited = Object.entries(credits)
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
        <Half side="away" lineup={lineups.away} kit={kit.away} onBackup={onBackup} />
        <Half side="home" lineup={lineups.home} kit={kit.home} onBackup={onBackup} />
        <div className="pitch-tag bottom">{teamName(home).toUpperCase()} · {lineups.home.formation || 'XI'}</div>
      </div>
      {best && (
        <p className="muted small rate-note">
          Ratings are PRE-MATCH's own, worked out from ESPN's match stats (goals, assists, shots, saves, cards)
          and the result. They aren't official.
        </p>
      )}
      {credited.length > 0 && (
        <details className="credits">
          <summary>Photo credits: Wikimedia Commons ({credited.length})</summary>
          <ul>
            {credited.map(([name, c]) => (
              <li key={name}>
                {name}: {c.author}, <a href={c.licence_url || c.page} target="_blank" rel="noreferrer">{c.licence}</a>,{' '}
                <a href={c.page} target="_blank" rel="noreferrer">source</a>
              </li>
            ))}
          </ul>
        </details>
      )}
      </div>
      <div className="bench">
        <Bench team={home} players={lineups.home.bench} kit={kit.home} manager={managers?.home} onBackup={onBackup} />
        <Bench team={away} players={lineups.away.bench} kit={kit.away} manager={managers?.away} onBackup={onBackup} />
      </div>
    </div>
  )
}
