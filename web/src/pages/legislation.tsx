import { CircleDashed, Download, Info } from 'lucide-react'

import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useApp } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'
import { entryUrl, type Summary } from '@/lib/api'

const SCOPE = [
  { name: 'Vergi Usul Kanunu (VUK)', note: 'Belge düzeni ve kayıt süreleri' },
  { name: 'Katma Değer Vergisi Kanunu (KDV)', note: 'Matrah, oran ve indirim' },
  { name: 'MASAK yükümlülükleri', note: 'Yükümlü statüsü ve müşteri/ödeme verisi netleşince' },
  { name: 'TTK, KGK, TMS/TFRS', note: 'Daha sonraki genişleme' },
]
const NEEDED = [
  'Mevzuatın aradığı kanıt alanları (belge kimliği, vergi oranının dayanağı, süreler) fiş verisinde yok.',
  'Hangi bulgunun hangi maddeyle ilişkilendirileceğini tanımlayan hukuki kural eşlemesi yapılmadı.',
  'Sürümlenmiş mevzuat metinlerinden kaynak gösteren arama ve gerekçelendirme katmanı (RAG/LLM) kurulmadı.',
  'Üretilen gerekçelerin uzman tarafından doğrulanması gerekiyor.',
]

function EvidencePreview({ entryId }: { entryId: string }) {
  const { dataset } = useApp()
  const state = useApi<Record<string, unknown>>(entryUrl(dataset, entryId, '/evidence'))
  return (
    <Loadable state={state} rows={5}>
      {(packet) => {
        // Long arrays are shortened for reading; the download carries the whole packet.
        const shown = { ...packet, lines: `[${(packet.lines as unknown[]).length} satır]`, indicators: `[${(packet.indicators as unknown[]).length} gösterge]` }
        return (
          <div className="flex flex-col gap-3">
            <pre className="max-h-96 overflow-auto rounded-lg bg-muted p-3 text-xs leading-relaxed">{JSON.stringify(shown, null, 2)}</pre>
            <Button variant="outline" size="sm" className="self-start" asChild>
              <a href={entryUrl(dataset, entryId, '/evidence')}>
                <Download /> {entryId} kanıt paketini indir
              </a>
            </Button>
          </div>
        )
      }}
    </Loadable>
  )
}

export function LegislationPage() {
  const { dataset } = useApp()
  const summary = useApi<Summary>(`/api/datasets/${encodeURIComponent(dataset)}/summary`)
  return (
    <>
      <PageHeader title="Mevzuat" description="Alarmların mevzuatla ilişkilendirilmesi projenin ikinci aşamasıdır (System 2). Bu sayfa neyin hazır, neyin eksik olduğunu gösterir." />
      <Alert>
        <Info />
        <AlertTitle>Bu sürüm mevzuat gerekçesi üretmez</AlertTitle>
        <AlertDescription>
          System 1 yalnız incelemeye değer fişleri bulur ve kanıtıyla sunar. Hiçbir alarm doğrulanmış hile ya da mevzuat ihlali değildir; kanıt paketlerinde bu durum
          <code className="mx-1 rounded bg-muted px-1 py-0.5 text-xs">legal_violation_confirmed: false</code> olarak taşınır.
        </AlertDescription>
      </Alert>
      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Planlanan mevzuat kapsamı" description="Sıra ve kapsam, proje kapsam belgesindeki sonraki aşama planıdır.">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Kaynak</TableHead>
                <TableHead>Durum</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {SCOPE.map((item) => (
                <TableRow key={item.name}>
                  <TableCell className="whitespace-normal">
                    <span className="block font-medium">{item.name}</span>
                    <span className="block text-muted-foreground">{item.note}</span>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline" className="gap-1.5">
                      <CircleDashed className="size-3.5 text-muted-foreground" aria-hidden /> Sonraki aşama
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Section>
        <Section title="Geçiş için gerekenler" description="Sentetik yabancı etiketler Türk mevzuatı ihlali olarak yeniden adlandırılmaz.">
          <ul className="flex list-disc flex-col gap-2 pl-5 text-sm">
            {NEEDED.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Section>
      </div>
      <Section
        title="System 2'ye devredilecek kanıt paketi"
        description="Her fiş için satırlar, bağlantılı fişler, denetim göstergeleri, skor ve açıklaması tek bir JSON olarak indirilebilir. Örnek, kuyruğun ilk fişidir."
      >
        <Loadable state={summary} rows={5}>
          {(data) => (data.top.length > 0 ? <EvidencePreview entryId={data.top[0].entry_id} /> : <p className="text-sm text-muted-foreground">Bu veri kümesinde şüpheli fiş yok.</p>)}
        </Loadable>
      </Section>
    </>
  )
}
