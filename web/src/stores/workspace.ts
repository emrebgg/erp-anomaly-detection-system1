import { create } from 'zustand'
import { get as idbGet, set as idbSet, del as idbDel } from 'idb-keyval'
import type { AnalysisResult, Context, ModuleKey, ProcessOptions, ReviewRequest, Row } from '@/lib/api/types'
import { fmt } from '@/lib/format'

export function defaultContext(): Context {
  return {
    country: 'TR',
    institution_type: 'unknown',
    procurement_scope: 'unknown',
    budget_scope: 'unknown',
    acceptance_scope: 'unknown',
    acceptance_scope_reference: '',
    scope_reference: '',
    audit_date: fmt.today(),
    data_origin: 'user_supplied',
  }
}

export interface ModuleState {
  tables: Record<string, Row[]>
  context: Context
  flags: Record<string, boolean>
  note: string
  provider: 'template' | 'ollama'
  title: string
  source: { kind: 'blank' | 'example' | 'file' | 'case' | 'draft'; label: string } | null
  result: AnalysisResult | null
  previous: AnalysisResult | null
  resultAt: number | null
  dirty: boolean
  reviewedTables: Record<string, Row[]> | null
  savedCaseId: string | null
  savedAt: number | null
  past: Record<string, Row[]>[]
  future: Record<string, Row[]>[]
  process: ProcessOptions & { referenceName: string | null }
  extra: Record<string, unknown>
}

export function emptyModule(): ModuleState {
  return {
    tables: {},
    context: defaultContext(),
    flags: {},
    note: '',
    provider: 'template',
    title: '',
    source: null,
    result: null,
    previous: null,
    resultAt: null,
    dirty: false,
    reviewedTables: null,
    savedCaseId: null,
    savedAt: null,
    past: [],
    future: [],
    process: {
      reference: null,
      referenceName: null,
      calibration_start: null,
      order_before_invoice: true,
      acceptance_before_settlement: true,
      invoice_before_settlement: true,
    },
    extra: {},
  }
}

type Patch = Partial<ModuleState>

interface Workspace {
  modules: Record<ModuleKey, ModuleState>
  patch: (m: ModuleKey, p: Patch) => void
  setTables: (m: ModuleKey, tables: Record<string, Row[]>, opts?: { history?: boolean }) => void
  undo: (m: ModuleKey) => void
  redo: (m: ModuleKey) => void
  setResult: (m: ModuleKey, r: AnalysisResult, opts?: { keepPrevious?: boolean }) => void
  reset: (m: ModuleKey) => void
}

const init = () =>
  ({
    procurement: emptyModule(),
    tender: emptyModule(),
    contract: emptyModule(),
    payment: emptyModule(),
    budget: emptyModule(),
  }) as Record<ModuleKey, ModuleState>

export const useWorkspace = create<Workspace>()((set) => ({
  modules: init(),
  patch: (m, p) => set((s) => ({ modules: { ...s.modules, [m]: { ...s.modules[m], ...p } } })),
  setTables: (m, tables, opts = {}) =>
    set((s) => {
      const cur = s.modules[m]
      const past = opts.history === false ? cur.past : [...cur.past, cur.tables].slice(-60)
      return {
        modules: {
          ...s.modules,
          [m]: { ...cur, tables, past, future: opts.history === false ? cur.future : [], dirty: !!cur.result || cur.dirty },
        },
      }
    }),
  undo: (m) =>
    set((s) => {
      const cur = s.modules[m]
      if (!cur.past.length) return s
      const prev = cur.past[cur.past.length - 1]
      return {
        modules: {
          ...s.modules,
          [m]: { ...cur, tables: prev, past: cur.past.slice(0, -1), future: [cur.tables, ...cur.future].slice(0, 60), dirty: true },
        },
      }
    }),
  redo: (m) =>
    set((s) => {
      const cur = s.modules[m]
      if (!cur.future.length) return s
      const next = cur.future[0]
      return {
        modules: {
          ...s.modules,
          [m]: { ...cur, tables: next, future: cur.future.slice(1), past: [...cur.past, cur.tables], dirty: true },
        },
      }
    }),
  setResult: (m, r, opts = {}) =>
    set((s) => {
      const cur = s.modules[m]
      return {
        modules: {
          ...s.modules,
          [m]: {
            ...cur,
            result: r,
            previous: opts.keepPrevious === false ? cur.previous : (cur.result ?? cur.previous),
            resultAt: Date.now(),
            dirty: false,
            reviewedTables: cur.tables,
            savedCaseId: opts.keepPrevious === false ? cur.savedCaseId : null,
          },
        },
      }
    }),
  reset: (m) => set((s) => ({ modules: { ...s.modules, [m]: emptyModule() } })),
}))

export function patchResult(m: ModuleKey, r: AnalysisResult) {
  useWorkspace.getState().patch(m, { result: r, savedCaseId: null })
}

export function hasUnsaved(m: ModuleState) {
  return (!!m.result && !m.savedCaseId) || ((m.dirty || !m.result) && Object.values(m.tables).some((t) => t.length))
}

export function anyUnsaved() {
  return Object.values(useWorkspace.getState().modules).some(hasUnsaved)
}

export interface Draft {
  module: ModuleKey
  savedAt: number
  title: string
  tables: Record<string, Row[]>
  context: Context
  flags: Record<string, boolean>
  note: string
  rowCount: number
  process?: ModuleState['process']
  provider?: ModuleState['provider']
}

const draftKey = (m: ModuleKey) => `masa.draft.${m}`

export async function readDraft(m: ModuleKey): Promise<Draft | null> {
  try {
    return ((await idbGet(draftKey(m))) as Draft | undefined) ?? null
  } catch {
    return null
  }
}

export async function writeDraft(m: ModuleKey, s: ModuleState) {
  const rowCount = Object.values(s.tables).reduce((n, t) => n + t.length, 0)
  if (!rowCount) return clearDraft(m)
  const d: Draft = {
    module: m,
    savedAt: Date.now(),
    title: s.title,
    tables: s.tables,
    context: s.context,
    flags: s.flags,
    note: s.note,
    rowCount,
    process: s.process,
    provider: s.provider,
  }
  try {
    await idbSet(draftKey(m), d)
  } catch {
  }
}

export async function clearDraft(m: ModuleKey) {
  try {
    await idbDel(draftKey(m))
  } catch {
  }
}

export type BuildRequest = (s: ModuleState) => unknown

export function requestFromProcurement(s: ModuleState, serialise: (t: Record<string, Row[]>) => Partial<ReviewRequest>) {
  return {
    context: s.context,
    ...serialise(s.tables),
    receipts_complete: !!s.flags.receipts_complete,
    payments_complete: !!s.flags.payments_complete,
    order_lines_complete: !!s.flags.order_lines_complete,
    invoice_lines_complete: !!s.flags.invoice_lines_complete,
    receipt_lines_complete: !!s.flags.receipt_lines_complete,
    exception_note: s.note,
    provider: s.provider,
  } as ReviewRequest
}
