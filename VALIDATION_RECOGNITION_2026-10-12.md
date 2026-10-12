# 12 Ekim 2026 — türlendirilmiş System 1 kontrolleri

İstatistiksel kuyruğu büyütmenin yanı sıra, tanımlı kayıt/süreç sapması için tür, gözlenen/beklenen koşul ve kaynak olay kimliği üreten ayrı bir katman eklendi. LLM/System 2 kullanılmadı. Kaynak ve metrik kapsamı: [ANOMALY_RECOGNITION.md](ANOMALY_RECOGNITION.md).

## Gerçek kaynak ve sonuç

| Kaynak | Tam tarama | Türlendirilmiş kaynak çıktısı |
|---|---:|---|
| SAP SALT tamamlanmış satış görüntüsü | 500.908 sipariş / 2.319.540 kalem | Tanımlı PK/FK/kalem-numarası kısıtlarında 0 bulgu; mevcut 9.555 istatistiksel adayın gerçekliği hâlâ bilinmiyor |
| BPI 2019 satın alma olay günlüğü | 251.734 kalem / 1.595.923 olay | 16 gözlenen sıra sapması ve 663 inceleme sinyali; toplam 679 farklı kalem |

Örnek gerçek kayıt: `2000013508_00001`, zorunlu mal kabul `2018-08-17T07:43Z`, fatura kapatma `2018-06-14T13:01Z`. Kaynak olay `:12` / `:11` gösterilir. BEFORE kategorisi faturanın mal kabulden önce gelmesine izin verir; fatura kapatma ile zorunlu mal kabul ilişkisi ayrı kontrol edilir. Bu kayıt süreç sırası bulgusudur, doğrulanmış hile değildir.

Eksik fatura/mal kabul olayları gerçek kaynakta kesin yokluk sayılmadı (`trace_complete=False`). Tekrar/iptal/değişiklik, eşzamanlılık ve eksik sipariş başlangıcı belirsizliğe göre ayrıldı. Beklenen sırada yinelenen olaylar sırf tekrar oldukları için kuyruk üretmez. Kaynak belgelerde fatura kimliği ve tam ERP geçmişi olmadığından ilişkisel/hukuki doğrulama tamamlanmış değildir.

## Kontrollü değerlendirme

| Deney | Payda | TP / FP / FN / TN | Doğru tür |
|---|---:|---:|---:|
| SALT kaynak kısıtlarının tam-paket müdahaleleri | 3.520 paket / 2.400 farklı kaynak sipariş | 1.120 / 0 / 0 / 2.400 | 3.520/3.520 |
| BPI v3 sonraki dönem | 530 farklı kalem | 60 / 0 / 0 / 470 | 530/530; 78 beklenen kodun 78'i |

Yüzde 100 kontrollü sonuç, tanımlı doğrudan kuralların mekanizma testidir. Gerçek şirket hilesinde yüzde 100 başarı iddiası yapılmaz; gerçek precision/recall `null`. BPI'de fatura-mal kabul sırası müdahalesi yalnız 1 test örneği, geliştirmede kullanılmayan fatura kaldırma türü 24 örnektir. Kaynak/development belgeleri ayrıdır, fakat önceki v1 sonuçları görüldüğünden yeni kör test iddiası yoktur. Örneklerin gerçek ticari normal/hile etiketleri bağımsız uzmanlarca verilmedi.

## Bütünlük ve yeniden üretim

- SALT aktif deney kimliği: `ab5546ebdde08c1749784c6013f0f6049113627c6141a3addcfc65c9270d27a7`.
- BPI aktif deney kimliği: `c4b7213383525ee90af8d5970d297b27c1e04bda859ccf2c64247ff284f5b502`.
- Plan, seed, kaynak ve kod SHA değerleri sonuçtan önce kaydedildi; tahminler/etiketler ayrı çıktı dosyalarında.
- BPI v3 yayıncı XES, normalizasyon ve analiz kimliğine; çıkarım/örnekleme dahil sekiz kod dosyasına bağlıdır.
- V1 dosyaları ve kaynak kodu korundu. V2 değerlendirme öncesi taslaktır; sonucu yoktur. V3, kural geçerliliği ve protokol bağımlılıkları düzeltilerek yeni klasörde üretildi.
- Muhasebe, SALT v2 ve BPI sıralama modelleri değiştirilmedi; yeni deney mevcut adayları veya denetçi kararlarını değiştirmez.
- Gerçek BPI taraması yalnız beş vaka alanı ve dört olay alanını kullanır; tam ERP belgesi incelemesi değildir. Alanlar kapsam belgesinde listelenir.

## Test kaydı

İlgili API, kaynak doğrulama, sıralama hizmeti ve türlendirme regresyonlarında **132 test geçti, 267,15 saniye**. Bu hedef paket önceki 224-test tam paketiyle örtüşür; sayılar toplanmaz. Son API/arayüz düzenlemeleri ayrıca hedef testler ve gerçek tarayıcı akışlarıyla doğrulanır. Büyük gerçek veri/model çıktıları Git'e dağıtılmadığından GitHub CI veri olmayan koşulda çalışır; yerel gerçek-artefakt kontrollerine eşit değildir.

API bozuk/eksik deney dosyası için 503 verir; bulunmayan kaynak için 404. Kaynak sorgusu eski aday kuyruğuna bağlı değildir. Kontrol bütün kalem/olayları kullanır; ham kaynak önizlemesi toplamıyla birlikte sınırlanır. Kör uzman paketlerine skor veya yeni türlendirme bilgisi eklenmedi.

Son API/servis/freeze/süreç kontrollerinde **30 test geçti**; ardından dış ERP geçmişi belirsizliğini açık çıkarım bağlamına bağlayan API kontrollerinde **7 test tekrar geçti**. Bunlar 132-test paketiyle örtüşür; toplam test sayısına eklenmez. Arayüz build/lint geçti (üç mevcut Fast Refresh uyarısı). `npm run smoke:recognition -- http://127.0.0.1:8000` gerçek artefaktlarla: kontrollü hata ve değişmemiş eş örnek, 16 gerçek kaynak sapması, tam 13-olay kaynak izi, aşırı sayısal anahtarda 404, karar yazımı olmaması doğrulandı. `npm run smoke:safe -- http://127.0.0.1:8000` yerel mock akışları geçti; gerçek denetçi kararı yazılmaz. BPI türlendirme servisi, ayrı sıralama modelinin bulunmasını gerektirmez.
