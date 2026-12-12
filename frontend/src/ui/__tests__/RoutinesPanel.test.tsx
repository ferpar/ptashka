import { fireEvent, render, screen, waitFor } from '@solidjs/testing-library'
import { describe, expect, it, vi } from 'vitest'
import { Board } from '../../domain/board/Board'
import { FakeBoardRepository, sampleBoard } from '../../domain/board/__tests__/FakeBoardRepository'
import type { BoardRole } from '../../domain/board/types'
import { RoutinesPanel } from '../board/RoutinesPanel'

async function setup(myRole: BoardRole = 'editor') {
  const fake = new FakeBoardRepository({ ...sampleBoard(), myRole })
  fake.routines = [
    { id: 1, title: 'Gym', description: null, count: 3, labelIds: [], assigneeIds: [] },
    { id: 2, title: 'Laundry', description: null, count: 1, labelIds: [], assigneeIds: [] },
  ]
  const board = await Board.load(fake.asRepository(), 1)
  const onClose = vi.fn()
  render(() => <RoutinesPanel board={board} onClose={onClose} />)
  await screen.findByText('Gym')
  return { fake, board, onClose }
}

describe('RoutinesPanel', () => {
  it('editors generate the routines they tick, into the default list', async () => {
    const { fake, board, onClose } = await setup()
    fireEvent.click(screen.getByRole('button', { name: 'Generate…' }))

    expect(screen.getByTestId('generate-preview')).toHaveTextContent('4 cards into To do') // All ticked: 3 + 1.
    expect(screen.getByTestId('last-generated')).toHaveTextContent('Never generated')
    expect(screen.getByRole('combobox', { name: 'List' })).toHaveDisplayValue('To do')
    // The done list is never offered as a target.
    expect(screen.queryByRole('option', { name: 'Done' })).toBeNull()

    fireEvent.click(screen.getByRole('checkbox', { name: /Gym/ }))
    expect(screen.getByTestId('generate-preview')).toHaveTextContent('1 card into To do')

    fireEvent.click(screen.getByRole('button', { name: 'Generate' }))
    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(fake.calls).toContain('generate 2 → list 10 labels ')
    expect(board.lists[0]!.cards.map((c) => c.title)).toEqual(['Card 1', 'Card 2', 'Laundry'])
  })

  it('nothing ticked: nothing to generate', async () => {
    await setup()
    fireEvent.click(screen.getByRole('button', { name: 'Generate…' }))
    fireEvent.click(screen.getByRole('checkbox', { name: /Gym/ }))
    fireEvent.click(screen.getByRole('checkbox', { name: /Laundry/ }))
    expect(screen.getByTestId('generate-preview')).toHaveTextContent('Tick at least one routine')
    expect(screen.getByRole('button', { name: 'Generate' })).toBeDisabled()
  })

  it('editors add a routine', async () => {
    const { fake } = await setup()
    fireEvent.click(screen.getByRole('button', { name: '+ Add a routine' }))
    const form = screen.getByRole('form', { name: 'New routine' })
    fireEvent.input(screen.getByRole('textbox', { name: 'Title' }), { target: { value: '  Water plants ' } })
    fireEvent.input(screen.getByRole('spinbutton', { name: 'Cards each time' }), { target: { value: '2' } })
    fireEvent.submit(form)

    await screen.findByText('Water plants')
    expect(fake.routines.at(-1)).toMatchObject({ title: 'Water plants', count: 2, description: null })
    await waitFor(() => expect(screen.queryByRole('form', { name: 'New routine' })).toBeNull())
  })

  it('below editor, routines are read-only', async () => {
    await setup('contributor')
    expect(screen.getByText('Laundry')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Generate…' })).toBeNull()
    expect(screen.queryByRole('button', { name: '+ Add a routine' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Edit' })).toBeNull()
  })
})
