# Satın alma mevzuatı doğrulama katmanı · V2

**1 Kasım 2026.** Çalışan ekran `/satin-alma-inceleme`, API sürümü `procurement_legal_v2`. V1'in yalnız kaynak özeti gösteren yapısına; sabitlenmiş resmî dosyalar, fıkra/tarih çözümleme, standart 22/d limit karşılaştırması ve doğrudan temin belge kontrolü eklendi. Önceki ML modelleri, eşikleri ve araştırma sonuçları değiştirilmedi.

## Neler doğrulandı?

**12 resmî dosya** indirildi, bayt özetleri saklandı ve resmî URL'lerden yeniden indirilen kopyalarla karşılaştırıldı. İlk kontrol ve tekrar indirme birbirinden ayrıdır. DOCX içindeki **16 seçili metin parçası** kaynak konumuyla eşleşir. Resmî karşılaştırma PDF'inin tutar/sütun düzeni ayrıca görsel olarak incelendi.

| Kaynak | Doğrulanan kapsam | Tarih desteği |
|---|---|---|
| [KİK 4734 işlenmiş metni](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx) | Yalnız m.5 üçüncü fıkra: eşik altında kalma amaçlı bölünme yasağı | Değişiklik notu bulunmayan seçili fıkra ve m.69'daki 01.01.2003 başlangıcı. Bütün kanunun tarihsel doğrulaması değildir |
| [Doğrudan Temin Tebliği, KİK güncel nüsha](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1454) | m.4/2: onay, görevlendirme ve piyasa fiyat araştırması; m.14/3-5: limit aşımı, bölünme, adına alım yapılan idare | m.22'de açık 01.02.2024 başlangıcı; seçili fıkralarda değişiklik notu yok. 23.08.2024 değişikliği m.4/1'e ilişkindir |
| [2025/1 Tebliği](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1473) | m.3/1(d) standart 22/d tutarları | 01.02.2025 dahil — 01.02.2026 hariç |
| [2026/1 Tebliği](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1541) | m.3/1(d) standart 22/d tutarları | 01.02.2026 dahil — 01.02.2027 hariç; kullanım ayrıca kaynak kontrol tarihiyle sınırlı |
| [KİK 2026 karşılaştırma PDF'i](https://dosyalar.kik.gov.tr/yardim/dokumanlar/2026_Esik_Degerler_Parasal_Limitler_Karsilastirma.pdf) | İki dönem ve iki idare sınıfının ayrı sütunlardaki tutarları | Tutar/sütun çapraz kontrolü; normun yerine geçirilmez |
| [Kamu İhale Genel Tebliği güncel ZIP'i](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1556) | Eski m.22'nin 01.02.2024 itibarıyla kaldırılma kaydı | Kaldırılan hüküm güncel alımın dayanağı olamaz |

KİK'in üç resmî belge listesi de saklandı. Dosya bütünlüğü doğrulaması, resmî metin ve belirtilen yürürlük delilinin eşleştiği anlamındadır. Somut işlem, kapsam beyanı, bütün değişiklikler veya istisnaların hukuken doğrulandığı anlamına gelmez. `legal_validation=false` ve `legal_verdict=not_determined` korunur.

## Açık bırakılan doğrulamalar

- [GİB VUK 230](https://gib.gov.tr/mevzuat/kanun/434/madde/7130): gerçek tarayıcıyla resmî madde API yanıtı ve tam metin alındı; dosya özeti ve madde kimliği doğrulandı. **1980/1985 değişikliklerinin tam yürürlük zinciri tamamlanmadı.** ERP'deki tekrar kayıt ayrıca VUK 230 ihlali olarak yorumlanmaz.
- [HMB 5018 arşiv nüshası](https://ms.hmb.gov.tr/uploads/2019/01/I-1-5018-Say%C4%B1l%C4%B1-Kamu-Mal%C3%AE-Y%C3%B6netimi-ve-Kontrol-Kanunu.pdf): dosya doğrulandı. Mevzuat Bilgi Sistemi'nin güncel PDF'i hem normal indirmede hem gerçek tarayıcıda bağlantı sıfırlamasıyla sonuçlandı. **Arşiv kopyası 2026 konsolide sürümü olarak işaretlenmez.**
- [EKAP SSS](https://ekap.kik.gov.tr/EKAP/Ortak/EKAPSSS.html?tip=1): KDV hariç veri girişi teknik açıklaması saklandı. Sayfadaki eski limitler güncel tutar seçimine alınmadı. Eğitim PDF'ine erişim 406 hatası verdi; indirildi diye gösterilmedi.
- Mal Alımları Muayene/Kabul Yönetmeliği resmî ZIP'i araştırıldı; içindeki eski `.doc` dosyası için güvenilir metin/yürürlük çıkarımı bu pakete alınmadı. Bu yönetmelik doğrulanmış kural olarak kullanılmıyor.

Bu eksikler gizlenmez. Tarihi doğrulanmamış kaynak, operasyonel bulguda bağlam olarak görülebilir; LLM'ye tarihli hukuki dayanak olarak verilmez. 5018/VUK için kesin ihlal gerekçesi üretilmez. Kurumun kapsam belgesinin gerçekliği, özel ödeme usulleri, avans ve özel artırılmış parasal limitler ayrıca incelenmelidir.

## Standart 22/d limitleri

| İşlem dönemi | Adına alım yapılan idare büyükşehir sınırında | Diğer idare |
|---|---:|---:|
| 01.02.2025–31.01.2026 | 800.366,00 TL | 266.618,00 TL |
| 01.02.2026–31.01.2027 | 1.021.827,00 TL | 340.391,00 TL |

Tutarlar 2025/1 ve 2026/1 resmî tebliğ metinlerinden seçilir; kaynak özeti veya eski kanun metnindeki rakam kullanılmaz. **Seçim `Order.date` ile yapılır; denetim tarihi veya bugünün limitiyle yapılmaz.** Kontrol edilen son kaynak tarihi **01.11.2026** olduğundan sonraki işlemler, kuralın yayımlanmış bitiş tarihinden önce olsa bile, yeni doğrulama olmadan karşılaştırılmaz.

Karşılaştırma için şu alanlar açıkça gerekir:

- Türkiye ve 4734 kurum/işlem kapsamı ile kapsam belge referansı.
- Aktif `direct_22d` alımı ve `direct_22d_branch=monetary`. Temsil/ağırlama ve `22/f` tıbbi alımlarına standart 22/d limiti uygulanmaz.
- `vat_basis=excluding_vat`, TRY tutarı; otomatik KDV oranı veya kur varsayılmaz.
- `limit_location=metropolitan/other` ve `limit_location_reference`: satın almayı yürüten birimin adresinden ziyade **adına alım yapılan idare**.
- `special_limit_review=standard` ve `limit_basis_reference`: özel/artırılmış limit ihtimalinin ayrıca incelendiğine ilişkin beyan. Bu beyanın gerçekliği otomatik doğrulanmış değildir.

Limitin tam kendisi aşım değildir; bir kuruş üstü inceleme adayıdır. Bu durum tek başına kesin ihlal kararı değildir. Farklı dönem veya idare sınıflarının alımları tek limite karşı toplanmaz. Aynı dönem/sınıfta tek tek sınırın altında, toplamda üstünde olma örüntüsü gösterilir; bağımsız ihtiyaç ve bölünme amacı kanıtlanmış sayılmaz. Yedi günlük yakınlık penceresi araştırma parametresidir, yasal süre değildir.

## Doğrudan temin belgeleri

Aktif 22/d ve 22/f alımlarında, kurum ve tarih kapsamı uygunsa m.4/2 kontrol edilir. `approval_reference`, `market_research_reference` ve `procurement_documents_complete` alanları kullanılır.

Dosya tam bildirildiği halde zorunlu belge referansı eksikse inceleme adayı oluşur. Aktarım eksikse belge yokluğu varsayılmaz. Belge referanslarının varlığı, içerik/görevlendirme ve onaydan sonraki zaman sırasını kanıtlamaz. **En az üç teklif veya her doğrudan teminde zorunlu ilan kuralı üretilmez.**

## Kanıt deposu ve hata davranışı

`procurement_legal/corpus/registry.json` belgenin resmî URL'sini, gerçek dosya özetini, alıntı konumunu, seçili fıkrayı ve tarih aralığını bağlar. JSON/HTML dosyalarının `.gz` biçimi yalnız disk sıkıştırmasıdır; özet asıl yanıt baytları üzerinden hesaplanır. ZIP'te seçilen DOCX ayrıca özetlenir. DOCX alıntısı paragraf konumunda birebir doğrulanır.

Sicilin SHA-256 özeti kodda ayrıca sabitlenmiştir. Sicil değişirse değerlendirme hazırlanmaz; bir kaynak dosyası değişirse o kaynağa dayanan fıkra/limit doğrulanmış sayılmaz. Geçersiz veya çakışan aralıkta “en yeni” kayda geçilmez. Metropol/diğer tutarı resmî paragrafın eski/yeni sıralamasıyla denetlenir; eski sütundaki rakam, güncel limit diye kullanılamaz. Git satır sonu dönüşümü kaynak klasörü için kapalıdır.

`case_sha256` girdiyi; `analysis_sha256` girdi, kaynak sicili ve uygulama sürümünü bağlar. Kaynak bütünlüğü ve fıkra/tarih eşlemesi ekranda ayrı gösterilir. Geçersiz sonuçta eski sonuç tekrar görünmez. Bozulmuş bir yanıtta 5018 gibi doğrulanmamış tarih durumunun yalnız “verified” yapılması arayüzde kabul edilmez.

```powershell
# Paketlenen dosyaların çevrimdışı denetimi
.\.venv\Scripts\python.exe -X utf8 -m research_tools.check_procurement_sources

# Resmî URL'lerden yeniden indirip karşılaştırır; paketi otomatik değiştirmez
.\.venv\Scripts\python.exe -X utf8 -m research_tools.check_procurement_sources --download
```

Değişen veya erişilemeyen dosya ayrı raporlanır. Yeniden indirme dosyaları yalnız `output/legal-research/recheck/` altında tutulur. Yeni metin/yürürlük delilleri incelendikten sonra `research_tools.build_procurement_corpus` ile paket ve kodda sabitlenen sicil özeti güncellenir. Erişim tarihi yürürlük başlangıcı olarak kullanılmaz.

## LLM ve doğrulama

Yerel Qwen yalnız tarih/fıkra ve kurum uygunluğu aday düzeyinde desteklenen kaynakları alır. Seçili işlem dönemi 2025 ise 2026 limit belgesi getirilmez. Güncel arşiv bilgisi eksik kaynakların madde numarası modele dayanak diye verilmez. Ham satıcı, banka referansı, serbest kullanıcı notu modele aktarılmaz.

Metinde rakam yazılmaması istenir; tutar, tarih ve madde numaraları arayüzde ayrı gösterilir. Her bulgunun olgu/kaynak kimlikleri kontrol edilir. Hatalı yanıt kaynak özetine döner ve güvenli hata kodu saklanır. Geliştirme sırasında ilk iki yeni kaynaklı deneme kaynak özetine döndü; son yönerge ve dönem seçimiyle bir limit bulgusu ve beş operasyonel bulgunun iki yerel denemesi mekanik kontrolleri geçti. Bu iki sentetik örnek **başarı oranı, genelleme veya hukuki/anlamsal doğruluk ölçümü değildir**. Ham tanı kayıtları sadece sentetik geliştirme verisiyle `output/legal-research/` altında tutulur.

Genişletilmiş kontrol paketi **172 testi** geçti; kaynak ve sicil bozulması, fıkra/başka belge karışması, eski tutar seçimi, tarih sınırları, özel limit/temsil/22-f ayrımı, KDV ve eksik kanıt karşı örneklerini içerir. V1 fatura API'si, önceki System 2 V3 ve erişim kipi regresyonları da kapsanır. Üretim derlemesi ve gerçek Edge kontrolü yapıldı. Son tekrarların makine kaydı: `docs/benchmarks/procurement_legal_v2_validation.json`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_procurement_legal.py tests/test_procurement_legal_explanation_api.py tests/test_procurement_legal_corpus.py tests/test_live_invoice_api.py tests/test_live_invoice_controls.py tests/test_payables_system2_v3_protocol.py tests/test_payables_system2_v3_client.py tests/test_payables_system2_v3_templates.py tests/test_payables_system2_v3_service.py tests/test_review_mode.py tests/test_api_contracts.py -q
cd web
npm run build
npm run lint
node e2e/smoke-procurement-legal.cjs http://127.0.0.1:8775
```

Gerçek kurum doğruluğu ve hukuki değerlendirme için hâlâ bağımsız uzman etiketi, somut belge asılları ve kapsam/istisna incelemesi gerekir. VUK değişikliklerinin tam yürürlük zinciri, 5018'in güncel konsolide kaynağı ve kalem bazlı sipariş–fatura–kabul eşleştirmesi tamamlanmış diye sunulmaz.
