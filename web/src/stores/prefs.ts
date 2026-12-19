import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Context } from '@/lib/api/types'

export type Theme = 'light' | 'dark' | 'system'
export type QuickActionId =
  | 'new-review'
  | 'try-example'
  | 'export'
  | 'backup'
  | 'cases'
  | 'upload'
  | 'legislation'
  | 'print'
  | 'palette'

export interface ContextTemplate {
  id: string
  name: string
  context: Omit<Context, 'audit_date' | 'data_origin'> & { audit_date?: string }
}

export interface ReportIdentity {
  institution: string
  unit: string
  preparer: string
  logo: string | null
  paper: 'portrait' | 'landscape'
}

export interface SavedView {
  id: string
  name: string
  q: string
  status: string
  sort: string
}

interface Prefs {
  /** App view mode: 'user' shows only simple auditor workflows; 'admin' shows all details and research screens. */
  mode: 'user' | 'admin'
  theme: Theme
  density: 'comfortable' | 'compact'
  fontScale: number
  reducedMotion: boolean
  highContrast: boolean
  sidebarCollapsed: boolean
  /** Research group in the sidebar. Collapsed by default so inspection stays the first mode. */
  researchOpen: boolean
  startPage: string
  actor: string
  lastBackupAt: string | null
  pinned: { id: string; title: string }[]
  recent: { id: string; title: string; at: string }[]
  quickActions: QuickActionId[]
  contextTemplates: ContextTemplate[]
  noteSnippets: string[]
  savedViews: SavedView[]
  report: ReportIdentity
  tourDone: boolean
  whatsNewSeen: string | null
  notifyOnFinish: boolean
  casesView: 'table' | 'board'
  set: (p: Partial<Omit<Prefs, 'set'>>) => void
  togglePin: (c: { id: string; title: string }) => void
  touchRecent: (c: { id: string; title: string }) => void
  forget: (id: string) => void
}

export const DEFAULT_SNIPPETS = [
  'Fatura aslı istendi.',
  'Kabul tutanağı bekleniyor.',
  'Muayene ve kabul komisyonu görevlendirme yazısı istendi.',
  'Banka dekontu ile ERP ödeme kaydı karşılaştırılacak.',
  'Sözleşme ve ek protokoller istendi.',
  'Birim yanıtı alındı; bulgu yeniden değerlendirilecek.',
]

export const usePrefs = create<Prefs>()(
  persist(
    (set, get) => ({
      mode: 'user',
      theme: 'system',
      density: 'comfortable',
      fontScale: 1,
      reducedMotion: false,
      highContrast: false,
      sidebarCollapsed: false,
      researchOpen: false,
      startPage: '/',
      actor: '',
      lastBackupAt: null,
      pinned: [],
      recent: [],
      quickActions: ['new-review'],
      contextTemplates: [],
      noteSnippets: DEFAULT_SNIPPETS,
      savedViews: [],
      report: { institution: '', unit: '', preparer: '', logo: null, paper: 'portrait' },
      tourDone: false,
      whatsNewSeen: null,
      notifyOnFinish: false,
      casesView: 'table',
      set: (p) => set(p),
      togglePin: (c) => {
        const pinned = get().pinned
        set({
          pinned: pinned.some((p) => p.id === c.id) ? pinned.filter((p) => p.id !== c.id) : [c, ...pinned].slice(0, 12),
        })
      },
      touchRecent: (c) =>
        set({ recent: [{ ...c, at: new Date().toISOString() }, ...get().recent.filter((r) => r.id !== c.id)].slice(0, 8) }),
      forget: (id) =>
        set({ recent: get().recent.filter((r) => r.id !== id), pinned: get().pinned.filter((p) => p.id !== id) }),
    }),
    {
      name: 'masa.prefs',
      version: 2,
      // v2: the top bar no longer ships with icon shortcuts. Drop the old default set,
      // but keep any toolbar a user arranged on purpose.
      migrate: (persisted, version) => {
        const p = (persisted ?? {}) as Partial<Prefs>
        if (version < 2 && p.quickActions?.join() === 'new-review,try-example,export,backup') p.quickActions = ['new-review']
        return p as Prefs
      },
    },
  ),
)

export function actorName() {
  return usePrefs.getState().actor.trim() || 'Yerel kullanıcı'
}

export function applyPrefs(p: Pick<Prefs, 'theme' | 'density' | 'fontScale' | 'reducedMotion' | 'highContrast'>) {
  const root = document.documentElement
  const dark = p.theme === 'dark' || (p.theme === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
  root.classList.toggle('dark', dark)
  if (p.density === 'compact') root.dataset.density = 'compact'
  else delete root.dataset.density
  if (p.reducedMotion) root.dataset.motion = 'reduced'
  else delete root.dataset.motion
  if (p.highContrast) root.dataset.contrast = 'high'
  else delete root.dataset.contrast
  root.style.fontSize = p.fontScale === 1 ? '' : `${p.fontScale * 100}%`
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#08090A' : '#0E0F11')
}
