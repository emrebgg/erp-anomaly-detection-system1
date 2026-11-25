import { describe, expect, it } from 'vitest'
import { defaultOutcome, metricDefinitions, percent, performanceCsv } from './performanceView'
import type { PerformanceMetrics, PerformanceView } from '@/lib/api/library'

describe('honest performance display', () => {
  it('distinguishes zero, undefined and invalid rates', () => {
    expect(percent(0)).toBe('%0')
    expect(percent('0.876404494382')).toBe('%87,64')
    for (const n of [null, undefined, '', 'NaN', -1, 2]) expect(percent(n)).toBe('—')
  })
  it('shows missed records first and preserves no-alarm explanations', () => {
    expect(defaultOutcome({ fn: 2, fp: 9 } as PerformanceMetrics)).toBe('fn')
    expect(defaultOutcome({ fn: 0, fp: 9 } as PerformanceMetrics)).toBe('fp')
    expect(metricDefinitions.map((m) => m.key)).toContain('balanced_accuracy')
    expect(metricDefinitions.find((m) => m.key === 'false_positive_rate')?.formula).toBe('FP / (FP + TN)')
  })
  it('exports all source states and keeps absent measurements empty', () => {
    const view = {
      run_id: 'run',
      datasets: [
        {
          source: { name: '=publisher', kind: 'real_public', family_id: 'one' },
          model: {},
          measurement_state: 'no_labels',
          metrics: null,
          reason: 'Etiket yok',
          analysis_sha256: null,
        },
      ],
    } as unknown as PerformanceView
    const csv = performanceCsv(view)
    expect(csv).toContain("'=publisher")
    expect(csv).toContain('Etiket yok')
    expect(csv).not.toContain('NaN')
    expect(csv).not.toContain('%100')
  })
  it('exports Turkish decimal percentages without grouping', () => {
    const view = {
      datasets: [{ source: { name: 'Test' }, model: {}, metrics: { accuracy: '0.876404494382' } }],
    } as unknown as PerformanceView
    const csv = performanceCsv(view)
    expect(csv).toContain('87,640449')
    expect(csv).not.toContain('87.640449')
  })
})
