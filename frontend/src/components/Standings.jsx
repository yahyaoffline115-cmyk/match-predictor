import { useCallback, useEffect, useState } from 'react'
import { getJSON, usePoll } from '../api'
import { Orb, Section } from './ui'
import { teamName } from '../util'

const ZONES = ['ucl', 'uel', 'uecl', 'rel']
const VIEWS = [['table', 'TABLE'], ['projected', 'PROJECTED']]

function ordinal(n) {
  const s = ['th', 'st', 'nd', 'rd']
  const v = n % 100
  return n + (s[(v - 20) % 10] || s[v] || s[0])
}

// a chance as the table shows it: "–" never happened, "✓" certain once the season is over
function odds(p, over) {
  if (p === 0) return '–'
  if (p === 1 && over) return '✓'
  if (p < 0.005) return '<1%'
  if (p > 0.995) return '>99%'
  return `${Math.round(p * 100)}%`
}

// how often the team finished in each place, 1st to 20th
function Finish({ positions, team }) {
  const max = Math.max(...positions)
  return (
    <span className="finish" role="img" aria-label={`${team} most often finishes ${ordinal(positions.indexOf(max) + 1)}`}>
      {positions.map((p, i) => (
        <span key={i} className={i === 0 ? 'f1' : i < 4 ? 'f4' : i >= 17 ? 'f18' : ''}
          style={{ height: p > 0 ? `${Math.max((p / max) * 100, 10)}%` : 0 }} />
      ))}
    </span>
  )
}

function Projected({ data }) {
  const over = data.games_left === 0
  const through = new Date(`${data.through}T12:00:00`).toLocaleDateString([], { day: 'numeric', month: 'short' })
  return (
    <>
      <div className="tscroll">
        <table className="t proj">
          <thead>
            <tr>
              <th className="l">#</th><th className="l">CLUB</th>
              <th className="hide-sm">PTS</th><th>PROJ.</th>
              <th>TITLE</th><th>TOP 4</th><th>DOWN</th>
              <th className="l hide-sm">FINISH</th>
            </tr>
          </thead>
          <tbody>
            {data.teams.map(t => (
              <tr key={t.team}>
                <td className="l"><span className="pos">{t.position}</span></td>
                <th scope="row" className="l club">
                  <span className="club-in"><Orb team={{ display_name: t.team, crest: t.crest }} size={26} />{t.team}</span>
                </th>
                <td className="hide-sm">{t.points}</td>
                <td><span className="pts">{Math.round(t.expected_points)}</span></td>
                <td><span className="odd up" style={{ '--p': t.title }}>{odds(t.title, over)}</span></td>
                <td><span className="odd up" style={{ '--p': t.top4 }}>{odds(t.top4, over)}</span></td>
                <td><span className="odd down" style={{ '--p': t.relegation }}>{odds(t.relegation, over)}</span></td>
                <td className="l hide-sm"><Finish positions={t.positions} team={t.team} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="legend">
        {over
          ? <span>The season is over, so these are the final places.</span>
          : <span>{data.sims.toLocaleString()} simulations of the {data.games_left} games left, using results up to {through}. PROJ. is average final points.</span>}
      </div>
    </>
  )
}

export default function Standings({ liveTeams }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [view, setView] = useState('table')
  const [proj, setProj] = useState(null)
  const [projError, setProjError] = useState(null)

  const load = useCallback(() => getJSON('/standings')
    .then(d => { setData(d); setError(null) })
    .catch(e => setError(e.message)), [])

  const loadProj = useCallback(() => getJSON('/projections')
    .then(d => { setProj(d); setProjError(null) })
    .catch(e => setProjError(e.message)), [])

  useEffect(() => { load() }, [load])
  usePoll(load, 90000, liveTeams.size > 0) // the table moves while games are on

  function pick(key) {
    setView(key)
    if (key === 'projected' && !proj) loadProj()
  }

  const rows = data?.table
  const played = rows?.length ? Math.max(...rows.map(r => r.played)) : null
  const showForm = rows?.some(r => r.form.length)
  const legend = ZONES.map(z => [z, rows?.find(r => r.zone === z)?.zone_label]).filter(([, label]) => label)
  const label = view === 'projected' && proj?.season
    ? `PROJECTIONS · ${proj.season}`
    : data?.season ? `STANDINGS · ${data.season}` : 'STANDINGS'

  const aside = (
    <div className="t-aside">
      {view === 'table' && played && <span className="muted">After {played} matches{liveTeams.size > 0 ? ' · live' : ''}</span>}
      <div className="pills small" role="tablist" aria-label="Table view">
        {VIEWS.map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={view === key}
            className={view === key ? 'pill on gel' : 'pill'} onClick={() => pick(key)}>
            {label}
          </button>
        ))}
      </div>
    </div>
  )

  return (
    <Section id="table" label={label} title="Premier League table" aside={aside}>
      {view === 'projected' && (
        <>
          {proj && <Projected data={proj} />}
          {!proj && !projError && <p className="muted">Simulating the rest of the season…</p>}
          {!proj && projError && <p className="status-msg err">{projError} <button type="button" className="link" onClick={loadProj}>Try again</button></p>}
        </>
      )}
      {view === 'table' && error && !rows && <p className="status-msg err">{error} <button type="button" className="link" onClick={load}>Try again</button></p>}
      {view === 'table' && !rows && !error && <p className="muted">Loading the table…</p>}
      {view === 'table' && rows && (
        <>
          <div className="tscroll">
            <table className="t">
              <thead>
                <tr>
                  <th className="l">POS</th><th className="l">CLUB</th>
                  <th>P</th><th className="hide-sm">W</th><th className="hide-sm">D</th><th className="hide-sm">L</th>
                  <th className="hide-sm">GF</th><th className="hide-sm">GA</th><th>GD</th><th>PTS</th>
                  {showForm && <th className="hide-sm">FORM</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map(r => (
                  <tr key={r.team.id || r.position}>
                    <td className="l"><span className="pos"><span className={`zone ${r.zone || ''}`} title={r.zone_label || undefined} />{r.position}</span></td>
                    <th scope="row" className="l club">
                      <span className="club-in">
                        <Orb team={r.team} size={26} />{teamName(r.team)}
                        {liveTeams.has(r.team.id) && <span className="tlive" title="Playing now"><span className="pulse" /><span className="sr">Playing now</span></span>}
                      </span>
                    </th>
                    <td>{r.played}</td><td className="hide-sm">{r.won}</td><td className="hide-sm">{r.draw}</td><td className="hide-sm">{r.lost}</td>
                    <td className="hide-sm">{r.goals_for}</td><td className="hide-sm">{r.goals_against}</td>
                    <td>{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
                    <td><span className="pts">{r.points}</span></td>
                    {showForm && (
                      <td className="hide-sm">
                        <span className="form" aria-label={`Last ${r.form.length} results, oldest first: ${r.form.join(' ')}`}>
                          {r.form.map((x, i) => <span key={i} className={`f-${x}`}>{x}</span>)}
                        </span>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="legend">
            {legend.map(([z, label]) => <span key={z}><span className={`zone ${z}`} />{label}</span>)}
            {showForm && <span>Form: last 5 league results, newest on the right</span>}
          </div>
        </>
      )}
    </Section>
  )
}
