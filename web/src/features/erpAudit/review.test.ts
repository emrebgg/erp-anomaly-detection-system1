import { describe, expect, it } from 'vitest'
import { parseAmount } from './review'

describe('erp audit amount filter', () => {
  it('parses Turkish and plain amounts', () => {
    expect(parseAmount('1.250.000,50')).toBe(1250000.5)
    expect(parseAmount('250.000')).toBe(250000)
    expect(parseAmount('1250000.5')).toBe(1250000.5)
    expect(parseAmount('')).toBeNull()
    expect(parseAmount('abc')).toBeNull()
    expect(parseAmount('-5')).toBeNull()
  })
})
