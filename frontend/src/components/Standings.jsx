import { useCallback, useEffect, useState } from 'react'
import { getJSON, usePoll } from '../api'
import { Orb, Section } from './ui'
import { teamName } from '../util'

const ZONES = ['ucl', 'uel', 'uecl', 'rel']

export default function Standings({ liveTeams }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  const load = useCallback(() => getJSON('/standings')
    .then(d => { setData(d); setError(null) })
    .catch(e => setError(e.message)), [])

  useEffect(() => { load() }, [load])
  usePoll(load, 90000, liveTeams.size > 0) // the table moves while games are on

  const rows = data?.table
  const played = rows?.length ? Math.max(...rows.map(r => r.played)) : null
  const showForm = rows?.some(r => r.form.length)
  const legend = ZONES.map(z => [z, rows?.find(r => r.zone === z)?.zone_label]).filter(([, label]) => label)

  return (
    <Section id="table" label={data?.season ? `STANDINGS · ${data.season}` : 'STANDINGS'} title="Premier League table"
      aside={played ? <span className="muted">After {played} matches{liveTeams.size > 0 ? ' · live' : ''}</span> : null}>
      {error && !rows && <p className="status-msg err">{error} <button type="button" className="link" onClick={load}>Try again</button></p>}
      {!rows && !error && <p className="muted">Loading the table…</p>}
      {rows && (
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
