# Satın alma incelemesi: genişletilmiş deney ve toplantı paketi

2 Kasım 2026. Hedef: ERP ve hastane satın alma süreçlerinde anomali adayını, kaynak kayıtları ve işlem tarihindeki mevzuatla ilişkilendiren LLM destekli inceleme. Öncelikli çalışma örnekleri Türkiye'deki kamu hastanesi alımlarıdır; kamu/özel, ülke ve istisna beyanları ayrı kalır.

## Bu turdaki somut geliştirmeler

- **720 sentetik vaka / 200 ilişkili grup / 10 kontrol ailesi** üretildi. Ayrı girdi ve cevap anahtarı dosyaları var. Cevaplar motor çıktısından kopyalanmadı; senaryo kurulumunda açıkça yazıldı. Bu veri geliştirme sırasında görüldü; bağımsız test veya uzman etiketli hastane verisi değildir.
- **Üç ayrı sonuç** raporlandı: 200 inceleme adayı, 260 işaret yok, 260 değerlendirilemeyen. Son toplam 240 kanıt eksikliği ve 20 açık kapsam dışı limit vakasını içerir. Kontrol özetinin üç durumlu sözleşmesinde kapsam dışı da `insufficient_evidence` toplamına girer; ayrıntıdaki `threshold_checks.status=not_applicable` korunur. Bunlar alarm yok diye sayılmaz.
- **Kaynak politikası** her vakanın odak bulgusunda izinli mevzuat kimliklerinin önceden yazılmış listeyle karşılaştırılmasıyla sınandı. Bu, hukuki yorum doğruluğunun ölçümü değildir.
- **Kayıt sırası ve serbest metin sınırı** her vakada yeniden sınandı. Tablolar ters çevrildi, istisna notuna sonucu değiştirmeye çalışan yapay talimat eklendi. Kontrol durumları ve odak kaynağı değişmedi; serbest talimat LLM girdisine geçmedi. Bu kapsamlı bir güvenlik sertifikası değildir.
- **Gerçek yerel LLM koşusu** 12 önceden belirlenmiş örnekte çalıştırıldı. Model özeti, giriş/çıkış belirteç sayıları, çağrı süresi, durma nedeni ve reddetme kodu kayda alındı. Boş insan değerlendirme alanları korundu.
- **Toplu değerlendirme optimizasyonu** eklendi. Bir deney koşusu aynı doğrulanmış mevzuat anlık görüntüsünü kullanabiliyor. HTTP incelemeleri kaynak dosyalarını yeniden doğrulamayı sürdürüyor; süreç genelinde eski kaynağı tutan bir önbellek yok.
- Proje özetine aile bazında sonuçlar, gerçek LLM davranışı ve dört indirme bağlantısı eklendi. Genel özet indirmesi de yeni deneyi içeriyor. Kod, kaynak, veri veya rapor değiştiğinde eski deney gösterilmiyor.

## Veri setinin kapsamı

| Kontrol ailesi | Vaka | Değişen koşullar |
|---|---:|---|
| Fatura kimliği | 80 | Aynı belge, farklı satıcı, farklı yıl, eksik numara |
| Ödeme mutabakatı | 80 | Bir kuruş aşım, tam ödeme, eksik banka referansı, farklı para birimi |
| Kabul ve ödeme sırası | 80 | Tam/eksik aktarımda yokluk, önceki gün kabul, aynı gün belirsizliği |
| Tarih ve parasal sınır | 100 | 31 Ocak / 1 Şubat 2026, iki idare sınıfı, sınırın üstü/eşiti/altı, KDV belirsizliği, kapsam dışı |
| Alım dosyası | 60 | Tam dosyada eksik onay, eksik aktarım, mevcut belgeler |
| Tıbbi ürün ve gerekçe | 80 | Cihaz/acil uyuşmazlığı, ilaç/acil tutarlılığı, eksik gerekçe referansı, test tüketimi |
| Onay ve araştırma sırası | 60 | Önce, sonra, aynı gün |
| Kalem birim fiyatı | 60 | Belgeli fiyattan yüksek/eşit, bilinmeyen vergi esası |
| Kalem miktarı | 60 | Siparişten fazla/eşit, eksik kalem aktarımı |
| Ortak ihtiyaç | 60 | Aynı ihtiyaç, farklı ihtiyaç, araştırma penceresi dışında |

