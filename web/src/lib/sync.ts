import { invalidateCases, queryClient, qk } from './queries'

type Msg =
  | { type: 'cases-changed'; id?: string; from: string }
  | { type: 'viewing'; id: string; from: string }
  | { type: 'left'; id: string; from: string }

export const tabId = Math.random().toString(36).slice(2)
let channel: BroadcastChannel | null = null
const viewers = new Map<string, Map<string, number>>()
const listeners = new Set<() => void>()

function ch() {
  if (channel || typeof BroadcastChannel === 'undefined') return channel
  channel = new BroadcastChannel('masa-sync')
  channel.onmessage = (ev: MessageEvent<Msg>) => {
    const m = ev.data
    if (!m || m.from === tabId) return
    if (m.type === 'cases-changed') {
      invalidateCases()
      if (m.id) queryClient.invalidateQueries({ queryKey: qk.case(m.id) })
    } else if (m.type === 'viewing') {
      const map = viewers.get(m.id) ?? new Map()
      map.set(m.from, Date.now())
      viewers.set(m.id, map)
      listeners.forEach((l) => l())
    } else if (m.type === 'left') {
      viewers.get(m.id)?.delete(m.from)
      listeners.forEach((l) => l())
    }
  }
  return channel
}

export function announceCasesChanged(id?: string) {
  ch()?.postMessage({ type: 'cases-changed', id, from: tabId } satisfies Msg)
}

export function announceViewing(id: string) {
  ch()?.postMessage({ type: 'viewing', id, from: tabId } satisfies Msg)
}
export function announceLeft(id: string) {
  ch()?.postMessage({ type: 'left', id, from: tabId } satisfies Msg)
}

export function otherViewers(id: string) {
  const map = viewers.get(id)
  if (!map) return 0
  const now = Date.now()
  for (const [k, t] of map) if (now - t > 12_000) map.delete(k)
  return map.size
}

export function onViewersChange(fn: () => void) {
  ch()
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function initSync() {
  ch()
}
