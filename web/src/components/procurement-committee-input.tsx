import { ChevronDown } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

const selectClass = 'w-full rounded-md border bg-background px-3 py-2 text-sm'

const TRI_STATE_LABELS = {
  yes: 'Var olduğu bildirilmiş',
  no: 'Bulunmadığı bildirilmiş',
  unknown: 'Bilinmiyor',
} as const

const INTERIM_LABELS = {
  yes: 'Evet',
  no: 'Hayır',
  unknown: 'Bilinmiyor',
} as const

const COMMITTEE_DEFAULTS = {
  committee_recorded: false,
  committee_appointed_count: null,
  committee_chair: 'unknown',
  committee_specialist: 'unknown',
  committee_reserves: 'unknown',
  committee_only_interim_inspectors: 'unknown',
  committee_appointment_reference: '',
  committee_appointment_date: null,
  committee_inspection_date: null,
  committee_attending_count: null,
  committee_attendance_reference: '',
  committee_notice_date: null,
  committee_notice_reference: '',
} as const

function textValue(value: unknown) {
  return value === null || value === undefined ? '' : String(value)
}

function countValue(value: unknown) {
  return value === null || value === undefined ? '' : String(value)
}

function dateValue(value: unknown) {
  return value === null || value === undefined ? '' : String(value)
}

function triStateValue(value: unknown) {
  return value === null || value === undefined ? 'unknown' : String(value)
}

