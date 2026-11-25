import { Badge, Card, CardHeader } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'

export type SampleEntry = {
  ordinal: number
  record_id: string
  has_draft: boolean
  review_status: string
  outcome?: string
  check_attention?: boolean
}

const outcomeLabels: Record<string, string> = {
  tp: 'Doğru pozitif',
  fp: 'Yanlış pozitif',
  fn: 'Yanlış negatif',
  tn: 'Doğru negatif',
}

export default function SampleNavigator({
  entries,
  selected,
  onSelect,
}: {
  entries: SampleEntry[]
  selected: string | null
  onSelect: (id: string) => void
}) {
  return (
    <Card className="overflow-hidden">
      <CardHeader
        eyebrow="Örnekler"
        title="Kontrol navigasyonu"
        description="İncelemek için bir örnek seçin."
      />
      <nav aria-label="Kontrol örnekleri" className="max-h-[28rem] overflow-y-auto p-3">
        <ul className="space-y-2">
          {entries.map((entry) => {
            const active = selected === entry.record_id
            const outcome = entry.outcome ? (outcomeLabels[entry.outcome] ?? entry.outcome) : null
            return (
              <li key={entry.record_id}>
                <Button
                  variant={active ? 'primary' : 'secondary'}
                  aria-pressed={active}
                  onClick={() => onSelect(entry.record_id)}
                  className="h-auto w-full flex-col items-stretch gap-1.5 whitespace-normal px-3 py-2.5 text-left"
                >
                  <span className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-bold">
                      Kontrol {String(entry.ordinal).padStart(2, '0')}
                    </span>
                    <span className="flex flex-wrap gap-1.5">
                      <Badge tone={entry.has_draft ? 'good' : 'neutral'}>
                        {entry.has_draft ? 'Taslak var' : 'Taslak yok'}
                      </Badge>
                      {outcome && <Badge tone="info">{outcome}</Badge>}
                      {entry.check_attention && <Badge tone="warning">Kontrol işareti</Badge>}
                    </span>
                  </span>
                  <span className="break-all font-mono text-xs opacity-80">{entry.record_id}</span>
                  <span className="text-xs opacity-80">Araştırma formu: {entry.review_status}</span>
                </Button>
              </li>
            )
          })}
        </ul>
      </nav>
    </Card>
  )
}
