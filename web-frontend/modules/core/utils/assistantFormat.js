/**
 * Format an ISO date string using the browser locale.
 * Returns an empty string when the value is missing or invalid.
 */
export function formatDateTime(value) {
  if (!value) {
    return ''
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }
  try {
    return date.toLocaleString()
  } catch (e) {
    return String(value)
  }
}

/**
 * Format a numeric counter using the browser locale.
 */
export function formatNumber(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) {
    return '0'
  }
  try {
    return number.toLocaleString()
  } catch (e) {
    return String(number)
  }
}

/**
 * Shorten a long text for compact previews.
 */
export function truncateText(value, maxLength = 160) {
  const text = String(value || '')
  if (text.length <= maxLength) {
    return text
  }
  return `${text.slice(0, maxLength)}…`
}
