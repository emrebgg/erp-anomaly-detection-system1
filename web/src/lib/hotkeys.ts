import { useEffect, useRef } from 'react'

export const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform)
export const MOD = isMac ? '⌘' : 'Ctrl'

export function label(combo: string) {
  return combo
    .split(' ')
    .map((part) =>
      part
        .split('+')
        .map((k) =>
          k === 'mod' ? MOD : k === 'shift' ? '⇧' : k === 'alt' ? 'Alt' : k === 'enter' ? '↵' : k.length === 1 ? k.toUpperCase() : k,
        )
        .join(' '),
    )
    .join(' sonra ')
}

export function isTyping(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null
  if (!t) return false
  const tag = t.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || t.isContentEditable
}

function matches(e: KeyboardEvent, combo: string) {
  const parts = combo.toLowerCase().split('+')
  const key = parts[parts.length - 1]
  const mod = parts.includes('mod')
  const shift = parts.includes('shift')
  const alt = parts.includes('alt')
  if (mod !== (isMac ? e.metaKey : e.ctrlKey)) return false
  if (shift !== e.shiftKey && !(key === '?' && e.shiftKey)) return false
  if (alt !== e.altKey) return false
  const k = e.key.toLocaleLowerCase('tr-TR')
  if (key === 'enter') return e.key === 'Enter'
  if (key === 'escape') return e.key === 'Escape'
  if (key === '/') return e.key === '/'
  if (key === '?') return e.key === '?'
  return k === key || e.code.toLowerCase() === `key${key}`
}

export type HotkeyMap = Record<string, (e: KeyboardEvent) => void>

export function useHotkeys(map: HotkeyMap, deps: unknown[] = [], enabled = true) {
  const ref = useRef(map)
  ref.current = map
  useEffect(() => {
    if (!enabled) return
    let pending: string | null = null
    let timer: number | undefined
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.isComposing) return
      const typing = isTyping(e)
      const entries = Object.entries(ref.current)
      if (pending) {
        const seq = entries.find(([c]) => c.includes(' ') && c.split(' ')[0] === pending && matches(e, c.split(' ')[1]))
        pending = null
        window.clearTimeout(timer)
        if (seq && !typing) {
          e.preventDefault()
          seq[1](e)
          return
        }
      }
      for (const [combo, fn] of entries) {
        if (combo.includes(' ')) {
          const first = combo.split(' ')[0]
          if (!typing && !e.ctrlKey && !e.metaKey && !e.altKey && matches(e, first)) {
            pending = first
            timer = window.setTimeout(() => (pending = null), 900)
            return
          }
          continue
        }
        const hasMod = /mod|alt/.test(combo)
        if (typing && !hasMod && combo !== 'escape') continue
        if (matches(e, combo)) {
          e.preventDefault()
          fn(e)
          return
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.clearTimeout(timer)
    }
  }, [enabled, ...deps])
}

export const SHORTCUTS: { group: string; items: { keys: string; label: string }[] }[] = [
  {
    group: 'Genel',
    items: [
      { keys: 'mod+k', label: 'Komut paleti' },
      { keys: 'shift+?', label: 'Kısayol listesi' },
      { keys: 'mod+b', label: 'Kenar çubuğunu daralt / genişlet' },
      { keys: 'mod+shift+l', label: 'Tema değiştir' },
      { keys: 'escape', label: 'Pencereyi kapat' },
    ],
  },
  {
    group: 'Gezinme',
    items: [
      { keys: 'g b', label: 'Başlangıç' },
      { keys: 'g e', label: 'ERP denetimi' },
      { keys: 'g i', label: 'Satın alma incelemesi' },
      { keys: 'g d', label: 'Kayıtlı dosyalar' },
      { keys: 'g a', label: 'Araştırma özeti' },
      { keys: 'g m', label: 'Mevzuat kaynakları' },
      { keys: 'g y', label: 'Yardım ve yedek' },
      { keys: 'g t', label: 'Tercihler' },
    ],
  },
  {
    group: 'İnceleme',
    items: [
      { keys: 'mod+enter', label: 'İncelemeyi başlat' },
      { keys: 'mod+s', label: 'İncelemeyi kaydet' },
      { keys: 'mod+o', label: 'Dosya yükle' },
      { keys: 'mod+e', label: 'Dışa aktar (PDF / Word / Excel)' },
      { keys: 'mod+shift+p', label: 'Yazdır' },
      { keys: 'j', label: 'Sonraki bulgu' },
      { keys: 'k', label: 'Önceki bulgu' },
      { keys: 'e', label: 'Kanıt kayıtlarını aç' },
      { keys: '/', label: 'Bulgularda ara' },
    ],
  },
  {
    group: 'Kayıt tablosu',
    items: [
      { keys: 'mod+z', label: 'Geri al' },
      { keys: 'mod+y', label: 'Yinele' },
      { keys: 'mod+v', label: 'Excel’den yapıştır (hücre seçiliyken)' },
    ],
  },
]
