import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { Card, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { invoiceWorkflowApi } from '@/lib/api/invoiceWorkflow'
import { errorMessage } from '@/lib/api/client'
export default function PrepareWorkflow({
  runId,
  candidates,
  selected,
}: {
  runId: string
  candidates: number
  selected: string | null
}) {
  const navigate = useNavigate()
  const prepare = useMutation({
    mutationFn: (record: string | null) => invoiceWorkflowApi.prepare(runId, record ? [record] : []),
    onSuccess: () => navigate(`/fatura-dosyalari?tarama=${encodeURIComponent(runId)}`),
  })
  return (
    <Card className="space-y-3 p-5" aria-label="İnceleme akışına geçiş">
      <h2 className="font-bold">Bulguyu inceleme dosyasına taşı</h2>
      <p className="text-sm text-ink-2">
        {candidates.toLocaleString('tr-TR')} aday için kanıt, gözlem ve kapsam kontrolünü hazırlayıp bu
        bilgisayarda saklayın. Ardından yerel modelle gerekçe yazdırın, insan formunu doldurun ve rapor alın.
        Hazırlama düğmesi model çağırmaz.
      </p>
      <div className="flex flex-wrap gap-3">
        <Button
          className="h-auto max-w-full whitespace-normal"
          disabled={prepare.isPending}
          onClick={() => prepare.mutate(null)}
        >
          Adayların inceleme dosyalarını hazırla
        </Button>
        {selected && (
          <Button
            className="h-auto max-w-full whitespace-normal"
            variant="secondary"
            disabled={prepare.isPending}
            onClick={() => prepare.mutate(selected)}
          >
            Seçili kaydı da incelemeye ekle
          </Button>
        )}
        <Link className="self-center text-sm underline" to="/fatura-dosyalari">
          Saklanan fatura incelemeleri
        </Link>
      </div>
      {prepare.isPending && (
        <p role="status" className="text-sm">
          İnceleme paketi başlatılıyor…
        </p>
      )}
      {prepare.error && (
        <Notice tone="critical" title="İnceleme başlatılamadı">
          {errorMessage(prepare.error)}
        </Notice>
      )}
    </Card>
  )
}
