# Satın alma kayıtları ve kaynaklı mevzuat ön incelemesi · V1

1 Kasım 2026. Kullanıcının ERP/hastane satın alma süreçlerine dönme isteğiyle eklenen çalışan kapsam. Ekran: `/satin-alma-inceleme`. Mevcut SynB2B/FinRCA modellerine, eşiklerine ve araştırma sonuçlarına terfi veya yeniden eğitim uygulanmaz.

## Çalışan akış

Fatura, ödeme, sipariş ve teslim/kabul tabloları birlikte alınır. Her bulgu hesaplanmış olgulara; her olgu ilgili kaynak satırlarına bağlanır. Düzenleme kartı, kurum/işlem kapsamı, tarihsel sürüm durumu, kararı değiştirebilecek belgeler ve alternatif açıklamalar ayrı gösterilir. Dört örnek sentetiktir; gerçek kurum veya hasta verisi içermez.

| Kontrol | Gözlenen işaret | Özellikle ayrı tutulan durum |
|---|---|---|
| Fatura tekrarı | Aynı alıcı/satıcı, tam numara ve takvim yılında birden çok aktif kayıt | İptal/alacak notu, farklı taraf/yıl, eksik fatura numarası; tekrar aktarım gerçek çift ödemeyi kanıtlamaz |
| Ödeme / fatura tutarı aşımı | Ayrı banka işlem referanslarıyla tamamlanmış ödemeler toplamının faturayı aşması; tek fazla ödeme de dahil | Geçerli taksit, aynı banka kaydının iki aktarımı, farklı para birimi, ters kayıt, avans/dağıtım ihtimali |
| Ödeme öncesi kabul | Kesin ödeme tarihinde olumlu kabul kaydı bulunmaması | Yalnız tam olduğu bildirilen belge aktarımında adaydır; eksik aktarım, avans, bilinmeyen ödeme türü ve kopuk sipariş bağlantısı çekimserlik üretir. Kabul ve ödeme aynı günse saat sırası bilinmediğinden çekimser kalır |
| Alımın bölünmesi işareti | Aynı alıcı, ihtiyaç ve para birimi için 7 gün içinde birden çok aktif 22/d alımı | Satıcıların farklı olması ihtiyacı ayırmaz; 22/f ve iptal kayıtları bu sezgisel kontrolün dışındadır. Pencere yasal süre değildir; parasal limit veya amaç unsuru kanıtlanmaz |

`review_candidate`, `insufficient_evidence`, `no_signal` operasyonel kontrol durumlarıdır. `no_signal` hukuki uygunluk veya bütün satın alma risklerinin tarandığı anlamına gelmez. Kurumun mevzuat kapsamı dışında olması operasyonel işareti ortadan kaldırmaz.

## Mevzuat kaynakları ve dürüst sürüm sınırı

