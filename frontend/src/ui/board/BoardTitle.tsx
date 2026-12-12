import { createSignal, Show } from 'solid-js'
import type { Board } from '../../domain/board/Board'
import type { Report } from '../common/errors'
import styles from './Board.module.css'

/** The board's name; editors double-click it to rename. Enter or leaving the field saves, Escape cancels. */
export function BoardTitle(props: { board: Board; report: Report }) {
  const [renaming, setRenaming] = createSignal(false)
  let cancelled = false

  const start = () => {
    if (!props.board.canEdit) return
    cancelled = false
    setRenaming(true)
  }
  const finish = async (value: string) => {
    setRenaming(false)
    const name = value.trim()
    if (cancelled || !name || name === props.board.name) return
    await props.report(props.board.rename(name))
  }

  return (
    <Show
      when={renaming()}
      fallback={
        <h1 onDblClick={start} title={props.board.canEdit ? 'Double-click to rename' : undefined}>
          {props.board.name}
        </h1>
      }
    >
      <input
        class={styles.titleInput}
        aria-label="Board name"
        value={props.board.name}
        autofocus
        required
        maxLength={100}
        onBlur={(e) => finish(e.currentTarget.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') e.currentTarget.blur()
          if (e.key === 'Escape') {
            cancelled = true
            e.currentTarget.blur()
          }
        }}
      />
    </Show>
  )
}
