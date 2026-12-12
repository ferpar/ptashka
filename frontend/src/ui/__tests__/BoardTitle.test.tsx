import { fireEvent, render, screen } from '@solidjs/testing-library'
import { describe, expect, it } from 'vitest'
import { Board } from '../../domain/board/Board'
import { FakeBoardRepository, sampleBoard } from '../../domain/board/__tests__/FakeBoardRepository'
import { BoardTitle } from '../board/BoardTitle'

async function setup(myRole: 'owner' | 'editor' | 'contributor' = 'editor') {
  const fake = new FakeBoardRepository({ ...sampleBoard(), myRole })
  const board = await Board.load(fake.asRepository(), 1)
  render(() => <BoardTitle board={board} report={(action) => action} />)
  return { fake, board }
}

const edit = (value: string, key: 'Enter' | 'Escape') => {
  fireEvent.dblClick(screen.getByRole('heading', { name: 'Home' }))
  const input = screen.getByRole<HTMLInputElement>('textbox', { name: 'Board name' })
  input.value = value
  fireEvent.keyDown(input, { key })
  fireEvent.blur(input) // jsdom never focused the input, so its blur() was a no-op; a browser blurs it here.
}

describe('BoardTitle', () => {
  it('editors rename the board: double-click, type, Enter', async () => {
    const { fake, board } = await setup()
    edit('  Work  ', 'Enter')
    expect(board.name).toBe('Work')
    expect(screen.getByRole('heading')).toHaveTextContent('Work')
    expect(fake.calls).toEqual(['update board 1 name=Work'])
  })

  it('Escape, an empty name or the same name sends nothing', async () => {
    const { fake, board } = await setup()
    edit('Work', 'Escape')
    edit('   ', 'Enter')
    edit('Home', 'Enter')
    expect(board.name).toBe('Home')
    expect(fake.calls).toEqual([])
  })

  it('below editor, the title is not editable', async () => {
    await setup('contributor')
    fireEvent.dblClick(screen.getByRole('heading', { name: 'Home' }))
    expect(screen.queryByRole('textbox')).toBeNull()
  })
})
