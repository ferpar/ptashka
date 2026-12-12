import { describe, expect, it } from 'vitest'
import { Board } from '../Board'
import { FakeBoardRepository, sampleBoard } from './FakeBoardRepository'

async function setup() {
  const fake = new FakeBoardRepository(sampleBoard())
  const board = await Board.load(fake.asRepository(), 1)
  const routines = await board.loadRoutines()
  return { fake, board, routines, todo: board.lists[0]! }
}

const routine = (title: string, count = 1) => ({ title, description: null, count, labelIds: [], assigneeIds: [] })
const titles = (items: { title: string }[]) => items.map((i) => i.title)

describe('Routines', () => {
  it('adds, edits and deletes routines, applying what the server answers', async () => {
    const { routines } = await setup()
    await routines.add(routine('Gym', 3))
    await routines.add(routine('Laundry'))
    expect(titles(routines.items)).toEqual(['Gym', 'Laundry'])

    await routines.update(routines.items[0]!, { count: 2 })
    expect(routines.items[0]!.count).toBe(2)

    await routines.remove(routines.items[0]!)
    expect(titles(routines.items)).toEqual(['Laundry'])
  })

  it('moves a routine up or down one place', async () => {
    const { fake, routines } = await setup()
    for (const t of ['A', 'B', 'C']) await routines.add(routine(t))
    const [a, , c] = routines.items

    await routines.move(c!, -1) // Up: right after A.
    expect(fake.calls.at(-1)).toBe(`move routine ${c!.id} after ${a!.id}`)
    expect(titles(routines.items)).toEqual(['A', 'C', 'B'])

    await routines.move(routines.items[1]!, -1) // C up again: first.
    expect(titles(routines.items)).toEqual(['C', 'A', 'B'])

    await routines.move(routines.items[0]!, 1) // C down: right after A.
    expect(titles(routines.items)).toEqual(['A', 'C', 'B'])

    const calls = fake.calls.length
    await routines.move(routines.items[0]!, -1) // Already first: nothing to do.
    await routines.move(routines.items[2]!, 1) // Already last.
    expect(fake.calls.length).toBe(calls)
  })

  it('counts the cards a generation would make, for the preview', async () => {
    const { routines } = await setup()
    await routines.add(routine('Gym', 3))
    await routines.add(routine('Laundry'))
    const [gym, laundry] = routines.items
    expect(routines.cardCount([gym!.id, laundry!.id])).toBe(4)
    expect(routines.cardCount([laundry!.id])).toBe(1)
    expect(routines.cardCount([])).toBe(0)
  })

  it('generated cards appear at the bottom of their list, and "last generated" updates', async () => {
    const { fake, board, routines, todo } = await setup()
    await routines.add(routine('Gym', 3))
    await routines.add(routine('Laundry'))
    expect(routines.lastGenerated).toBeNull()

    const made = await routines.generate({ routineIds: routines.items.map((r) => r.id), listId: todo.id, labelIds: [5] })

    expect(made).toBe(2) // What the server created (the fake makes one card per routine).
    expect(titles(todo.cards)).toEqual(['Card 1', 'Card 2', 'Gym', 'Laundry'])
    expect(board.card(todo.cards[2]!.id)).toBe(todo.cards[2]) // Real board cards, openable like any other.
    expect(todo.cards[2]!.labelIds).toEqual([5])
    expect(routines.lastGenerated?.by).toBe('Olena')
    expect(fake.calls.at(-1)).toBe(`generate ${routines.items.map((r) => r.id).join(',')} → list 10 labels 5`)
  })

  it('a refused generation changes nothing on the board', async () => {
    const { fake, routines, todo } = await setup()
    await routines.add(routine('Gym'))
    fake.failNextGenerate = true
    await expect(routines.generate({ routineIds: [routines.items[0]!.id], listId: todo.id, labelIds: [] })).rejects.toThrow('archived')
    expect(titles(todo.cards)).toEqual(['Card 1', 'Card 2'])
    expect(routines.lastGenerated).toBeNull()
  })
})
