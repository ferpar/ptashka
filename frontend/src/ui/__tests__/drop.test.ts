import { describe, expect, it } from 'vitest'
import { dropAfter, type DropSpot } from '../board/drop'

// Cards are plain letters: the target list holds a, b, c, d; x comes from another list.
const list = ['a', 'b', 'c', 'd']

describe('dropAfter', () => {
  // Expected results written out by hand, not derived from the code.
  it.each<[string, string[], string, DropSpot<string>, string | null]>([
    ['top half of the first card: first', list, 'x', { onto: 'a', edge: 'top' }, null],
    ['top half of a middle card: before it', list, 'x', { onto: 'c', edge: 'top' }, 'b'],
    ['bottom half of a middle card: after it', list, 'x', { onto: 'c', edge: 'bottom' }, 'c'],
    ['bottom half of the last card: last', list, 'x', { onto: 'd', edge: 'bottom' }, 'd'],
    ['on the list header: first', list, 'x', { place: 'first' }, null],
    ['below the cards: last', list, 'x', { place: 'last' }, 'd'],
    ['empty list, header: first', [], 'x', { place: 'first' }, null],
    ['empty list, below: first (nothing to follow)', [], 'x', { place: 'last' }, null],
    ['same list, b onto top of c: stays after a, not after itself', list, 'b', { onto: 'c', edge: 'top' }, 'a'],
    ['same list, a onto bottom of d: last', list, 'a', { onto: 'd', edge: 'bottom' }, 'd'],
    ['same list, d below the cards: after c, not after itself', list, 'd', { place: 'last' }, 'c'],
    ['same list, d on the header: first', list, 'd', { place: 'first' }, null],
  ])('%s', (_name, cards, dragged, spot, expected) => {
    expect(dropAfter(cards, dragged, spot)).toBe(expected)
  })
})
