import { HeroBar, Orb, Scorers, Verdict } from './ui'
import { isDone, isLive, kickoff, showsScore, teamName } from '../util'

function Chip({ f, time }) {
  if (isLive(f)) {
    return <span className="live-chip gel"><span className="pulse" />{f.status === 'HALFTIME' ? 'HALF TIME' : `LIVE · ${f.clock || ''}`}</span>
  }
  if (isDone(f)) return <span className="state-chip">FULL TIME</span>
  return <span className="state-chip">{f.status === 'SCHEDULED' ? `KICK-OFF ${time}` : f.status}</span>
}

export default function Featured({ f }) {
  const live = isLive(f)
  const k = kickoff(f.kickoff)
  const scored = showsScore(f)

  return (
    <section className="window" aria-labelledby="hero-title">
      <div className="titlebar bar">
        <span className="px">PRE-MATCH // FEATURED MATCH</span>
        <span className="dots" aria-hidden="true"><i /><i /><i /></span>
      </div>
      <div className="screen scr">
        <div className="hero-top">
          <h1 id="hero-title">{k.date} · PREMIER LEAGUE{f.venue ? ` · ${f.venue.toUpperCase()}` : ''}</h1>
          <Chip f={f} time={k.time} />
        </div>

        <div className="hero-teams">
          <div className="hero-team">
            <Orb team={f.home} size={88} />
            <div className="hero-side">
              <div className="hero-name">{teamName(f.home)}</div>
              <Scorers goals={f.goals} side="home" />
            </div>
          </div>
          <div className="hero-mid">
            <div className="chrome hero-score">{scored ? `${f.score.home}–${f.score.away}` : 'VS'}</div>
            <div className="hero-sub">{scored ? (live ? 'IN PLAY' : 'FINAL SCORE') : k.time}</div>
          </div>
          <div className="hero-team right">
            <div className="hero-side">
              <div className="hero-name">{teamName(f.away)}</div>
              <Scorers goals={f.goals} side="away" />
            </div>
            <Orb team={f.away} size={88} />
          </div>
        </div>

        <div className="hero-foot">
          {f.forecast ? (
            <div className="hero-fc">
              <div className="hero-fc-label">
                {scored ? 'PRE-MATCH FORECAST' : 'FORECAST'}
                {f.predicted && ` · PREDICTED ${f.predicted.home}–${f.predicted.away}`}
                <Verdict f={f} />
              </div>
              <HeroBar fc={f.forecast} home={f.home} away={f.away} />
            </div>
          ) : (
            <p className="hero-note">{f.note || 'No forecast for this match'}</p>
          )}
          <a className="hero-open gel" href={`#match-${f.id}`}>MATCH CENTRE <span aria-hidden="true">→</span></a>
        </div>
      </div>
    </section>
  )
}
