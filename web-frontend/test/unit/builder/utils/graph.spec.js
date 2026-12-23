import { aggregateGraphData } from '@baserow/modules/builder/utils/graph'

describe('aggregateGraphData', () => {
  const rows = [
    { color: 'Red', price: 10 },
    { color: 'Blue', price: 20 },
    { color: 'Red', price: 5 },
    { color: { value: 'Blue' }, price: null },
    { color: null, price: '7' },
  ]

  test('counts rows per category', () => {
    expect(aggregateGraphData(rows, { categoryProperty: 'color' })).toEqual([
      ['Red', 2],
      ['Blue', 2],
      ['', 1],
    ])
  })

  test('sums the value property per category', () => {
    expect(
      aggregateGraphData(rows, {
        categoryProperty: 'color',
        valueProperty: 'price',
        aggregation: 'sum',
      })
    ).toEqual([
      ['Red', 15],
      ['Blue', 20],
      ['', 7],
    ])
  })

  test('averages the value property per category, ignoring empty values', () => {
    expect(
      aggregateGraphData(rows, {
        categoryProperty: 'color',
        valueProperty: 'price',
        aggregation: 'avg',
      })
    ).toEqual([
      ['Red', 7.5],
      ['Blue', 20],
      ['', 7],
    ])
  })

  test('aggregates everything into one entry without a category property', () => {
    expect(aggregateGraphData(rows, {})).toEqual([['', 5]])
    expect(
      aggregateGraphData(rows, { valueProperty: 'price', aggregation: 'sum' })
    ).toEqual([['', 42]])
  })

  test('handles empty rows', () => {
    expect(aggregateGraphData([], { categoryProperty: 'color' })).toEqual([])
    expect(aggregateGraphData(null)).toEqual([])
  })

  test('ignores non numeric values when summing', () => {
    expect(
      aggregateGraphData([{ price: 'abc' }, { price: 3 }], {
        valueProperty: 'price',
        aggregation: 'sum',
      })
    ).toEqual([['', 3]])
  })
})
