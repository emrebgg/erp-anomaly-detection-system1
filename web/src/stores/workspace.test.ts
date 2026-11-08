import { beforeEach, describe, expect, it, vi } from 'vitest'
const storage = vi.hoisted(() => new Map<string, unknown>())
vi.mock('idb-keyval', () => ({
  get: async (key: string) => storage.get(key),
  set: async (key: string, value: unknown) => { storage.set(key, value) },
  del: async (key: string) => { storage.delete(key) },
}))
import { emptyModule, readDraft, writeDraft } from './workspace'

describe('recoverable review drafts', () => {
  beforeEach(() => storage.clear())
  it('removes the old draft after all rows are deliberately cleared', async () => {
    const state = emptyModule()
    state.tables = { invoices: [{ id: 'F1' }] }
    await writeDraft('procurement', state)
    expect((await readDraft('procurement'))?.rowCount).toBe(1)
    state.tables = { invoices: [] }
    await writeDraft('procurement', state)
    expect(await readDraft('procurement')).toBeNull()
  })
  it('preserves model choice and process settings with the input', async () => {
    const state = emptyModule()
    state.tables = { invoices: [{ id: 'F1' }] }
    state.provider = 'ollama'
    state.process.acceptance_before_settlement = false
    await writeDraft('procurement', state)
    const draft = await readDraft('procurement')
    expect(draft?.provider).toBe('ollama')
    expect(draft?.process?.acceptance_before_settlement).toBe(false)
    expect(draft?.tables.invoices).toEqual([{ id: 'F1' }])
  })
})
