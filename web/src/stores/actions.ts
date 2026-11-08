import type { ReactNode } from 'react'
import { create } from 'zustand'

export interface PageAction {
  id: string
  label: string
  group?: string
  icon?: ReactNode
  shortcut?: string
  keywords?: string
  run: () => void
  disabled?: boolean
}

interface ActionsState {
  page: PageAction[]
  setPage: (a: PageAction[]) => void
  palette: boolean
  shortcuts: boolean
  exportOpen: boolean
  setPalette: (v: boolean) => void
  setShortcuts: (v: boolean) => void
  setExportOpen: (v: boolean) => void
  exportTarget: ExportTarget | null
  setExportTarget: (t: ExportTarget | null) => void
}

export interface ExportTarget {
  kind: 'review' | 'case'
  title: string
  status?: string
  notes?: string
  history?: { at: string; actor: string; kind: string }[]
  caseId?: string
  result: import('@/lib/api/types').AnalysisResult
  input?: unknown
}

export const useActions = create<ActionsState>()((set) => ({
  page: [],
  setPage: (page) => set({ page }),
  palette: false,
  shortcuts: false,
  exportOpen: false,
  setPalette: (palette) => set({ palette }),
  setShortcuts: (shortcuts) => set({ shortcuts }),
  setExportOpen: (exportOpen) => set({ exportOpen }),
  exportTarget: null,
  setExportTarget: (exportTarget) => set({ exportTarget }),
}))
