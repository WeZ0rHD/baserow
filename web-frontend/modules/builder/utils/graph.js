/**
 * Helpers to aggregate collection rows into chart data for the graph element.
 */

const toLabel = (value) => {
  if (value === null || value === undefined) {
    return ''
  }
  if (Array.isArray(value)) {
    return value.map(toLabel).join(', ')
  }
  if (typeof value === 'object') {
    if ('value' in value) {
      return toLabel(value.value)
    }
    return JSON.stringify(value)
  }
  return String(value)
}

const toNumber = (value) => {
  if (value === null || value === undefined || value === '') {
    return null
  }
  if (typeof value === 'object' && 'value' in value) {
    return toNumber(value.value)
  }
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

export const GRAPH_CHART_TYPES = ['bar', 'line', 'pie']
export const GRAPH_AGGREGATIONS = ['count', 'sum', 'avg']

/**
 * Aggregate rows into [label, value] pairs usable by a chart renderer.
 *
 * @param {Array<Object>} rows - The rows returned by the collection data source.
 * @param {Object} config
 * @param {String|null} config.categoryProperty - The row property used as label.
 *   When empty, all rows are aggregated into a single entry.
 * @param {String|null} config.valueProperty - The row property used as value.
 * @param {String} config.aggregation - One of 'count', 'sum' or 'avg'.
 * @returns {Array<[String, Number]>} The aggregated entries, in insertion order.
 */
export function aggregateGraphData(
  rows,
  { categoryProperty = null, valueProperty = null, aggregation = 'count' } = {}
) {
  const groups = new Map()

  for (const row of rows || []) {
    const label = categoryProperty ? toLabel(row[categoryProperty]) : ''
    if (!groups.has(label)) {
      groups.set(label, [])
    }
    groups.get(label).push(valueProperty ? toNumber(row[valueProperty]) : null)
  }

  const entries = []
  for (const [label, values] of groups.entries()) {
    let result
    if (aggregation === 'sum' || aggregation === 'avg') {
      const numbers = values.filter((value) => value !== null)
      const total = numbers.reduce((acc, value) => acc + value, 0)
      result =
        aggregation === 'avg'
          ? numbers.length > 0
            ? total / numbers.length
            : 0
          : total
    } else {
      result = values.length
    }
    entries.push([label, Math.round(result * 100) / 100])
  }

  return entries
}
