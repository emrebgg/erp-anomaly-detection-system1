import type { PerformanceMetrics, PerformanceOutcome, PerformanceView } from '@/lib/api/library'
import { fmt } from '@/lib/format'
import { toCsv } from '@/lib/tsv'

export const metricDefinitions = [
  {
    key: 'precision',
    label: 'Kesinlik',
    term: 'Precision',
    explanation: 'İşaretlenen kayıtların kaçının kaynakta hedef etiketli olduğu.',
    formula: 'TP / (TP + FP)',
  },
  {
    key: 'recall',
    label: 'Yakalama',
    term: 'Recall',
    explanation: 'Kaynakta hedef etiketli kayıtların kaçının bulunduğu.',
    formula: 'TP / (TP + FN)',
  },
  {
    key: 'f1',
    label: 'F1',
    term: 'F1',
    explanation: 'Kesinlik ve yakalamanın harmonik ortalaması.',
    formula: '2TP / (2TP + FP + FN)',
  },
  {
    key: 'balanced_accuracy',
    label: 'Dengeli doğruluk',
    term: 'Balanced accuracy',
    explanation: 'Hedef ve normal sınıfın yakalanmasına eşit ağırlık verir.',
    formula: '(TP / (TP + FN) + TN / (TN + FP)) / 2',
  },
  {
    key: 'accuracy',
    label: 'Genel doğruluk',
    term: 'Accuracy',
    explanation: 'Bütün etiketli değerlendirme kararlarının doğru olan bölümü.',
    formula: '(TP + TN) / (TP + FP + TN + FN)',
  },
  {
    key: 'average_precision',
    label: 'Sıralama başarımı',
    term: 'Average precision',
    explanation: 'Skor sıralamasının kesinlik ve yakalama özeti; tek bir karar eşiğine bağlı değildir.',
    formula: 'Her yakalama artışındaki kesinliğin ağırlıklı toplamı',
  },
  {
    key: 'false_positive_rate',
    label: 'Yanlış alarm oranı',
    term: 'False positive rate',
    explanation: 'Normal etiketli kayıtların kaçının yanlış işaretlendiği. Düşük olması iyidir.',
    formula: 'FP / (FP + TN)',
  },
  {
    key: 'false_negative_rate',
    label: 'Kaçırma oranı',
    term: 'False negative rate',
    explanation: 'Hedef etiketli kayıtların kaçının kaçırıldığı. Düşük olması iyidir.',
    formula: 'FN / (FN + TP)',
  },
] as const
export type MetricKey = (typeof metricDefinitions)[number]['key']
export const percent = (v: string | number | null | undefined) => {
  if (v == null || v === '' || !Number.isFinite(Number(v)) || Number(v) < 0 || Number(v) > 1) return '—'
  return `%${fmt.num(Number(v) * 100)}`
}
export const outcomes: Record<PerformanceOutcome, { title: string; hint: string }> = {
  tp: { title: 'Bulunan hedef', hint: 'Hedef etiketli; model işaretledi.' },
  fn: { title: 'Kaçırılan hedef', hint: 'Hedef etiketli; model işaretlemedi.' },
  fp: { title: 'Yanlış alarm', hint: 'Normal etiketli; model işaretledi.' },
  tn: { title: 'Doğru ayrılan normal', hint: 'Normal etiketli; model işaretlemedi.' },
}
export const sourceKinds: Record<string, string> = {
  real_public: 'Gerçek kaynak',
  synthetic_publisher: 'Yayıncı sentetik',
  simulation: 'Simülasyon',
  developer_synthetic: 'Geliştirici örneği',
}
const modelLabels: Record<string, string> = {
  ExtraTrees: 'Extra Trees · dengeli',
  ExtraTreesUnweighted: 'Extra Trees · sınıf ağırlığı yok',
  ExtraTreesRegularized: 'Extra Trees · geniş yaprak',
  RandomForestBalanced: 'Random Forest · dengeli',
  HistGradientBoosting: 'HistGradientBoosting · dengeli',
  HistGradientBoostingUnweighted: 'HistGradientBoosting · sınıf ağırlığı yok',
  HistGradientBoostingRegularized: 'HistGradientBoosting · düzenlenmiş',
  LightGBMUnweighted: 'LightGBM · sınıf ağırlığı yok',
  LightGBMBalanced: 'LightGBM · dengeli',
  XGBoostUnweighted: 'XGBoost · sınıf ağırlığı yok',
  XGBoostSqrtBalanced: 'XGBoost · karekök sınıf ağırlıklı',
  MeanUnweighted: 'Extra Trees + HistGradientBoosting · ağırlıksız',
  MeanEnsemble: 'Extra Trees + HistGradientBoosting',
  HybridGBDTEnsemble: 'LightGBM + HistGradientBoosting + Extra Trees',
  NormalOnlyIsolationForest: 'Isolation Forest · normal kayıtlarla',
}
export const modelName = (name?: string) => modelLabels[name ?? ''] ?? name ?? 'ML puanı yok'
export function performanceCsv(view: PerformanceView) {
  return toCsv([
    [
      'Kaynak',
      'Kaynak türü',
      'Aile',
      'Model',
      'Ölçüm durumu',
      'Etiketli değerlendirme',
      ...metricDefinitions.map((m) => `${m.label} (%)`),
      'TP',
      'FP',
      'TN',
      'FN',
      'Neden',
      'Çalışma kimliği',
      'Analiz SHA-256',
    ],
    ...view.datasets.map((d) => [
      d.source.name,
      sourceKinds[d.source.kind] ?? d.source.kind,
      d.source.family_id,
      modelName(d.model.method),
      d.measurement_state,
      d.metrics?.labeled_scored_cases,
      ...metricDefinitions.map((m) =>
        d.metrics?.[m.key] == null
          ? null
          : (Number(d.metrics[m.key]) * 100).toLocaleString('tr-TR', {
              maximumFractionDigits: 6,
              useGrouping: false,
            }),
      ),
      d.metrics?.tp,
      d.metrics?.fp,
      d.metrics?.tn,
      d.metrics?.fn,
      d.reason,
      view.run_id,
      d.analysis_sha256,
    ]),
  ])
}
export function defaultOutcome(metrics?: PerformanceMetrics | null): PerformanceOutcome {
  return metrics?.fn ? 'fn' : metrics?.fp ? 'fp' : metrics?.tp ? 'tp' : 'tn'
}