Her ailede 20 deterministik kurulum var. Parasal değerler, kalem miktarları ve bazı tarihler değişir. Rastgele örneklem veya gerçek kurum dağılımı taklidi iddiası yoktur. Kurulum kimliği `20261102`; veri üretiminde öğrenilmiş model veya rastgele üretim kullanılmaz. İlişkili sürümler tek grup kimliğini paylaşır; bunları satır düzeyinde eğitim/teste bölmek bağımsızlık sağlamaz. Bu deneyde model eğitilmez ve eşik seçilmez.

Sonuç: **720/720 odak kontrol**, **720/720 kaynak politikası**, **720/720 tanımlı değişmezlik beklentisi** karşılandı. Sentetik odak kontrolde 200 doğru aday, sıfır yanlış aday ve sıfır kaçırılmış aday var. Cevap anahtarı geliştirici tarafından yazıldığı için bu rakamlar gerçek precision/recall veya hukuki başarı değildir. Değerlendirilemeyen bir pozitif, ölçümde kaçırılmış aday sayılır; çekimserlikle recall yükseltilmez.

## Yerel LLM deneyi ve açık anlamsal sınır

Örnek seçimi üretimden önce tanımlandı: ilk kurulumdan her aile için bir aday koşulu, bir tıbbi kanıt eksikliği ve bir bulgusuz kontrol. Model başarısına göre örnek çıkarılmadı.

- Model: `qwen3.5:9b-q8_0`, yerel Ollama; tam model özeti raporda.
- 12 örnek: **11 gerçek çağrı**, **10 mekanik denetimden geçen taslak**, **1 reddedilip kaynak özetine dönüş**, **1 bulgusuz ve çağrısız sonuç**.
- Reddedilen örnek: tarihli parasal sınır. Kod: `unsupported_legal_verdict_or_reference`. Denetim gevşetilmedi, başarısız çağrı paydadan çıkarılmadı.
- Ortanca süre **10,796 saniye**, en uzun **36,720 saniye**. Tek yerel koşudur; model yükleme/doğrulama dahil. Donanımlar arası hız iddiası değildir.
- **10 geçen taslak, 10 doğru gerekçe demek değildir.** Geliştiricinin metin ön kontrolünde, miktarın tutar diye anlatılması ve yalnız onay referansı eksikken fiyat araştırmasının da eksikmiş gibi yazılması görüldü. Bunlar gerçek kaydedilmiş taslaklardadır; bağımsız hukuk uzmanı etiketi veya otomatik başarı puanı değildir. Tam atıf ve biçim kontrolleri cümlenin anlamını bütünüyle doğrulamaz.

Bu nedenle görüş alanları boş, `expert_scored=false`, `legal_accuracy=null`, `expert_validated=false`. Taslak kesin ihlal kararı diye sunulamaz. Gerçek uzman incelemesi ayrı araştırma aşamasıdır. Başlangıçtaki 67 senaryonun cevapları ve mevcut ML sonuçları yeni LLM çıktılarıyla yeniden etiketlenmedi.

## Ölçülen optimizasyon

Aynı 36 girdi iki yolla çalıştırıldı; sonuç nesnelerinin tamamı eşit çıktı. Her çağrıda kaynak doğrulamada ortanca **616,786 ms**; doğrulanmış anlık görüntüyü toplu işte yeniden kullanmada **4,460 ms**. Bu tek yerel ölçümde ortanca oran **138,29**. Toplu ölçüm ilk anlık görüntü oluşturma maliyetini dışarıda bırakır; eşzamanlı diğer işler ve makine koşulları süreyi etkiler. **Web uygulamasının veya LLM'nin 138 kat hızlandığı iddia edilmez.** HTTP çağrıları her incelemede yeniden doğrular. Kayıt: `output/procurement-legal/snapshot-performance-20261102.json`.

