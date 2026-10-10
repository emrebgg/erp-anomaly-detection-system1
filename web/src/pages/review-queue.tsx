import { EntryBrowser } from '@/components/entry-browser'
import { PageHeader } from '@/components/layout/app-shell'

const TIERS = [
  { key: 'alarm', name: 'Şüpheli' },
  { key: 'high', name: 'Yüksek' },
  { key: 'medium', name: 'Orta' },
  { key: 'watch', name: 'İzleme' },
]

export function ReviewQueuePage() {
  return (
    <>
      <PageHeader
        title="İnceleme kuyruğu"
        description="Şüpheli, yüksek ve orta riskli fişlerin toplamıdır. İzleme listesi alarm eşiğinin altındadır; daha çok kayıt ve daha çok yanlış alarm içerir."
      />
      <EntryBrowser title="Alarm kuyruğu" description="Bir fişi açarak satırlarını, bağlantılı fişleri ve alarmın nedenini görün; kararınızı kaydedin." tiers={TIERS} initialTier="alarm" />
    </>
  )
}
