import { CircleCheck, CircleHelp, OctagonAlert, type LucideIcon } from 'lucide-react'

import type { Verdict } from '@/lib/api'

/** Reviewer decisions in display order; the color sits on the icon, never on the text. */
export const VERDICTS: { key: Verdict; name: string; icon: LucideIcon; color: string }[] = [
  { key: 'anomaly', name: 'Anomali', icon: OctagonAlert, color: 'text-status-critical' },
  { key: 'normal', name: 'Normal', icon: CircleCheck, color: 'text-status-good' },
  { key: 'uncertain', name: 'Emin değilim', icon: CircleHelp, color: 'text-status-warning' },
]

export function entryPath(entryId: string): string {
  return `/inceleme/${encodeURIComponent(entryId)}`
}