## Mevzuat kaynağı

17 dosya ve 26 seçili metin parçasının yerel bütünlüğü doğrulandı. 2 Kasım yeniden indirmesinde **17/17 dosya aynı bayt özetini verdi**. Dosyanın aynı kalması bütün mevzuat değişiklik zincirinin uzman denetimi demek değildir; paket doğrulama tarihini otomatik ileri taşımadım. Paket hâlâ 1 Kasım 2026'ya kadar olan seçili hükümleri kapsar. Sonraki işlem tarihleri doğrulanmış diye sunulmaz.

Resmî kaynaklar: [KİK 4734 metni](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx), [Doğrudan Temin Tebliği](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1454), [2026 parasal limit tebliği](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1541), [TBMM 5812](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc093/kanuntbmmc093/kanuntbmmc09305812.pdf). [KİK paydaş görüşü duyurusu](https://www.kik.gov.tr/Duyuru/826/dogrudan_temin_yontemiyle_yapilacak_alimlara_iliskin_teblig_ve_ekap_uygulamalari_hakkinda_paydas_goruslerinin_alinmasi.html) ve [pilot uygulama duyurusu](https://www.kik.gov.tr/Duyuru/828/yenilenen_dogrudan_temin_uygulamasi_ve_duyuru_sayfasi_pilot_olarak_kullanima_sunuluyor.html) birer değişiklik hükmü olarak kullanılmadı.

5018 m.33 için güncel değişiklik zinciri açık. Arşiv PDF'si LLM'ye tarihsel olarak doğrulanmış kanun dayanağı diye verilmez. Gerçek açık BPI 2019 süreç verisi, SynB2B/FinRCA sentetik model verisi ve yeni sentetik kontrol verisi ayrı amaçlara hizmet eder; kayıt sayıları ve başarıları birleştirilmez.

## Çalıştırma ve dosyalar

Uygulama: `powershell -ExecutionPolicy Bypass -File .\run_web.ps1 -Port 8775`. Ana gösterim: [proje özeti](http://127.0.0.1:8775/proje-ozeti). Toplantı PDF'si: `output/pdf/satinalma-toplanti-2026-11-02.pdf`.

- Yeni veriyi ayrı klasöre üretmek: `.venv/Scripts/python.exe -m research_tools.procurement_study --directory output/my-study --prepare --run`. Var olan girdi/cevap dosyaları sessizce üzerine yazılmaz.
- Gerçek LLM koşusu: aynı komuta `--llm` eklenir. Kontrol ve LLM raporları yeniden üretilebilir; ilk sonuçların saklanması için ayrı klasör kullanın. LLM tekrarları tam aynı metni üretmek zorunda değildir.
- İnceleme sonrası sabitleme: `--publish`, dosya ve sürüm özetlerini üretir. Güvenilen yayın özeti `evaluation_release.py` içinde ayrıca sabitlenir. Yeni dosya veya rapor sessizce benimsenmez.
- API: `GET /api/procurement-legal/study` yalnız doğrulanmış özeti okur. `/study/files/inputs`, `answers`, `controls`, `llm` yalnız sabit dört dosyayı indirir; model veya eğitim başlatmaz.
- Veri ve raporlar: `docs/benchmarks/procurement_study_v1/`. LLM dosyasında gerçek taslaklar ve boş uzman alanları bulunur. Cevap anahtarı hiçbir inceleme/LLM isteğine gönderilmez.

Ücretsiz OpenCode denetimi kullanım sınırı nedeniyle başarısız oldu; iş sonucu toplandı ve tamamlanmış denetim sayılmadı. Ücretli modele geçilmedi. Geliştirme, kod inceleme ve doğrulama ana oturumda yapıldı.

Doğrulama kayıtları: `output/tests/procurement-meeting-20261102.xml`, `output/playwright/procurement-study/result.json`, `output/playwright/procurement-project/result.json`, `output/playwright/procurement-v4/result.json`. Güncel kontrol sayıları ve toplantı paketinin içerik özetleri teslim notunda bulunur.
