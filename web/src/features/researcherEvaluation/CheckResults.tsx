import { Badge, Card, CardHeader, Notice } from '@/components/ui/primitives'
import type { Tone } from '@/lib/labels'

export type CheckResult = {
  id: string
  label: string
  status: string
  detail: string
}

const statusMeta: Record<string, { label: string; tone: Tone }> = {
  passed: { label: 'Kontrol geçti', tone: 'good' },
  flagged: { label: 'İnceleyin', tone: 'warning' },
  needs_review: { label: 'Elle kontrol gerekli', tone: 'serious' },
  not_requested: { label: 'Metin yok', tone: 'neutral' },
  not_applicable: { label: 'Uygulanabilir değil', tone: 'neutral' },
  unavailable: { label: 'Doğrulanamadı', tone: 'critical' },
}

export default function CheckResults({ checks }: { checks: CheckResult[] }) {
  return (
    <Card className="overflow-hidden">
      <CardHeader
        eyebrow="Otomatik kontroller"
        title="Kontrol sonuçları"
        description="Her satır otomatik bir tutarlılık kontrolünün sonucunu gösterir."
      />
      <div className="px-4 py-4 sm:px-5">
        <ul className="space-y-3" aria-label="Otomatik kontrol sonuçları">
          {checks.map((check) => {
            const meta = statusMeta[check.status]
            return (
              <li
                key={check.id}
                className="flex flex-col gap-2 rounded-lg border border-line p-3 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="min-w-0">
                  <p className="font-semibold text-ink">{check.label}</p>
                  <p className="mt-1 break-words text-sm text-muted">{check.detail}</p>
                </div>
                <Badge tone={meta?.tone ?? 'neutral'} dot className="shrink-0 self-start">
                  {meta?.label ?? check.status}
                </Badge>
              </li>
            )
          })}
        </ul>
        <Notice tone="info" className="mt-4">
          Bu kontroller yalnızca otomatik tutarlılığı denetler; uzman, hukuki veya anlamsal onay yerine
          geçmez.
        </Notice>
      </div>
    </Card>
  )
}
