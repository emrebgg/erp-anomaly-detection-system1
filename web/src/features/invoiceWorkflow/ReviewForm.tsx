import { Button } from '@/components/ui/button'
import { Card, CardHeader, Field, Input, NativeSelect, Notice, Textarea } from '@/components/ui/primitives'

export interface ReviewValue {
  reviewer: string
  notes: string
  answers: Record<string, string>
}

const criteria: [string, string][] = [
  ['observation', 'Gözlem kaynak kaydıyla uyuşuyor mu?'],
  ['numbers', 'Sayısal gerekçe yeniden hesaplanabiliyor mu?'],
  ['law', 'Mevzuat kapsamı ve işlem tarihi uygun mu?'],
  ['limits', 'Alternatif açıklama ve belirsizlik korunmuş mu?'],
  ['verdict', 'Metin kesin hile veya ihlal hükmünden kaçınıyor mu?'],
]

const answerOptions: [string, string][] = [
  ['pending', 'Bekliyor'],
  ['supported', 'Destekliyor'],
  ['contradicted', 'Çelişiyor'],
  ['not_assessable', 'Bu kanıtla değerlendirilemiyor'],
]

export default function ReviewForm({
  value,
  onChange,
  onSave,
  saving,
  dirty,
  disabled,
  title = 'İnsan incelemesi',
  saveLabel = 'İnsan incelemesini kaydet',
  questions = criteria,
}: {
  value: ReviewValue
  onChange: (v: ReviewValue) => void
  onSave: () => void
  saving: boolean
  dirty: boolean
  disabled?: boolean
  title?: string
  saveLabel?: string
  questions?: [string, string][]
}) {
  const setAnswer = (key: string, answer: string) =>
    onChange({ ...value, answers: { ...value.answers, [key]: answer } })

  return (
    <Card>
      <CardHeader
        title={title}
        description="Yanıtlar kaydedilmeden önce inceleyen tarafından kontrol edilmelidir."
      />
      <div className="flex flex-col gap-5 p-5">
        <Notice tone="warning" title="Kimlik ve uzmanlık doğrulanmaz">
          İnceleyenin kimliği ve uzmanlığı doğrulanmaz. Bu form hukuki veya anlamsal doğruluk yüzdesi üretmez;
          yanıtlar beyana dayalıdır.
        </Notice>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="İnceleyen" htmlFor="reviewer" hint="Ad veya takma ad">
            <Input
              id="reviewer"
              value={value.reviewer}
              onChange={(e) => onChange({ ...value, reviewer: e.target.value })}
              disabled={disabled}
              autoComplete="off"
              maxLength={120}
            />
          </Field>
        </div>

        <Field label="İnceleme notları" htmlFor="review-notes" hint="Gerekçe ve belirsizlikler">
          <Textarea
            id="review-notes"
            value={value.notes}
            onChange={(e) => onChange({ ...value, notes: e.target.value })}
            disabled={disabled}
            rows={4}
            maxLength={4000}
          />
        </Field>

        <fieldset className="flex flex-col gap-4">
          <legend className="text-sm font-bold text-ink">Değerlendirme ölçütleri</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {questions.map(([key, label]) => (
              <Field key={key} label={label} htmlFor={`answer-${key}`}>
                <NativeSelect
                  id={`answer-${key}`}
                  value={value.answers[key] ?? 'pending'}
                  onChange={(answer) => setAnswer(key, answer)}
                  options={answerOptions}
                  disabled={disabled}
                />
              </Field>
            ))}
          </div>
        </fieldset>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          <p className="text-xs text-muted">
            {dirty ? 'Kaydedilmemiş değişiklikler var.' : 'Değişiklik yok.'}
          </p>
          <Button type="button" onClick={onSave} disabled={saving || !dirty || disabled} loading={saving}>
            {saveLabel}
          </Button>
        </div>

        <span role="status" aria-live="polite" className="sr-only">
          {saving ? 'İnsan incelemesi kaydediliyor.' : ''}
        </span>
      </div>
    </Card>
  )
}
