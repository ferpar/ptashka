import { createSignal } from 'solid-js'
import type { Board } from './Board'
import type { BoardRepository } from './BoardRepository'
import type { GenerateRequest, Routine, RoutineFields, RoutinesData } from './types'

/**
 * A board's routines (see GLOSSARY.md), loaded on demand: the board view doesn't need them until
 * the Routines panel opens. Changes apply what the server answers; nothing is predicted, since a
 * settings panel doesn't need instant feedback the way dragging cards does.
 */
export class Routines {
  private readonly items$ = createSignal<Routine[]>([])
  private readonly defaultListId$ = createSignal<number | null>(null)
  private readonly lastGenerated$ = createSignal<RoutinesData['lastGenerated']>(null)

  constructor(
    private readonly board: Board,
    private readonly repo: BoardRepository,
  ) {}

  get items() { return this.items$[0]() }
  /** Where cards go unless another list is chosen. The server decides it. */
  get defaultListId() { return this.defaultListId$[0]() }
  get lastGenerated() { return this.lastGenerated$[0]() }

  async reload(): Promise<void> {
    const data = await this.repo.listRoutines(this.board.id)
    this.items$[1](data.routines)
    this.defaultListId$[1](data.defaultListId)
    this.lastGenerated$[1](data.lastGenerated)
  }

  async add(fields: RoutineFields): Promise<void> {
    const routine = await this.repo.createRoutine(this.board.id, fields)
    this.items$[1]((items) => [...items, routine])
  }

  async update(routine: Routine, changes: Partial<RoutineFields>): Promise<void> {
    const updated = await this.repo.updateRoutine(routine.id, changes)
    this.items$[1]((items) => items.map((r) => (r.id === updated.id ? updated : r)))
  }

  async remove(routine: Routine): Promise<void> {
    await this.repo.deleteRoutine(routine.id)
    this.items$[1]((items) => items.filter((r) => r.id !== routine.id))
  }

  /** One place up (-1) or down (+1); at either end, nothing happens. */
  async move(routine: Routine, step: -1 | 1): Promise<void> {
    const items = this.items
    const from = items.indexOf(routine)
    const to = from + step
    if (from < 0 || to < 0 || to >= items.length) return
    const rest = items.filter((r) => r !== routine)
    await this.repo.moveRoutine(routine.id, to === 0 ? null : rest[to - 1]!.id)
    this.items$[1]([...rest.slice(0, to), routine, ...rest.slice(to)])
  }

  /** How many cards generating these routines makes: the preview before pressing the button. */
  cardCount(routineIds: number[]): number {
    return this.items.filter((r) => routineIds.includes(r.id)).reduce((sum, r) => sum + r.count, 0)
  }

  /** Create the cards (all or nothing, on the server); they appear at the bottom of their list.
   * Returns how many were made. */
  async generate(request: GenerateRequest): Promise<number> {
    const { listId, cards } = await this.repo.generateCards(this.board.id, request)
    this.board.addCards(listId, cards)
    await this.reload() // "Last generated", as the server recorded it.
    return cards.length
  }
}
