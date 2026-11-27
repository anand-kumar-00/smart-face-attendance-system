/** Local calendar date as YYYY-MM-DD. toISOString() would use UTC and can shift the day. */
export function toLocalISODate(date = new Date()) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function daysAgoISO(daysAgo) {
  const date = new Date()
  date.setDate(date.getDate() - daysAgo)
  return toLocalISODate(date)
}

function parseISODate(isoDate) {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(year, month - 1, day)
}

export function formatDate(isoDate) {
  return parseISODate(isoDate).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function formatWeekday(isoDate) {
  return parseISODate(isoDate).toLocaleDateString(undefined, { weekday: 'short' })
}

export function formatTimeNow() {
  return new Date().toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
}

export function getInitials(name) {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}
