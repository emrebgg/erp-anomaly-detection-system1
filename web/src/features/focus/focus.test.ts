import { describe, expect, it } from 'vitest'
import type { EvidencePack } from '@/lib/api/focus'
import { f, logit, sigmoid, waterfall } from './focus'

const pack = {
  decision: { bias: -9.04, log_odds: 6.28 },
  factors: [
    { id: 'F1', label: 'V14 (anonim bileşen)', contribution: 3.91, value_text: '-4,70', comparison: 'x' },
    { id: 'F2', label: 'V4 (anonim bileşen)', contribution: -1.0, value_text: '2,40', comparison: 'y' },
  ],
  other_contribution: 12.41,
} as unknown as EvidencePack

describe('focus waterfall', () => {
  it('chains contributions from the base risk to the score', () => {
    const steps = waterfall(pack)
    expect(steps.map((s) => s.kind)).toEqual(['base', 'up', 'down', 'other', 'total'])
    for (let i = 1; i < steps.length - 1; i++) expect(steps[i].start).toBeCloseTo(steps[i - 1].end)
    expect(steps.at(-1)!.end).toBeCloseTo(6.28)
  })

  it('converts between probability and log-odds', () => {
    expect(sigmoid(logit(0.074))).toBeCloseTo(0.074)
    expect(f.signed(-1.5)).toBe('−1,50')
    expect(f.prob(0.00012)).toBe('%0,012')
    expect(f.prob(0.5)).toBe('%50,0')
  })
})
