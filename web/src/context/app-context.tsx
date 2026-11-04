import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'

import { AppContext, type Theme } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'
import type { Meta } from '@/lib/api'

const EVALUATION = 'evaluation'

function stored(key: string, fallback: string): string {
  try {
    return localStorage.getItem(key) ?? fallback
  } catch {
    return fallback
  }
}

function store(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Storage can be blocked; the choice then lasts for this page only.
  }
}

export function AppProvider({ children, localMode = false }: { children: ReactNode; localMode?: boolean }) {
  const { pathname } = useLocation()
  const needsLedger = ['/arastirma/genel-bakis', '/islemler', '/inceleme', '/mevzuat', '/raporlar'].some((path) => pathname === path || pathname.startsWith(`${path}/`))
  const { data: meta, error: metaError, reload: reloadMeta } = useApi<Meta>(needsLedger && !localMode ? '/api/meta' : null)
  const [chosen, setChosen] = useState(() => stored('ledger.dataset', EVALUATION))
  const [reviewer, setReviewerState] = useState(() => stored('ledger.reviewer', ''))
  const [theme, setTheme] = useState<Theme>(() =>
    stored('ledger.theme', window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') === 'dark' ? 'dark' : 'light',
  )

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
  }, [theme])

  // Uploads live in server memory; fall back when the stored one is gone after a restart.
  const dataset = meta && !meta.datasets.some((item) => item.key === chosen) ? EVALUATION : chosen

  const setDataset = useCallback((key: string) => {
    store('ledger.dataset', key)
    setChosen(key)
  }, [])
  const setReviewer = useCallback((name: string) => {
    store('ledger.reviewer', name)
    setReviewerState(name)
  }, [])
  const toggleTheme = useCallback(() => {
    setTheme((current) => {
      const next = current === 'dark' ? 'light' : 'dark'
      store('ledger.theme', next)
      return next
    })
  }, [])

  const value = useMemo(
    () => ({ meta, metaError, reloadMeta, dataset, setDataset, reviewer, setReviewer, theme, toggleTheme }),
    [meta, metaError, reloadMeta, dataset, setDataset, reviewer, setReviewer, theme, toggleTheme],
  )
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}
