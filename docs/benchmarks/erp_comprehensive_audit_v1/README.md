# 13 Kasım ERP denetimi: kaynak ve gerçek model kanıtları

Bu dizin yeni bir doğruluk benchmark'ı değildir. `saved-rag-v3.json`,
13 Kasım 2026'da sentetik onay/fiyat araştırması kaydında gerçek yerel
Gemma çağrısından sonra uygulamanın kaydettiği özgün dosyadır. İstek,
ham yanıt, çıktı, kaynaklar ve kapsam kapıları snapshot içinde korunur.
Araştırmacı/uzman görüşü üretilmedi.

- `real-model-summary.json`: bir gerçek kabul edilmiş yanıt; kaydetme,
  yeniden açma ve rapor kabulü. Hukuk/anlam doğruluğu onayı yok.
- `frozen-engine.json`: bu kayıt hazırlanırken kullanılan hesaplayıcının
  kimliği ve 259 dosyalı, 23.363.122 baytlık sabit okuyucu arşivi.
- `official-report.json`, `official-excerpts.json`: altı resmî belgenin
  yeniden indirme ve seçili alıntı karşılaştırması. Dosyalar mevcut
  korpusla aynı; bütün yayın/değişiklik zinciri doğrulanmış değil.
- `gazette-access.json`: 2–13 Kasım ana dizinleri ve aylık dizinde yerel
  HTTPS bağlantı hataları. TLS doğrulaması kapatılmadı. Web aracında bazı
  günlerin görülebilmesi bu boşluğu bütünlüklü biçimde kapatmadı.
- `final-saved-rag-v3.json`, `final-model-summary.json`: ödeme ve metin
  düzeltmelerinden sonraki motorla ikinci gerçek RAG yanıtı; 45,27 saniye.
  Kaydetme, yeniden açma ve rapor aynı kaldı.
- `final-library-receipt.json`: aynı son kodun kütüphane yazım yolunda
  üçüncü gerçek model çağrısı; tek deneme, 9,36 saniye, yalnız `TR-DT-4`.
- `final-bank-api.json`: farklı/boş ters referansında çekimserlik,
  alacak→alacak bağının reddi ve eski model kaydının korunması.
- `artifact-manifest.json`: JSON ve JUnit kanıtlarının SHA-256 değerleri.
- `readiness-final.json`: gerçek Excel/not/yedek ve 12 ekran/dört
  genişlik kontrolü. Sayfa hatası ve dış istek sıfır.
- `legal-scope-api.json`: uygun geçmiş tarihte getirme; yabancı kurum,
  bilinmeyen kurum ve doğrulanmış tarih dışındayken çekimserlik.
- `process-flow-before-guard.json`, `process-flow-summary.json`: 30
  öğrenme ve 20 kalibrasyon sürecinden iki hedefe gerçek model/süreç
  incelemesi; olağan hedef eşik altında, uzun/tekrarlı hedef üstünde.
- `process-post-guard-saved.json`, `process-post-guard-summary.json`:
  ayrı dalda paylaşılan süreç korumasıyla iki gerçek yerel yanıt.
  Kaynaklı iş akışı yalnız `TR-5018-33`; ML yalnız olgusal açıklama.
- `process-prose-validation.json`, `process-prose-tests.xml`: bu ayrı
  dalın 56 testlik doğrulaması ve kullanılan kaynak dosyalarının kimliği.
- `regression-base-validation.json`, `regression-base-tests.xml`:
  `e07bbd3` / `a7158c8d...` üzerinde genel koşu; 3.575 geçti, 1 koşullu
  atlandı. Atlamanın nedeni seçili adayda CatBoost bulunmamasıdır.
- `integration-final-validation.json`, `integration-final-tests.xml`:
  `3018f22` / `60b212d9...` üzerinde 16 ilgili modülde 148 test geçti.
  Genel koşu bu son motorda baştan tekrarlanmış gibi sunulmaz.
- `readiness-integrated.json`: son birleştirilmiş kodda Excel/not/yedek,
  12 ekran × 4 genişlik ve mobil klavye; 7 grup geçti. Sayfa hatası ve
  dış istek sıfır.
- `preflight-integrated.json`: son kodun boş denetim deposunda başlatıcı
  ön kontrolü; 25 kaynak, çıkış kodu sıfır.

İlk üç yerel yanıt ve sonraki iki süreç yanıtı kendi kapsamlarında kabul
edildi. Bu beş örneğin oranı genel başarı yüzdesi değildir. İlk dosya
sabit eski okuyucuyla; `final-*` dosyaları `e07bbd3` koduyla ilişkilidir.
Son iki süreç yanıtı `60b212d9...` hesaplayıcısındadır. Her eski motorun
kendi okuyucusu korunur; geçmiş model metni yeni politikadan geçmiş sayılmaz.

Sonraki süreç koruması için bu okuyucu da korundu:
`procurement_desktop/history/application-1.20.3-before-process-guard.zip`.
260 dosya, 23.364.139 bayt; SHA-256
`9ee3e3eb558551ddeaf1ea285a8538c953a294929145b14f4b2da4ce11ad737f`.
`frozen-process-boundary.json` kimliği ve yalıtılmış doğrulamayı kaydeder.
Bu arşiv, önceki `final-*` ve süreç kayıtlarının kaynak sürümünü açar;
eski model metinleri yeni politikanın denetiminden geçmiş sayılmaz.

İki sonraki süreç yanıtının kabulü de hukuk/anlam onayı değildir.
Kaynaklı yanıtta 5018 m.33'ün kişi veya komisyon alternatifinin yalnız
komisyon diye özetlenmesi ayrıca incelenecek bir ifade daralmasıdır.
Bu not bağımsız hukuk etiketi değildir; özgün yanıt değiştirilmedi.

V3 okuyucusu `procurement_desktop/history/application-1.20.3-rag-v3.zip`
altında. SHA-256:
`3ae5c1cafbd7e3d5a8900dbaa178de49785ca59ca771ba61a35f6b97700df140`.
Önceki 1.20.1 arşivinin sabit kaynak/normalleştirme bileşenleri korundu;
13 Kasım uygulama kodu ve yeni V3 politikası eklendi. Yalıtılmış Python
sürecinde hesaplayıcı kimliği `eeadaa4614def142a5b71f569136db80bc6dc3876399a55195015f9751664331`
olarak doğrulandı. Sonraki banka düzeltmesi eski dosyayı yeniden yazmaz.

Yeni modele bağlanmadan tekrar:

```powershell
.venv/Scripts/python.exe -m pytest -q tests/test_procurement_history_rag_v3.py
```

Bu kontrol özgün snapshot'ı yeniden hesaplar, ham model çıktısını değiştirmeden
raporunu üretir, yeni incelemenin ayrı kimlik taşıdığını ve bozuk arşivin
çalıştırılmadan reddedildiğini sınar. Genel anomali veya hukuki gerekçe
doğruluğu yüzdesi üretmez.