export function ProcurementCommitteeInput({ row, onChange, id }: { row: Record<string, unknown>; onChange: (patch: Record<string, unknown>) => void; id: string }) {
  const prefix = `${id}-committee`
  const recorded = row.committee_recorded === true

  function reset() {
    onChange({ ...COMMITTEE_DEFAULTS })
  }

  return <details className="group rounded-lg border p-4">
    <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm">
      <span>
        <span className="block font-medium">Muayene ve kabul komisyonu · {String(row.id)}</span>
        <span className="mt-1 block text-xs text-muted-foreground">İhale sonucu teslim edilen mallar · açık ihale, belli istekliler arasında ihale veya pazarlık usulü</span>
      </span>
      <ChevronDown className="size-4 shrink-0 text-muted-foreground group-open:rotate-180" aria-hidden />
    </summary>

    <div className="mt-5 space-y-4">
      <div className="rounded-md border bg-muted/20 p-3">
        <label htmlFor={`${prefix}-recorded`} className="flex items-start gap-2 text-sm font-medium">
          <input
            id={`${prefix}-recorded`}
            className="mt-0.5"
            type="checkbox"
            checked={recorded}
            onChange={event => event.target.checked ? onChange({ committee_recorded: true }) : reset()}
          />
          <span>Muayene ve kabul komisyonu bilgilerini bildir</span>
        </label>
        <p className="mt-2 text-xs leading-relaxed text-muted-foreground">Bu seçeneği kapatmak komisyon bilgilerini temizler. Bilgileri tek bir muayene için bildirin.</p>
      </div>

      {recorded && <>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-appointed-count`}>Görevlendirilen aktif üye sayısı (yedek listesi hariç)</Label>
            <Input
              id={`${prefix}-appointed-count`}
              type="number"
              step={1}
              max={199}
              value={countValue(row.committee_appointed_count)}
              onChange={event => onChange({ committee_appointed_count: event.target.value === '' ? null : Number(event.target.value) })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-chair`}>Komisyon başkanı atandı mı?</Label>
            <select
              id={`${prefix}-chair`}
              className={selectClass}
              value={triStateValue(row.committee_chair)}
              onChange={event => onChange({ committee_chair: event.target.value })}
            >
              {Object.entries(TRI_STATE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-specialist`}>Uzman üye atandı mı?</Label>
            <select
              id={`${prefix}-specialist`}
              className={selectClass}
              value={triStateValue(row.committee_specialist)}
              onChange={event => onChange({ committee_specialist: event.target.value })}
            >
              {Object.entries(TRI_STATE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-reserves`}>Yedek üye atandı mı?</Label>
            <select
              id={`${prefix}-reserves`}
              className={selectClass}
              value={triStateValue(row.committee_reserves)}
              onChange={event => onChange({ committee_reserves: event.target.value })}
            >
              {Object.entries(TRI_STATE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div className="space-y-2 sm:col-span-2">
            <Label htmlFor={`${prefix}-only-interim`}>Komisyonun tamamı ara denetimi yapan personelden mi?</Label>
            <select
              id={`${prefix}-only-interim`}
              className={selectClass}
              value={triStateValue(row.committee_only_interim_inspectors)}
              onChange={event => onChange({ committee_only_interim_inspectors: event.target.value })}
            >
              {Object.entries(INTERIM_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-appointment-reference`}>Atama belgesi referansı</Label>
            <Input
              id={`${prefix}-appointment-reference`}
              maxLength={240}
              value={textValue(row.committee_appointment_reference)}
              onChange={event => onChange({ committee_appointment_reference: event.target.value })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-appointment-date`}>Atama tarihi</Label>
            <Input
              id={`${prefix}-appointment-date`}
              type="date"
              value={dateValue(row.committee_appointment_date)}
              onChange={event => onChange({ committee_appointment_date: event.target.value || null })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-inspection-date`}>Fiilî muayene tarihi</Label>
            <Input
              id={`${prefix}-inspection-date`}
              type="date"
              value={dateValue(row.committee_inspection_date)}
              onChange={event => onChange({ committee_inspection_date: event.target.value || null })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-attending-count`}>Fiilen katılan etkin üye sayısı (yetkili yedekler dahil)</Label>
            <Input
              id={`${prefix}-attending-count`}
              type="number"
              step={1}
              max={199}
              value={countValue(row.committee_attending_count)}
              onChange={event => onChange({ committee_attending_count: event.target.value === '' ? null : Number(event.target.value) })}
            />
          </div>
          <div className="space-y-2 sm:col-span-2">
            <Label htmlFor={`${prefix}-attendance-reference`}>Fiilî katılımı gösteren belge referansı</Label>
            <Input
              id={`${prefix}-attendance-reference`}
              maxLength={240}
              value={textValue(row.committee_attendance_reference)}
              onChange={event => onChange({ committee_attendance_reference: event.target.value })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`${prefix}-notice-date`}>İhale ilan veya yazılı duyuru tarihi</Label>
            <Input
              id={`${prefix}-notice-date`}
              type="date"
              value={dateValue(row.committee_notice_date)}
              onChange={event => onChange({ committee_notice_date: event.target.value || null })}
            />
          </div>
          <div className="space-y-2 sm:col-span-2">
            <Label htmlFor={`${prefix}-notice-reference`}>İlan veya yazılı duyuru referansı</Label>
            <Input
              id={`${prefix}-notice-reference`}
              maxLength={240}
              value={textValue(row.committee_notice_reference)}
              onChange={event => onChange({ committee_notice_reference: event.target.value })}
            />
          </div>
        </div>

        <div className="space-y-2 text-xs leading-relaxed text-muted-foreground">
          <p>Otomatik kontrol açık ihale sonucu mal alımları içindir; doğrudan temin 22/d ve 22/f kapsam dışıdır. Aktif üye sayısına yedek listesini eklemeyin. Bir üyenin yerine usulüne uygun görevlendirilen yedeği, katılımda aynı görev için bir kez sayın. Boş sayı bilinmiyor demektir; sıfır, hiç kimsenin bulunmadığının açık beyanıdır.</p>
          <p>İmza veya kabul onayı fiilî katılımı tek başına kanıtlamaz. Referansın yazılması belgenin içeriğini doğrulamaz. Kişi adı ve hasta bilgisi girmeyin. Kuruluş kontrolü için ilan/yazılı duyuru tarihi ve dayanağı gerekir; 22.07.2005 öncesi duyurulan işlerin eski kuralları burada değerlendirilmez.</p>
        </div>
      </>}
    </div>
  </details>
}
