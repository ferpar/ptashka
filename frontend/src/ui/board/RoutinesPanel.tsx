import { createResource, createSignal, For, Match, Show, Switch } from 'solid-js'
import type { Board } from '../../domain/board/Board'
import type { Routines } from '../../domain/board/Routines'
import type { Routine, RoutineFields } from '../../domain/board/types'
import { createErrorReporter, type Report } from '../common/errors'
import { Modal } from '../common/Modal'
import { dateTime, initials, labelColor } from '../format'
import styles from './Routines.module.css'

/** The board's routines (regular work, see GLOSSARY.md): editors manage them and generate cards
 * from them; everyone else sees them read-only. */
export function RoutinesPanel(props: { board: Board; onClose: () => void }) {
  const { report, Banner } = createErrorReporter()
  const [routines] = createResource(() => props.board.loadRoutines())
  const [generating, setGenerating] = createSignal(false)

  return (
    <Modal label="Routines" wide onClose={props.onClose}>
      <Show when={routines()} fallback={<p class="muted">{routines.error ? String(routines.error.message) : 'Loading…'}</p>}>
        {(r) => (
          <Switch>
            <Match when={generating()}>
              <GenerateView board={props.board} routines={r()} report={report} onCancel={() => setGenerating(false)} onDone={props.onClose} />
            </Match>
            <Match when={!generating()}>
              <RoutineList board={props.board} routines={r()} report={report} onGenerate={() => setGenerating(true)} />
            </Match>
          </Switch>
        )}
      </Show>
      <Banner />
    </Modal>
  )
}

function RoutineList(props: { board: Board; routines: Routines; report: Report; onGenerate: () => void }) {
  // The routine being edited, or 'new' for the add form.
  const [editing, setEditing] = createSignal<number | 'new' | null>(null)

  const save = async (action: Promise<void>) => {
    const ok = await props.report(action.then(() => true))
    if (ok) setEditing(null)
  }
  const remove = (routine: Routine) => {
    if (confirm(`Delete the routine “${routine.title}”? Cards already generated from it stay.`)) {
      void props.report(props.routines.remove(routine))
    }
  }

  return (
    <div class="stack" style={{ gap: '12px' }}>
      <div class="row">
        <h2 style={{ flex: '1' }}>Routines</h2>
        <Show when={props.board.canEdit}>
          <button class="primary" disabled={props.routines.items.length === 0} onClick={() => props.onGenerate()}>
            Generate…
          </button>
        </Show>
      </div>
      <p class="muted small">Regular work for this board. Generating turns the routines into cards, in one go.</p>

      <For each={props.routines.items} fallback={<p class="muted">No routines yet.</p>}>
        {(routine, index) => (
          <Show
            when={editing() === routine.id}
            fallback={
              <div class={styles.routine} data-testid={`routine-${routine.id}`}>
                <strong>{routine.title}</strong>
                <span class={styles.count}>×{routine.count}</span>
                <For each={routine.labelIds.map((id) => props.board.label(id)).filter((l) => l !== undefined)}>
                  {(label) => <span class="label-chip" style={{ background: labelColor(label.color) }}>{label.name}</span>}
                </For>
                <For each={routine.assigneeIds.map((id) => props.board.member(id)).filter((m) => m !== undefined)}>
                  {(member) => <span class="avatar" title={member.displayName}>{initials(member.displayName)}</span>}
                </For>
                <Show when={props.board.canEdit}>
                  <button class="ghost small" aria-label={`Move ${routine.title} up`} disabled={index() === 0}
                    onClick={() => props.report(props.routines.move(routine, -1))}>↑</button>
                  <button class="ghost small" aria-label={`Move ${routine.title} down`} disabled={index() === props.routines.items.length - 1}
                    onClick={() => props.report(props.routines.move(routine, 1))}>↓</button>
                  <button class="ghost small" onClick={() => setEditing(routine.id)}>Edit</button>
                  <button class="ghost small" aria-label={`Delete ${routine.title}`} onClick={() => remove(routine)}>✕</button>
                </Show>
              </div>
            }
          >
            <RoutineForm board={props.board} initial={routine} onCancel={() => setEditing(null)}
              onSave={(fields) => save(props.routines.update(routine, fields))} />
          </Show>
        )}
      </For>

      <Show when={props.board.canEdit}>
        <Show when={editing() === 'new'} fallback={<button class="ghost" onClick={() => setEditing('new')}>+ Add a routine</button>}>
          <RoutineForm board={props.board} onCancel={() => setEditing(null)} onSave={(fields) => save(props.routines.add(fields))} />
        </Show>
      </Show>
    </div>
  )
}

