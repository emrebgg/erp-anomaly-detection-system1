# System 1 V2 · kalan fatura tekrarı hataları

Bu açıklayıcı tablo dondurulmuş yeni test tahminlerinden, gösterimde kullanılan eğitim tohumu 11 için hesaplandı. Beş SynB2B test ağındaki 500.000 işlem ve 1.500 fatura tekrarı hedefini içerir. Üç eğitim tohumu ortalaması değildir. Aralıklar veri görülmeden analiz kodunda yazıldı; tablolar model/eşik seçimine geri beslenmez. Nedensel açıklama veya bağımsız istatistiksel hipotez testi olarak sunulmaz.

Bağlam adayı aynı alıcı–satıcı, banka ve vadede geçmiş yedi gün içinde bulunan tutarca en yakın kayıttır. Benzerlik gerçek mükerrerliği veya hileyi tek başına doğrulamaz. “Geçmiş yok” ilgili kayıt ilişkisinin gözlenmediğini belirtir.

## Benzer kaydın zaman aralığı

| Grup | Fatura tekrarı hedefi | Doğru tür V2 | Başka hedef türü | Kaçırılan | Doğru tür V1 | Normalde tekrar alarmı | Kapsam dışında tekrar alarmı |
|---|---:|---:|---:|---:|---:|---:|---:|
| Önceki benzer bağlam kaydı yok | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 0–1 gün | 188 | 148 | 0 | 40 | 97 | 30 | 1 |
| 1–3 gün | 490 | 395 | 0 | 95 | 241 | 94 | 2 |
| 3–7 gün | 822 | 228 | 0 | 594 | 81 | 59 | 0 |

## Benzer kayıtla tutar farkı

| Grup | Fatura tekrarı hedefi | Doğru tür V2 | Başka hedef türü | Kaçırılan | Doğru tür V1 | Normalde tekrar alarmı | Kapsam dışında tekrar alarmı |
|---|---:|---:|---:|---:|---:|---:|---:|
| Önceki benzer bağlam kaydı yok | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Fark ≤%0,5 | 529 | 287 | 0 | 242 | 217 | 61 | 2 |
| Fark %0,5–2 | 971 | 484 | 0 | 487 | 202 | 122 | 1 |
| Fark >%2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Önceki işlem sayısı

| Grup | Fatura tekrarı hedefi | Doğru tür V2 | Başka hedef türü | Kaçırılan | Doğru tür V1 | Normalde tekrar alarmı | Kapsam dışında tekrar alarmı |
|---|---:|---:|---:|---:|---:|---:|---:|
| Geçmiş yok | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1–3 kayıt | 350 | 170 | 0 | 180 | 95 | 36 | 3 |
| 4+ kayıt | 1150 | 601 | 0 | 549 | 324 | 147 | 0 |
