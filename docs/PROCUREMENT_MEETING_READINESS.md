# Satın alma incelemesi · toplantı hazırlığı

1 Kasım 2026. Başlık: ERP ve hastane satın alma süreçlerinde anomali tespiti ve mevzuat kaynaklarına dayalı LLM destekli inceleme.

## Kullanılacak çıktılar

- [Proje özeti ve canlı karşılaştırmalar](http://127.0.0.1:8775/proje-ozeti)
- [Toplantı anlatımı ve soru–cevap](../HOCA_TOPLANTI_REHBERI.md): güncel bölüm üstte, önceki kapsam/port notları tarihsel bölümde korundu.
- [Üç sayfalık toplantı PDF'si](../output/pdf/satinalma-proje-toplanti-2026-11-01.pdf): uygulamanın yazdırma görünümünden üretildi; üç sayfa görsel olarak incelendi, Türkçe metin ve rapor sayıları dosyadan tekrar okundu.
- Proje sayfasındaki **Proje özetini indir**: doğrulanmış API yanıtlarından Markdown notu üretir. Ek model çağrısı yapmaz; bağımsız doğrulama veya hukuki başarı iddiası eklemez.

## Canlı karşılaştırmalar

`GET /api/procurement-legal/demonstrations` dört geliştirici gösterimi sağlar. Her çift aynı sentetik kayıtların iki sürümüdür; yalnız beyan edilen tek alan değişir. Beklenen cevap/başarı etiketi API'ye veya LLM'ye gönderilmez. Sayfa açmak analiz çalıştırmaz; kullanıcı düğmesi her sürümü mevcut `/review` uç noktasına gönderir. `provider=template` zorunludur.

| Çift | Tek değişiklik | Gösterilen davranış |
|---|---|---|
| Belge tamlığı | `receipts_complete` | Aynı kabul kaydı yokluğu: tam aktarım beyanında inceleme adayı, eksik aktarımda kanıt yetersizliği |
| İşlem günü | `orders[0].date` | Aynı 900.000 TRY tutar: 31 Ocak / 1 Şubat 2026 için farklı standart dönem sınırları |
| Kurum kapsamı | `context.procurement_scope` | Kapsam dışı beyana standart 22/d karşılaştırması uygulanmaz |
| Tıbbi gerekçe | `orders[0].medical_category` | Aynı acil gerekçesinde cihaz / ilaç üst veri ayrımı; tutarlılık hukuki onay sayılmaz |

Tarayıcı, tek değişiklik sözleşmesini de kontrol eder: API başka bir tutar/kimlik/alan daha değiştirirse gösterim reddedilir. Konu değiştirildiğinde önceki sonuçlar kaldırılır, sürmekte olan istek iptal edilir. İki sonuç aynı kod ve kaynak paketinden gelmeli; bulgu/kaynak kontrolleri ve LLM çağrılmamış olması doğrulanır. Analiz kimlikleri açılır ayrıntıda görülebilir.

**Kayıtları ve dayanağı aç** doğru örnek sürümünü inceleme sayfasına taşır; kullanıcı çalıştırmadan yeni analiz veya LLM çağrısı olmaz. `?example=public_signals` gibi mevcut örnek bağlantıları da desteklenir. Geçersiz veya birbiriyle çelişen seçimler sessizce başka örneğe dönüşmez.

Bu dört çift eğitim/geliştirme gösterimidir; ayrı bir kör test kümesi değildir. Eski 67 senaryonun girdileri ve cevap anahtarları değiştirilmedi. Model ağırlıkları/eşikler, kaynak sayıları ve V1/V2/V3 deney sonuçları korunur.

## Giderilen iki doğruluk sorunu

1. **Kapsam dışı / bilinmeyen kapsam:** standart limit kontrolü artık `out_of_scope` uygunluğunda `not_applicable`, bilinmeyen kapsamda `insufficient_evidence` döndürür. Bilinen dışlama, eksik kurum belgesi gibi gösterilmez. Bu, kullanıcının kapsam beyanına dayalı işlem ayrımıdır; kapsamın hukuken doğrulandığı anlamına gelmez. Hesaplanan kontrollerin genel özetindeki değerlendirilemeyen sayıları ayrı kalır.
2. **LLM metninde sayıların rol değiştirmesi:** eski denetim, bir bulguda izin verilen iki tutarın cümle içinde ters rol almasını ayırt edemiyordu. Mevcut istem zaten rakamsız açıklama istiyordu; yanıt denetimi de aynı sözleşmeyi uygular. Unicode sayısal karakterler ve bilinen para birimi kodları içeren LLM cümleleri reddedilir. Tutar/tarih/madde numarası ayrı hesaplanan alanlarda korunur. Sayıların yazıyla yanlış anlatılması veya yanlış yorumlanması hâlâ anlamsal inceleme gerektirir; bu değişiklik anlamsal doğruluk garantisi değildir.

Gerçek yerel Qwen denemesinde model yalnız tarih olgularını alıntılayıp iki belge-referansı olgusunu atladı. Yanıt `citation_scope_mismatch` ile reddedildi. Üretim şeması şimdi her bulgu kimliği için olgu/kaynak listelerini sabitler (`anyOf` + `const`); üretim sonrasındaki bağımsız kapsam/atıf denetimi kaldırılmadı. Sağlayıcı şemayı dikkate almasa bile eksik/yanlış listeler reddedilir.

İlk gerçek deneme ve tanılama kaynak özetine düştü; düzeltme sonrası hem doğrudan yerel istemci hem gerçek HTTP API denemesi `llm_draft` verdi. Son kayıt: `output/procurement-legal/meeting-live-llm-constrained-api.json`. Bunlar aynı geliştirici örneğinin davranış kontrolleridir, hukuki doğruluk deneyinin sonuçları değildir. [Ollama'nın yapılandırılmış çıktı yaklaşımı](https://github.com/ollama/ollama/blob/main/docs/capabilities/structured-outputs.mdx) üretim biçimini sınırlar; anlam doğrulamasının yerini tutmaz.

## Resmî dosya kontrolü

4734 metni, Doğrudan Temin Tebliği ve 2025/2026 limit tebliğleri resmî adreslerinden yeniden alındı; dört dosyanın byte özetleri yerel kayıtla eşleşti. Kayıt: `output/procurement-legal/meeting-source-check.json`. Python istemcisinin ilk erişimi `URLError` ile başarısız oldu; Windows istemcisiyle erişim sağlandı. Sertifika denetimi kapatılmadı.

Bu kontrol tüm değişiklik zincirinin hukuki incelemesi değildir. 5018 m.33'ün güncel zinciri açık kalır; seçili hüküm tarihsel olarak doğrulanmadan LLM'nin izinli kaynaklarına eklenmez. [KİK'in Haziran 2026 görüş toplama duyurusu](https://www.kik.gov.tr/Duyuru/826/dogrudan_temin_yontemiyle_yapilacak_alimlara_iliskin_teblig_ve_ekap_uygulamalari_hakkinda_paydas_goruslerinin_alinmasi.html) değişiklik tebliği gibi yorumlanmadı.

## Tekrarlama

Python: ilgili kontroller, kaynak deposu, açıklama API'si, model köprüsü, veri aktarımı, uzman paketi sözleşmeleri ve yeni gösterim testleri. Test kaydı: `output/tests/procurement-project.xml`.

**Son sonuç: 374 test geçti**; önceki 352 teste 22 yeni test eklendi. Üretim web derlemesi geçti. Lint yalnız önceki üç ortak UI bileşeni uyarısını bildirdi. 67 sabit senaryoda 136/136 kontrol ve 18/18 kaynak politikası beklentisi korundu; rapor yeni kod özetiyle yeniden üretildi ve açıkça sabitlendi. Girdi ve cevap anahtarı özetleri değişmedi.

Web: `cd web`, `npm run build`, `npm run lint`, `npm run smoke:procurement-project -- http://127.0.0.1:8775`. Mevcut `smoke:procurement`, `smoke:procurement-home` ve `smoke:procurement-evidence` akışları da gerçek Edge / gerçek API ile çalıştırıldı. Yeni akış masaüstü, 390 piksel, yazdırma görünümü, dosya indirme, geçersiz bağlantı ve bozulmuş karşılaştırma reddini kapsar. Mock yanıt yalnız reddetme sınırı içindir; dört karşılaştırmanın sonuçları gerçek kontrol motorundan gelir.

Ücretsiz OpenCode denetim işi sağlayıcının kullanım sınırı nedeniyle hiç başlayamadı; tamamlanmış denetim sayılmadı. Sonuç toplandı, ücretli modele geçilmedi. Kod inceleme, düzeltme ve doğrulama ana oturumda yapıldı.