function RoutineForm(props: { board: Board; initial?: Routine; onSave: (fields: RoutineFields) => void; onCancel: () => void }) {
  // Read once: the form edits its own copy until saved.
  const initial = props.initial
  const [labelIds, setLabelIds] = createSignal(initial?.labelIds ?? [])
  const [assigneeIds, setAssigneeIds] = createSignal(initial?.assigneeIds ?? [])
  const toggle = (ids: number[], id: number) => (ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id])

  const submit = (e: SubmitEvent) => {
    e.preventDefault()
    const data = new FormData(e.currentTarget as HTMLFormElement)
    const description = String(data.get('description')).trim()
    props.onSave({
      title: String(data.get('title')).trim(),
      count: Number(data.get('count')),
      description: description || null,
      labelIds: labelIds(),
      assigneeIds: assigneeIds(),
    })
  }

  return (
    <form class={styles.form} onSubmit={submit} aria-label={initial ? `Edit ${initial.title}` : 'New routine'}>
      <div class="row">
        <input name="title" aria-label="Title" placeholder="e.g. Gym" required maxLength={190} value={initial?.title ?? ''} style={{ flex: '1' }} autofocus />
        <label class="row small">
          Cards each time
          <input name="count" aria-label="Cards each time" type="number" min={1} max={20} required value={initial?.count ?? 1} style={{ width: '64px' }} />
        </label>
      </div>
      <textarea name="description" aria-label="Description" placeholder="Description (copied to each card)" rows={2} maxLength={20000}
        value={initial?.description ?? ''} />
      <Show when={props.board.labels.length > 0}>
        <div class="row">
          <For each={props.board.labels}>
            {(label) => (
              <button type="button" class={styles.toggleChip} classList={{ [styles.on!]: labelIds().includes(label.id) }}
                style={{ '--chip': labelColor(label.color) }} aria-pressed={labelIds().includes(label.id)}
                onClick={() => setLabelIds((ids) => toggle(ids, label.id))}>
                {label.name}
              </button>
            )}
          </For>
        </div>
      </Show>
      <div class="row">
        <For each={props.board.members}>
          {(member) => (
            <button type="button" class={styles.person} classList={{ [styles.on!]: assigneeIds().includes(member.userId) }}
              aria-pressed={assigneeIds().includes(member.userId)} onClick={() => setAssigneeIds((ids) => toggle(ids, member.userId))}>
              <span class="avatar">{initials(member.displayName)}</span>
              {member.displayName}
            </button>
          )}
        </For>
      </div>
      <div class="row">
        <button class="primary">{initial ? 'Save' : 'Add routine'}</button>
        <button type="button" class="ghost" onClick={() => props.onCancel()}>Cancel</button>
      </div>
    </form>
  )
}

function GenerateView(props: { board: Board; routines: Routines; report: Report; onCancel: () => void; onDone: () => void }) {
  // Everything ticked to start with; untick what to skip this time.
  const [selected, setSelected] = createSignal<number[]>(props.routines.items.map((r) => r.id))
  // Any list but the done list (the board view has no archived lists); the server's default first.
  const targets = () => props.board.lists.filter((l) => !l.isDone)
  const [listId, setListId] = createSignal(props.routines.defaultListId ?? targets()[0]?.id ?? null)
  const [labelIds, setLabelIds] = createSignal<number[]>([])
  const [busy, setBusy] = createSignal(false)

  const count = () => props.routines.cardCount(selected())
  const listName = () => props.board.lists.find((l) => l.id === listId())?.name ?? '…'
  const toggle = (ids: number[], id: number) => (ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id])

  const generate = async () => {
    setBusy(true)
    const made = await props.report(
      props.routines.generate({
        // In the routines' order (the server uses its own order anyway).
        routineIds: props.routines.items.map((r) => r.id).filter((id) => selected().includes(id)),
        listId: listId(),
        labelIds: labelIds(),
      }),
    )
    setBusy(false)
    if (made !== undefined) props.onDone()
  }

  return (
    <div class="stack" style={{ gap: '12px' }}>
      <h2>Generate cards</h2>

      <section class="stack">
        <For each={props.routines.items}>
          {(routine) => (
            <label class={styles.check}>
              <input type="checkbox" checked={selected().includes(routine.id)} onChange={() => setSelected((ids) => toggle(ids, routine.id))} />
              {routine.title} <span class={styles.count}>×{routine.count}</span>
            </label>
          )}
        </For>
      </section>

      <label class="row">
        Into
        <select aria-label="List" value={listId() ?? ''} onChange={(e) => setListId(Number(e.currentTarget.value))}>
          <For each={targets()}>{(l) => <option value={l.id}>{l.name}</option>}</For>
        </select>
      </label>

      <Show when={props.board.labels.length > 0}>
        <div class="stack">
          <span class="small muted">Labels for every card this time (on top of each routine's own):</span>
          <div class="row">
            <For each={props.board.labels}>
              {(label) => (
                <button type="button" class={styles.toggleChip} classList={{ [styles.on!]: labelIds().includes(label.id) }}
                  style={{ '--chip': labelColor(label.color) }} aria-pressed={labelIds().includes(label.id)}
                  onClick={() => setLabelIds((ids) => toggle(ids, label.id))}>
                  {label.name}
                </button>
              )}
            </For>
          </div>
        </div>
      </Show>

      <p class={styles.preview} data-testid="generate-preview">
        {count() === 0 ? 'Tick at least one routine.' : `${count()} ${count() === 1 ? 'card' : 'cards'} into ${listName()}`}
      </p>
      <p class="muted small" data-testid="last-generated">
        {props.routines.lastGenerated
          ? `Last generated ${dateTime(props.routines.lastGenerated.at)}${props.routines.lastGenerated.by ? ` by ${props.routines.lastGenerated.by}` : ''}`
          : 'Never generated on this board.'}
      </p>

      <div class="row">
        <button class="primary" disabled={busy() || count() === 0 || listId() === null} onClick={generate}>Generate</button>
        <button class="ghost" onClick={() => props.onCancel()}>Back</button>
      </div>
    </div>
  )
}
