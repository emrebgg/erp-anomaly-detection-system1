import { createContext, useContext } from 'react'

import type { Meta } from '@/lib/api'

export type Theme = 'light' | 'dark'

export interface AppState {
  meta: Meta | undefined
  metaError: Error | undefined
  reloadMeta: () => void
  /** Key of the data set every page reads: the evaluation period or an uploaded file. */
  dataset: string
  setDataset: (key: string) => void
  reviewer: string
  setReviewer: (name: string) => void
  theme: Theme
  toggleTheme: () => void
}

export const AppContext = createContext<AppState | null>(null)

export function useApp(): AppState {
  const value = useContext(AppContext)
  if (!value) throw new Error('useApp must be used inside AppProvider')
  return value
}
