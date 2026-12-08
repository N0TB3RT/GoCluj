const TIME_ZONE = 'Europe/Bucharest'

function parseEventDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}(?:$|T)/.test(value)) return null
  const hasTime = value.includes('T')
  const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)
  // A timestamp without an offset is kept as the source's wall-clock time.
  const date = new Date(hasTime && !hasZone ? `${value}Z` : value)
  if (Number.isNaN(date.getTime())) return null
  return { date, hasTime, timeZone: hasZone ? TIME_ZONE : 'UTC' }
}

const format = ({ date, timeZone }, options) => new Intl.DateTimeFormat('ro-RO', { timeZone, ...options }).format(date)
const formatDay = (parsed) => format(parsed, { day: 'numeric', month: 'long', year: 'numeric' })
const formatTime = (parsed) => format(parsed, { hour: '2-digit', minute: '2-digit' })
const formatClock = (parsed) => format(parsed, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

export function formatEventDate(value) {
  const parsed = parseEventDate(value)
  if (!parsed) return null
  return format(parsed, {
    day: 'numeric', month: 'long', year: 'numeric',
    ...(parsed.hasTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  })
}

const dayKey = (date, timeZone) => new Intl.DateTimeFormat('en-CA', {
  timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
}).format(date)

// True when the event starts on today's date in Cluj (Europe/Bucharest). Ongoing multi-day events
// (an exhibition that opened last month) are not "today", so the badge stays rare.
export function startsToday(start, now = new Date()) {
  const from = parseEventDate(start)
  if (!from) return false
  return dayKey(from.date, from.timeZone) === dayKey(now, TIME_ZONE)
}

// "1 eveniment", "19 evenimente", "20 de evenimente", "105 evenimente", "131 de evenimente".
export function formatEventCount(count) {
  const n = Number.isFinite(count) ? Math.max(0, Math.trunc(count)) : 0
  if (n === 1) return '1 eveniment'
  const rest = n % 100
  return n >= 20 && (rest === 0 || rest >= 20) ? `${n} de evenimente` : `${n} evenimente`
}

export function formatEventDateRange(start, end) {
  const from = parseEventDate(start)
  if (!from) return null
  const to = parseEventDate(end)
  if (!to || to.date <= from.date) return formatEventDate(start)
  const fromDay = formatDay(from)
  const toDay = formatDay(to)
  // A 00:00 start with a 23:59 end is how date-only sources (museums, exhibitions) encode whole days.
  const allDay = formatClock(from) === '00:00' && formatClock(to) === '23:59'
  if (!from.hasTime || !to.hasTime || allDay) return fromDay === toDay ? fromDay : `${fromDay} – ${toDay}`
  if (fromDay === toDay) return `${fromDay}, ${formatTime(from)} – ${formatTime(to)}`
  return `${fromDay} la ${formatTime(from)} – ${toDay} la ${formatTime(to)}`
}
