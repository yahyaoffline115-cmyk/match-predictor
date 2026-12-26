import { useEffect, useRef, useState } from 'react'

export const API = import.meta.env.VITE_API_URL || 'https://match-predictor-on9s.onrender.com'

export async function getJSON(path) {
  const r = await fetch(`${API}${path}`)
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${r.status})`)
  return body
}

// Render's free tier sleeps; the first request can take 30-60 seconds.
export function useSlowFlag(loading, ms = 5000) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!loading) return
    const t = setTimeout(() => setSlow(true), ms)
    return () => { clearTimeout(t); setSlow(false) }
  }, [loading, ms])
  return loading && slow
}

// Call fn every `ms` while `active`. Hidden tabs are skipped, and a tab that
// comes back into view catches up straight away.
export function usePoll(fn, ms, active) {
  const saved = useRef(fn)
  useEffect(() => { saved.current = fn })
  useEffect(() => {
    if (!active) return
    const tick = () => { if (!document.hidden) saved.current() }
    const t = setInterval(tick, ms)
    document.addEventListener('visibilitychange', tick)
    return () => {
      clearInterval(t)
      document.removeEventListener('visibilitychange', tick)
    }
  }, [ms, active])
}
