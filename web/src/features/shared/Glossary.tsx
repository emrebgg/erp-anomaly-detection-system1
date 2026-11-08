import type { ReactNode } from 'react'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/overlay'
import { cn } from '@/lib/cn'

export const GLOSSARY: Record<string, { term: string; text: string }> = {
  inceleme_adayi: {
    term: 'İnceleme adayı',
    text: 'Kayıtlarda, ilgili kontrolün koşullarını karşıladığı için incelenmesi önerilen işlem. Kesin ihlal veya hukuki karar değildir.',
  },
  kosullu: {
    term: 'Koşullu aykırılık şüphesi',
    text: 'Kapsam, tarih ve belge koşulları doğrulanırsa ilgili hükümle çelişebilecek bir işaret. Doğrulanmadıkça şüphe olarak kalır.',
  },
  baglam: {
    term: 'Yalnız bağlam sağlayan hüküm',
    text: 'Bulguyu anlamaya yardım eden, ancak tek başına aykırılık dayanağı olmayan hüküm.',
  },
  dayanak_eksik: {
    term: 'Hukuki dayanak tamamlanmadı',
    text: 'Bulgu ile hüküm arasında bağlantı için gerekli kapsam, tarih veya belge bilgisi eksik.',
  },
  cekimser: {
    term: 'Çekimser',
    text: 'Veri belirsiz olduğunda model veya kural sonuç üretmekten kaçınır; eksik bilgi tamamlanınca yeniden değerlendirilir.',
  },
  tamlik: {
    term: 'Tamlık beyanı',
    text: 'İlgili tablodaki kayıtların eksiksiz aktarıldığına dair kullanıcı beyanı. Beyan yoksa eksik kayıt olumsuz kanıt sayılmaz.',
  },
  kaynakli: {
    term: 'Kaynaklı gerekçe',
    text: 'Yalnız hesaplanan olgulara ve seçili resmî metne dayanan, kaynak gösteren açıklama. Model metni hukuk onayı değildir.',
  },
  kesit: {
    term: 'Tarih kesiti',
    text: 'Yıllık alım sınırı incelemesinde harcamaların, ödeneklerin ve görüşlerin belirli bir gün itibarıyla değerlendirildiği nokta.',
  },
  kalibrasyon: {
    term: 'Kalibrasyon başlangıcı',
    text: 'Geçmiş süreçlerin öğrenme ve eşik ayarlama bölümlerini ayıran tarih. Bütün geçmiş, incelenen dönemden önce bitmelidir.',
  },
  mutabakat: {
    term: 'Mutabakat',
    text: 'Banka hareketleri ile ERP ödeme ve fatura kayıtlarının tutar, taraf ve bağlantı yönünden karşılaştırılması.',
  },
}

export function Term({ id, children, className }: { id: keyof typeof GLOSSARY | string; children?: ReactNode; className?: string }) {
  const g = GLOSSARY[id]
  if (!g) return <>{children}</>
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button type="button" className={cn('cursor-help underline decoration-brass/50 decoration-dotted underline-offset-4 hover:text-ink', className)}>
          {children ?? g.term}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-72">
        <p className="eyebrow">Sözlük</p>
        <p className="mt-1 font-semibold text-ink">{g.term}</p>
        <p className="mt-1.5 text-sm leading-relaxed text-muted">{g.text}</p>
      </PopoverContent>
    </Popover>
  )
}
