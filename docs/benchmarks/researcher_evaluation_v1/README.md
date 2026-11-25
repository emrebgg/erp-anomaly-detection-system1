# Araştırmacı kontrolü v1 — gerçek çalışma kanıtları

12 Kasım 2026. Donmuş 100 bin işlem taraması:
`dfd688a1-57ff-48c6-9aac-99776e2b71c5`.

- `execution-proof.json`: özgün girdi/skorlar, sabit seçim, 40 gerçek yanıt,
  kontrol kapsamı, 17 işaret, eski 3 yanıt ve 3 dosya/7 olayın korunması.
- `sample-manifest.json`: önceden kaydedilmiş seçim kuralına göre 10 TP,
  10 FP, 10 FN, 10 TN. Bu kanıt dosyası etiketleri içerir; arayüzün
  başlangıç görünümü ve varsayılan indirmesi bunları gizler. Bilimsel körlük
  iddiası yoktur.
- `sample-actual-receipts.json`: 40 özgün yerel model isteği/yanıtı,
  gerçek model kimliği, süre ve yanıt kimlikleri. Etiketler model isteğine girmez.
- `automatic-checks.json`: 1.571 dosyanın tüm kontrol sonuçları. Metni
  olmayan 1.528 dosya başarılı gerekçe olarak sayılmaz.
- `source-browser.json`, ekran görüntüleri: gerçek Edge üzerinde dört
  genişlik, gizli etiketler, eşik altı örnek, indirme ve yeniden açma.
- `checks.json`: 105 ilgili Python testi, 71 arayüz testi, lint ve derleme.
- `workers.json`: ücretsiz yardımcıların sonucu; zaman aşımına uğrayan
  test yazma/inceleme işleri tamamlanmış değerlendirme sayılmadı.

Önceki kütüphane ölçümlerinin girdi/model/başarı değerleri korunur.
Eski `performance-before.json` anlık görüntüsünden farklı olan tek kaynak
sayacı (`synb2b`: 1 yerine 2 LLM çağrısı), kanıtta ayrıca yazılır; tüm raporun
bayt bayt aynı olduğu iddia edilmez. Bu ayrı kütüphane sayacı 43 canlı fatura
yanıtıyla birleştirilmez.

Araştırmacı formu henüz doldurulmadı. Uzman onayı, bağımsız gerçek şirket
doğrulaması, hukuk veya anlam doğruluğu yüzdesi bulunmuyor.
V16 taşınabilir paket doğrulandı: 8.352 arşiv üyesi, kaynakla eşleşen 225
çalışma/arayüz/model dosyası; kullanıcı veritabanı veya özel anahtar yok.
`package-verification.json`, `package-source-equality.json`, `native-checks.json`
ve `native-browser.json` sonuçları taşır. Python 3.14.10 ve CatBoost kurulmadan
saklanan 100 bin skor yeniden hesaplandı; 40 gerekçe açıldı, form saklama ve
etiket açma izole kopyada denendi. Bu denemede yeni LLM isteği gönderilmedi.
Asıl incelemede etiketler gizli ve araştırmacı formları bekliyor kaldı.

Paket kendi son ZIP kimliğini içinde taşıyamadığından son paket ve native
kontrol kanıtları mühürlemeden sonra bu depo klasörüne eklendi; ZIP içindeki
kanıtlar mühürleme öncesi anlık görüntüdür.
