/**
 * Where a dropped card lands, as a pure function (no DOM, no drag library) so it can be unit-tested
 * with plain values. `dnd.ts` turns the drag library's drop targets into a `DropSpot` and calls this.
 */

/** Where a drop on the list itself (not on a card) puts the card. */
export type ListPlace = 'first' | 'last'

/** What the card was dropped on: near the top or bottom edge of another card, or the list itself. */
export type DropSpot<T> = { onto: T; edge: 'top' | 'bottom' } | { place: ListPlace }

/** The card the dropped one goes after in `cards` (the target list, as it is now); null = first. */
export function dropAfter<T>(cards: readonly T[], dragged: T, spot: DropSpot<T>): T | null {
  const siblings = cards.filter((c) => c !== dragged)
  if ('place' in spot) return spot.place === 'first' ? null : (siblings[siblings.length - 1] ?? null)
  const index = siblings.indexOf(spot.onto)
  // Near the top edge: goes before `onto`, i.e. after the card before it.
  return spot.edge === 'top' ? (siblings[index - 1] ?? null) : spot.onto
}
