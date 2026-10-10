import { CircleAlert, CircleCheck, Download, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { EntryBrowser } from '@/components/entry-browser'
import { PageHeader } from '@/components/layout/app-shell'
import { Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useApp } from '@/context/app-state'
import { uploadLedger, type UploadResult } from '@/lib/api'
import { formatDateTime, formatInteger } from '@/lib/format'

const TIERS = [
  { key: 'all', name: 'Tümü' },
  { key: 'alarm', name: 'Şüpheli' },
  { key: 'watch', name: 'İzleme' },
  { key: 'none', name: 'Eşik altı' },
]

function UploadPanel() {
  const { meta, setDataset, reloadMeta } = useApp()
  const navigate = useNavigate()
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [asOf, setAsOf] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [result, setResult] = useState<UploadResult>()

  async function analyze() {
    if (!file) return
    setBusy(true)
    setError(undefined)
    try {
      // The cut-off is the end of the chosen day; empty means the latest entry time in the file.
      const uploaded = await uploadLedger(file, asOf ? `${asOf} 23:59:59` : '')
      setResult(uploaded)
      reloadMeta()
      setDataset(uploaded.key)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Dosya işlenemedi.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
      <Section title="Etiketsiz CSV analizi" description="Her fişin bütün borç ve alacak satırlarını içeren dosyayı yükleyin. Etiket gerekmez; model ve eşikler sabittir.">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-2">
            <Label htmlFor="ledger-file">Fiş satırları (CSV)</Label>
            <Input id="ledger-file" ref={input} type="file" accept=".csv,text/csv" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
            <p className="text-xs text-muted-foreground">
              Virgül veya noktalı virgül ayraçlı, UTF-8. En fazla {formatInteger(meta?.max_upload_rows)} satır. Büyük dosyalarda analiz birkaç dakika sürebilir.
            </p>
          </div>
          <div className="flex flex-col gap-2 sm:max-w-xs">
            <Label htmlFor="as-of">Bilgi kesim tarihi (isteğe bağlı)</Label>
            <Input id="as-of" type="date" value={asOf} onChange={(event) => setAsOf(event.target.value)} />
            <p className="text-xs text-muted-foreground">Boş bırakılırsa dosyadaki son giriş zamanı kullanılır. Bu tarihten sonra girilmiş fişler reddedilir.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={analyze} disabled={!file || busy}>
              <Upload /> {busy ? 'Analiz ediliyor…' : 'Fişleri analiz et'}
            </Button>
            <Button variant="outline" asChild>
              <a href="/api/files/template.csv">
                <Download /> Boş şablon
              </a>
            </Button>
            <Button variant="outline" asChild>
              <a href="/api/files/example.csv">
                <Download /> Örnek dosya
              </a>
            </Button>
          </div>
          {error && (
            <Alert variant="destructive">
              <CircleAlert />
              <AlertTitle>Dosya işlenemedi</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          {result && (
            <Alert>
              <CircleCheck />
              <AlertTitle>
                {formatInteger(result.entries)} fiş incelendi, {formatInteger(result.alarms)} şüpheli
              </AlertTitle>
              <AlertDescription>
                <p>
                  {result.name} · bilgi kesim zamanı {formatDateTime(result.audit_as_of)}. Üstteki veri kümesi seçici artık bu dosyayı gösteriyor.
                </p>
                {result.warnings.map((warning) => (
                  <p key={warning}>{warning}</p>
                ))}
                <Button size="sm" className="mt-2" onClick={() => navigate('/inceleme')}>
                  İnceleme kuyruğunu aç
                </Button>
              </AlertDescription>
            </Alert>
          )}
        </div>
      </Section>
      <Section title="Gerekli alanlar" description="Alan adları dosyanın ilk satırında bu yazımla bulunmalıdır.">
        <ul className="flex flex-col gap-1.5 text-sm">
          {meta?.required_fields.map((field) => (
            <li key={field}>
              <code className="rounded bg-muted px-1.5 py-0.5 text-xs">{field}</code>
            </li>
          ))}
          <li className="text-muted-foreground">
            <code className="rounded bg-muted px-1.5 py-0.5 text-xs">text</code> isteğe bağlı; yalnız bağlantılı fişlerin açıklamalarını karşılaştırmak için kullanılır.
          </li>
        </ul>
        <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
          <code>cd_flag</code> borç için D, alacak için C olmalıdır. Örnek dosya daha önce değerlendirilmiş dönemden seçilmiştir; yeni bir doğruluk testi değildir. Yüklenen dosyalar sunucu
          belleğinde tutulur ve sunucu yeniden başlayınca silinir.
        </p>
      </Section>
    </div>
  )
}

export function TransactionsPage() {
  return (
    <>
      <PageHeader title="İşlemler" description="Seçili veri kümesindeki bütün fişler ve yeni bir dosyanın etiketsiz analizi." />
      <Tabs defaultValue="all">
        <TabsList>
          <TabsTrigger value="all">Tüm fişler</TabsTrigger>
          <TabsTrigger value="upload">CSV ile analiz</TabsTrigger>
        </TabsList>
        <TabsContent value="all" className="mt-3">
          <EntryBrowser title="Fişler" description="Risk seviyesi fişin skorundan gelir; eşik altındaki fişler alarm üretmez." tiers={TIERS} initialTier="all" />
        </TabsContent>
        <TabsContent value="upload" className="mt-3">
          <UploadPanel />
        </TabsContent>
      </Tabs>
    </>
  )
}
