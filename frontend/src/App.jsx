import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import './App.css'
import './centre.css'
import { getJSON, usePoll, useSlowFlag } from './api'
import { isLive, pickFeatured, todayISO } from './util'
import { Logo } from './components/ui'
import Featured from './components/Featured'
import Matches from './components/Matches'
import MatchCentre from './components/MatchCentre'
import MathLab from './components/MathLab'
import Model from './components/Model'
import Standings from './components/Standings'

// #match-740901 opens the match centre, so matches can be linked and Back closes them
const hashMatch = () => window.location.hash.match(/^#match-(\d+)$/)?.[1] ?? null

export default function App() {
  const [home, setHome] = useState(null) // today's match day: drives the featured match
  const [view, setView] = useState(null) // the match day being browsed
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [openId, setOpenId] = useState(hashMatch)
  const viewing = useRef(null)
  const clicked = useRef(false)
  const slow = useSlowFlag(!home && !error)
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'day')

  function toggleTheme() {
    const next = theme === 'night' ? 'day' : 'night'
    document.documentElement.dataset.theme = next
    try { localStorage.setItem('prematch-theme', next) } catch { /* storage blocked: still switches */ }
    setTheme(next)
  }

  // The visitor's own date; the API moves it on to the next match day if needed.
  const loadHome = useCallback(async (quiet = false) => {
    try {
      const d = await getJSON(`/fixtures?date=${todayISO()}`)
      setHome(d)
      setView(v => (!v || v.date === d.date ? d : v))
      setError(null)
    } catch (e) {
      if (!quiet) setError(e.message)
    }
  }, [])

  const openDay = useCallback(async (date, quiet = false) => {
    if (!date) return
    viewing.current = date
    if (!quiet) setBusy(true)
    try {
      const d = await getJSON(`/fixtures?date=${date}`)
      if (viewing.current === date) setView(d) // ignore answers to older clicks
      setHome(h => (h && h.date === d.date ? d : h))
      setError(null)
    } catch (e) {
      if (!quiet) setError(e.message)
    } finally {
      if (!quiet) setBusy(false)
    }
  }, [])

  useEffect(() => { loadHome() }, [loadHome])

  const anyLive = Boolean(home?.fixtures.some(isLive) || view?.fixtures.some(isLive))
  usePoll(() => {
    loadHome(true)
    if (view && home && view.date !== home.date) openDay(view.date, true)
  }, 30000, anyLive)

  useEffect(() => {
    const onHash = () => { clicked.current = true; setOpenId(hashMatch()) }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const closeCentre = useCallback(() => {
    if (clicked.current) {
      window.history.back()
    } else { // arrived on a shared link: drop the hash without leaving the site
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
      setOpenId(null)
    }
  }, [])

  const featured = useMemo(() => (home ? pickFeatured(home.fixtures) : null), [home])
  const liveTeams = useMemo(() => {
    const ids = new Set()
    for (const f of [...(home?.fixtures ?? []), ...(view?.fixtures ?? [])]) {
      if (isLive(f)) { ids.add(f.home.id); ids.add(f.away.id) }
    }
    return ids
  }, [home, view])
  const feed = !home ? (error ? 'OFFLINE' : 'CONNECTING') : anyLive ? 'LIVE NOW' : 'LIVE FEED'

  return (
    <div className="page" id="top">
      <div className="wrap">
        <header className="topbar">
          <a href="#top" className="brand">
            <Logo />
            <span className="wordmark">PRE-MATCH</span>
          </a>
          <nav aria-label="Sections" className="pills">
            <a href="#matches" className="pill on gel">MATCHES</a>
            <a href="#table" className="pill">TABLE</a>
            <a href="#math" className="pill">MATH</a>
            <a href="#model" className="pill">MODEL</a>
          </nav>
          <div className="top-tools">
            <span className={`feed ${error && !home ? 'off' : ''} ${anyLive ? 'is-live' : ''}`}>
              {anyLive && <span className="pulse" />}{feed}
            </span>
            <button type="button" className="theme-btn" onClick={toggleTheme} aria-pressed={theme === 'night'} aria-label="Night mode">
              {theme === 'night' ? '☀ DAY' : '☾ NIGHT'}
            </button>
          </div>
        </header>

        {!home && !error && (
          <p className="status-msg">{slow ? 'Waking up the server. This can take up to a minute…' : 'Loading fixtures…'}</p>
        )}
        {error && (
          <p className="status-msg err">
            {error}{' '}
            <button type="button" className="link" onClick={() => (home ? openDay(view?.date) : loadHome())}>Try again</button>
          </p>
        )}

        {featured && <Featured f={featured} />}
        {view && <Matches data={view} homeDay={home?.date} busy={busy} onDay={openDay} />}
        <Standings liveTeams={liveTeams} />
        <MathLab />
        <Model />

        <footer className="foot">
          <span><span className="px">PRE-MATCH</span> · Built by Yahya Ali · Python, FastAPI, scikit-learn, React · Live data from ESPN, results history from football-data.co.uk</span>
          <span>A machine-learning project for football analysis. It does not offer or promote betting.</span>
        </footer>
      </div>
      {openId && <MatchCentre key={openId} id={openId} onClose={closeCentre} />}
    </div>
  )
}
