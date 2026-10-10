import { Eye, Minus, OctagonAlert, TriangleAlert, type LucideIcon } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import type { TierKey, Verdict } from '@/lib/api'
import { cn } from '@/lib/utils'
import { VERDICTS } from '@/lib/verdicts'

// Status color sits on the icon only; the text stays in ink so a tier never reads by color alone.
const TIER_STYLE: Record<TierKey, { name: string; icon: LucideIcon; color: string }> = {
  high: { name: 'Yüksek risk', icon: OctagonAlert, color: 'text-status-critical' },
  medium: { name: 'Orta risk', icon: TriangleAlert, color: 'text-status-serious' },
  watch: { name: 'İzleme', icon: Eye, color: 'text-status-warning' },
  none: { name: 'Eşik altı', icon: Minus, color: 'text-muted-foreground' },
}

export function RiskBadge({ tier, className }: { tier: TierKey | null | undefined; className?: string }) {
  const style = TIER_STYLE[tier ?? 'none']
  const Icon = style.icon
  return (
    <Badge variant="outline" className={cn('gap-1.5 font-medium whitespace-nowrap', className)}>
      <Icon className={cn('size-3.5', style.color)} aria-hidden />
      {style.name}
    </Badge>
  )
}

export function ReviewBadge({ verdict }: { verdict: Verdict | null | undefined }) {
  const style = VERDICTS.find((item) => item.key === verdict)
  if (!style) return <span className="text-muted-foreground">Bekliyor</span>
  const Icon = style.icon
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
      <Icon className={cn('size-3.5', style.color)} aria-hidden />
      {style.name}
    </span>
  )
}