- [GİB, VUK 230](https://gib.gov.tr/mevzuat/kanun/434/madde/7130): faturanın kimlik/şekil bilgileri için ilgili kaynak. Bir ERP tekrarını doğrudan yasaklayan madde olarak sunulmaz.
- [SBB, 5018 m.33, PDF sayfa 39](https://www.sbb.gov.tr/wp-content/uploads/2021/06/5018_2021-butce_dokuman_1242021_15062021.pdf#page=39): gider gerçekleştirme/onay/belgelendirme bağlamı. Nisan 2021 resmî yayınıdır; güncel konsolide nüsha diye sunulmaz.
- [DHMİ resmî arşivi, 4734 m.5](https://dhmi.gov.tr/Lists/KanunveYonetmelikler/Attachments/176/4734-Sayili-Kamu-Ihale-Kanunu.pdf): bölünme yasağına ilişkin tarihsel nüsha. 2004 değişikliklerini içerir; işlem tarihindeki sürüm yerine geçirilmez. [KİK güncel mevzuat dizini](https://www.kik.gov.tr/Mevzuat.aspx?AnaSayfa=true&keyword=4734) ayrıca gösterilir. Dizin DOCX dosyası okuma aracınca desteklenmedi; doğrudan indirme TLS bağlantısında başarısız oldu. Bu nedenle güncel metnin tam olarak indirildiği iddia edilmez.

Kart metinleri kısa, elle düzenlenmiş kaynak özetleridir; doğrudan madde alıntısı değildir. `card_sha256` bizim kartımızı tanımlar; uzak belgenin dosya özeti değildir (`document_sha256=null`). `accessed_on=2026-11-01` yürürlük başlangıcı değildir. `effective_from/to=null`, `temporal_validation=false` ve bütün bulgularda `legal_verdict=not_determined` korunur.

Türkiye dışındaki kayıtlar Türk mevzuatına göre değerlendirilmez. Kamu mevzuatı için kurum türü tek başına yeterli değildir: 4734/5018 kapsamı, istisna ve kapsam belgesi referansı gerekir. Özel hastaneye 5018 uygulanmaz. Özel bir kurumun kamu ihale kapsamına girip girmediği kullanıcı tarafından ayrıca bildirilir; otomatik dışlanmaz.

## Yerel LLM açıklaması

Varsayılan `template` model çağrısı yapmaz. İstenirse mevcut yerel Ollama üzerinden `qwen3.5:9b-q8_0` çalışır. Harici/ücretli model yedeği yoktur. Yerel modele ham satırlar, satıcı/alıcı kimlikleri, fatura numarası, banka referansı ve kullanıcının serbest notu gönderilmez; yalnız hesaplanmış olgular, araştırma bulguları ve kaynak kartları verilir.

Her bulgu için tam bir açıklama ve o bulgunun doğru olgu/madde kimlikleri aranır. Yeni sayı, tarih, kaynak kimliği ve kesin hüküm belirten terimler reddedilir. Bu mekanik kontroller anlam doğruluğunu veya hukuki doğruluğu kanıtlamaz. Başarılı yanıt `llm_draft`, kullanılamayan/geçersiz yanıt `template_fallback`, çağrısız yanıt `template_only` olarak açıkça ayrılır. En fazla 16 bulgu bir çağrıda açıklanır; daha büyük sonuçlarda kaynak özeti gösterilir. Süre sınırı 120 saniye; tek eşzamanlı LLM isteği. Yanıtlar kaynak gözlemini veya mevzuat uygunluk durumunu değiştiremez.

İlk canlı deneme 45 saniyede model yüklenirken zaman aşımına uğradı; kaynak özetine dönüldü. Sonraki denemede kayıtlarda gerçekten bulunan `22/d` yönteminin sayısal kapsamda temsil edilmemesi mekanik reddi tetikledi. Yöntem ayrı kaynaklı olgu olarak eklendi ve para birimli tutarların sayısal destek kontrolü tamamlandı. Ardından beş bulgunun yerel açıklaması yaklaşık 7,5 saniyede mekanik kontrolleri geçti. Taslakta veri tamlığı/kabul ve alternatif neden anlatımının hataya açık olduğu gözlendi; yönerge ve belirli kesin neden kalıplarını reddetme kontrolü sıkılaştırıldı. Bu gözlem mekanik kontrolün anlamsal doğrulama olmadığını gösterir. Başarısız denemeler LLM başarısı sayılmaz; bütün canlı deneme dosyaları ayrı korunur.

Son sürümün gerçek HTTP API denemesinde beş açıklama **6,77 saniyede** `llm_draft` olarak döndü. Bu tek sentetik geliştirme örneğidir; ortalama gecikme, genelleme veya insan tarafından doğrulanmış gerekçe başarısı değildir.

## Veri sözleşmesi

`GET /api/procurement-legal/examples`, `GET /api/procurement-legal/catalog`, `POST /api/procurement-legal/review`. Modeller/eğitim çıktıları olmadan çalışır. `ReviewRequest` şeması API'nin OpenAPI belgesinde bulunur. Arayüzden örnek JSON indirilebilir ve aynı biçimde ERP aktarımı yüklenebilir. Her tablo en fazla 200 kayıt, toplam HTTP gövdesi en fazla 256 KiB; tekrar JSON anahtarları, bilinmeyen alanlar, NaN/Infinity ve geçersiz kimlik bağlantıları reddedilir.

Zorunlu bağlam: denetim tarihi. Ülke, kurum ve kanun kapsamı bilinmiyor olabilir. Tarihler ISO `YYYY-MM-DD`; tutarlar sonlu, pozitif, en fazla iki ondalık haneli ve üç harfli para birimiyle girilir. Fatura alıcı/satıcıları bağlı siparişle aynı olmalıdır. Kayıt tarihleri denetim tarihini aşamaz. Satın alma/hasta tanımı veya gerçek kişi bilgisi gerekmez.

- Fatura: `id`, `buyer_id`, `supplier_id`, `date`, `amount`, `currency`; isteğe bağlı `invoice_no`, `order_id`; durum `issued/cancelled/credit`.
- Ödeme: `id`, `invoice_id`, `date`, `amount`, `currency`; isteğe bağlı `bank_reference`; durum `completed/pending/reversed`, tür `settlement/advance/unknown`.
- Sipariş: `id`, `buyer_id`, `supplier_id`, `date`, `amount`, `currency`; isteğe bağlı `need_id`; yöntem `direct_22d/direct_22f/open/other/unknown`, durum `active/cancelled`.
- Kabul: `id`, `order_id`, `date`, `accepted` (gerçek boolean).
- `receipts_complete` ve `payments_complete` tamlık beyanlarıdır; bağımsız doğrulama değildir. `exception_note` henüz doğrulanmamış kullanıcı açıklaması olarak korunur. Kalıcı sunucu kaydı yapılmaz; rapor kullanıcı isteğiyle indirilir.

`case_sha256` girdi bağlamı/tabloları/tamlık beyanını bağlar; açıklama sağlayıcısı özete dahil değildir. Form değişirse önceki sonuç hemen gizlenir ve geciken eski yanıt tekrar gösterilmez. Yeni kayıt grubu, kurum değişikliği ve hatalı yanıt aynı korumadan yararlanır.

## Doğrulama ve yeniden çalıştırma

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_procurement_legal.py tests/test_procurement_legal_explanation_api.py tests/test_live_invoice_api.py tests/test_live_invoice_controls.py tests/test_payables_system2_v3_protocol.py tests/test_payables_system2_v3_client.py tests/test_payables_system2_v3_templates.py tests/test_payables_system2_v3_service.py tests/test_review_mode.py tests/test_api_contracts.py -q
cd web
npm run build
npm run lint
node e2e/smoke-procurement-legal.cjs http://127.0.0.1:8775
```

İlk kontrol paketi 77 testi, genişletilen son kontrol paketi **140 testi** geçti. Bu paket mevcut fatura API'si, önceki System 2 V3 açıklamaları ve inceleme erişim kipinin regresyonlarını da içerir. Derleme başarılı; linter'da daha önce var olan `button/badge/tabs` hızlı yenileme uyarıları bulunur. Gerçek masaüstü Edge + gerçek API kontrolünde dört kontrol ailesi, beş örnek bulgu, özel hastane kapsam ayrımı, eksik belgeler, işaretsiz karşılaştırma, aktarım, rapor indirme, eski yanıtı gizleme ve hukuki doğrulama bayrağı bozulmuş yanıtı reddetme geçti. 390 piksel dar görünümde yatay taşma bulunmadı. Bu bir kapsamlı mobil değerlendirme veya mevzuat doğruluğu ölçümü değildir.

Tarayıcı kanıtı: `output/playwright/procurement-legal/validation.json`; canlı yerel deneme çıktıları: `output/procurement-legal/`. İkinci klasörde yalnız bu görevde oluşturulan sentetik tanı kayıtları vardır. Yeni kontrollerin gerçek precision/recall'u ve uzman doğrulaması henüz ölçülmedi.

## Sonraki gerekli iş paketleri

1. Resmî mevzuat nüshalarını tam dosya/özet ve değişiklik zinciriyle saklayan, işlem tarihine göre sürüm seçen kaynak deposu. İlgili yönetmelik/tebliğ, istisna ve yıllık parasal limit kartları ayrıca sürümlenmeli.
2. Kalem bazlı sipariş–fatura–teslim eşleştirmesi: ürün/ÜTS kodu, miktar, ölçü birimi, kısmi kabul ve kur/vergi bilgisi. Bu sürümün olumlu kabul kaydı tam üçlü eşleştirme değildir.
3. Gerçek kurumdan kişisel veriden arındırılmış aktarım adaptörü ve bağımsız uzman etiketi; anomali doğruluğu ile madde/uygulanabilirlik/gerekçe doğruluğu ayrı ölçülmeli.
4. Mevcut System 1 kanıt paketinden bu incelemeye aktarım. Yabancı sentetik kayıtlara Türkiye statüsü varsayılmamalı; eksik alanlar korunmalı.
