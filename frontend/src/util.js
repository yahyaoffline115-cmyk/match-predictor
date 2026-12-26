export const pct = v => Math.round(v * 100)

export const isLive = f => f.status === 'LIVE' || f.status === 'HALFTIME'
export const isDone = f => f.status === 'FINISHED'
export const isUpcoming = f => f.status === 'SCHEDULED' || f.status === 'DELAYED'
export const showsScore = f => (isLive(f) || isDone(f)) && f.score.home != null
export const teamName = t => t.display_name || t.short_name || t.name

export function outcome(score) {
  if (score.home == null || score.away == null) return null
  return score.home > score.away ? 'H' : score.home < score.away ? 'A' : 'D'
}

export function kickoff(iso) {
  const d = new Date(iso)
  return {
    date: d.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase(),
    time: d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }),
  }
}

// A calendar date like "2026-12-26", read without any time-zone shift.
export function dayParts(iso) {
  const d = new Date(`${iso}T12:00:00`)
  return {
    wd: d.toLocaleDateString([], { weekday: 'short' }).toUpperCase(),
    dm: d.toLocaleDateString([], { day: 'numeric', month: 'short' }).toUpperCase(),
    long: d.toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' }),
  }
}

export const shortDate = iso =>
  new Date(`${iso}T12:00:00`).toLocaleDateString([], { day: 'numeric', month: 'short', year: '2-digit' })

export function todayISO(d = new Date()) {
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function statusText(f) {
  switch (f.status) {
    case 'LIVE': return f.clock || 'LIVE'
    case 'HALFTIME': return 'HT'
    case 'FINISHED': return 'FT'
    case 'POSTPONED': return 'PPD'
    case 'CANCELLED': return 'OFF'
    case 'ABANDONED': return 'ABD'
    case 'SUSPENDED': return 'SUSP'
    default: return null
  }
}

// Live first, then the next kick-off, then the latest result.
export function pickFeatured(fixtures) {
  const byTime = [...fixtures].sort((a, b) => a.kickoff.localeCompare(b.kickoff))
  return byTime.find(isLive)
    || byTime.find(f => isUpcoming(f) && f.forecast)
    || byTime.find(isUpcoming)
    || byTime.filter(isDone).pop()
    || byTime[0]
    || null
}

const rgb = hex => {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
const dist = (a, b) => {
  const [x, y] = [rgb(a), rgb(b)]
  return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2])
}

// Shirt colours for the pitch: each club's own colour, unless the two clash.
export function kits(home, away) {
  const h = home.color || '#3B6BFF'
  let a = away.color || '#E0344F'
  if (dist(h, a) < 110) a = ['#FFFFFF', away.alt_color, '#111827'].find(c => c && dist(h, c) >= 110)
  return { home: h, away: a }
}

export const inkOn = hex => {
  const [r, g, b] = rgb(hex)
  return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? '#0D1B3D' : '#FFFFFF'
}
