import { describe, expect, it } from 'vitest'
import { proseWarnings } from './proseWarnings'

const codes = (t: string) => proseWarnings(t).map((w) => w.code)

describe('proseWarnings', () => {
  it('flags a day count printed with a Turkish thousands separator', () => {
    expect(codes('Fatura ile ödeme arasında 20.000 gün geçmiştir.')).toEqual(['number'])
    expect(codes('Bekleme 3.000 gün sürdü.')).toEqual(['number'])
    expect(codes('Tutar 800.366,00 TRY ve 1.172.529 TRY.')).toEqual([])
  })
  it('flags definite verdicts the sealed pattern list misses, even after the mandatory opener', () => {
    expect(
      codes('Hükmün bütün koşulları asıl belgelerle doğrulanırsa, işlemin mevzuata aykırı olduğu açıktır.'),
    ).toEqual(['verdict'])
    expect(codes('Bu durum kamu zararı oluşturmaktadır.')).toEqual(['verdict'])
    expect(codes('Kayıtta ihlal izi görülüyor.')).toEqual(['unhedged'])
  })
  it('accepts hedged sentences and quoted rule text', () => {
    expect(codes('Belge yokluğu tek başına ihlal olarak değerlendirilemez.')).toEqual([])
    expect(codes('Mevzuata aykırı olup olmadığı asıl belgelerle doğrulanmalıdır.')).toEqual([])
    expect(codes('Alımların kısımlara bölünmesi yasaktır.')).toEqual([])
    expect(proseWarnings(null)).toEqual([])
  })
})
