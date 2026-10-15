# IEEE recall doğrulaması · 15 Ekim 2026

İki sürüm tamamlandı; toplam **10 sınıflandırıcı fit'i**, her sürümde beş model ve iki sabit birleşim. Veri gerçek Vesta e-ticaret işlemidir; ERP/mevzuat doğrulaması değildir. LLM/API anahtarı kullanılmadı.

## Sonuç ve kapsam

| Sürüm / politika | Precision | Recall | TP / FP / FN |
|---|---:|---:|---|
| V1 · ilk bağımsız test · ana politika | %74,97 | %39,62 | 1.273 / 425 / 1.940 |
| V2 · görülen dönemde geliştirme · ana politika | %71,38 | %53,87 | 1.731 / 694 / 1.482 |
| V2 · yüksek precision hedefli politika | %84,00 | %43,48 | 1.397 / 266 / 1.816 |
| V2 · yüksek recall hedefli politika | %15,55 | %85,56 | 2.749 / 14.931 / 464 |

V2 ana recall artışı **14,25 yüzde puan**, **458 ek pozitif**; bedeli **269 ek yanlış alarm**. Precision/recall birlikte %90 hedefi sağlanmadı. Politika adları doğrulamadaki hedeflerdir; son dönemde garanti değildir. V2 yeni kör test olarak sunulmaz. Yöntem, bütün sayılar ve sınırlamalar [deney raporunda](IEEE_RECALL_EXPERIMENTS.md).

## Gerçek kaynak ve modeller

- Resmî OpenML Parquet, metadata kimliği/boyutu/şeması/etiketleriyle kontrol edildi; 590.540 satır, 20.663 pozitif. Yerel SHA alım kaydıdır; ARFF MD5'i Parquet checksum'u diye kullanılmadı.
- Sabit zaman ayrımı: 414.394 eğitim, 83.534 doğrulama, 92.427 değerlendirme. 185 önceki tekrar çıkarıldı; bölümler arasında tam girdi grubu kesişimi sıfır.
- Her iki sürümde **89.214 değerlendirme negatifi** ve 3.213 pozitif korundu. Negatif azaltma veya SMOTE yok.
- V1 ve V2'nin gerçek artifact kontrolleri ayrı ayrı **dörder test geçti**. V2 dört test **124,92 saniye** sürdü. Bunlar kaynak ayrımı ve şema/örnek dönüşümünün yanında **beş modelin bütün doğrulama ve son dönem tahminlerini** yeniden üretir; yedi skor, tüm üç politika/model seçimleri, eşikler ve metrikler tekrar hesaplanır.
- Yeni özellik/öğrenici/pipeline/devam/servis/API ve recall politikası testlerinin birleşik koşusu: **209 geçti** (16,44 saniye). Aggregate metadata testleri ayrıca **2 geçti**. Bu kapsamlar ve ayrı servis denemeleri tek koşunun test sayısı gibi toplanmaz.
- Özellik fit'i, model fit'i ve politika seçiminin test dönüşümünden önce dondurulduğu küçük veri testiyle doğrulandı. V2'nin ilk modelinden önce görülen dönem kapsamı planda kaydedildi.
- GPU gerçek küçük fit kontrolü geçti. CatBoost GPU, LightGBM CPU kullanıldı. V2 çalışma seti yaklaşık 9 GB iken yaklaşık 11 GB boş fiziksel RAM ölçüldü; kaynaklarda değişiklik gerekmedi.

## Gerçek Edge

Her sürümde `npm run smoke:ieee -- http://127.0.0.1:8000 --version=v1|v2 --screenshots`:

- Üç politika için 12 ve yedi aday için 28: **40 sonuç listesi**.
- Yedi API kanıtı ve üç UI akışı: **10 işlem kanıtı**, API'de **15 native TreeSHAP bileşeni**.
- Skor/karar/etiket, tüm negatiflerin paydası, bileşen katkı toplamı ve sigmoid skor eşitliği kontrol edildi.
- 390 px görünüm, mod/aday değişiminde eski kanıt temizliği, kontrollü 503'te metrik/kanıt gizleme ve toparlanma geçti.
- V2 rapor/örnek/kanıt yanıtlarında `prior_test_seen=true`, `independent_test=false` ve görülen dönem açıklaması doğrulandı.
- Sürüm başına **48 doğrudan API GET**, **0 tarayıcı hatası**, **0 GET dışı istek**.

Görseller `outputs/playwright/ieee-v1` ve `ieee-v2` altında incelendi. `npm run build` geçti; lint yalnız önceki üç Fast Refresh uyarısını verdi. Ham veri, model ağırlıkları ve satır tahminleri Git'e eklenmedi.

İlk kaynak commit'i `b91b814` için [tüm CI](https://github.com/Wrindzler/erp-anomaly-detection-system1/actions/runs/38735363274) geçti: **918 passed, 145 skipped, 1 önceki uyarı**. CI ham veri/ağırlık içermediği için gerçek artifact testleri atlanır; yukarıdaki yerel koşular bu eksiği ayrıca kontrol etti. V2 aggregate metadata eklenince metadata kontrolü de iki sürüm için çalışır.

## Yeniden üretme sınırı

GPU CatBoost bit düzeyinde deterministik değildir. Bu koşunun modelleri, kodu, ortamı ve verisi hash'le sabittir; başka donanımdaki yeniden fit'in byte eşitliği vaat edilmez. V2 geliştirme sonucundan bağımsız şirket/dönem başarısı çıkarılamaz. Yeni kör etiketli veriyle tekrar değerlendirme gerekir. ERP pilotundaki 18 pozitif belgenin desteği bu ödeme etiketleriyle artırılmış sayılmaz.
