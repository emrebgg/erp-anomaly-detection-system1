# İhale sonucu bildirimi ve sözleşme aralığı — kullanıcı sürümü 1.2.0

2 Kasım 2026. Önceki fatura/ödeme kontrollerine, ihale sonucunun bildirilmesi aşamasını kapsayan ayrı bir modül eklendi. Önceki motor, kaynak paketi ve deneyler değiştirilmedi.

## Eklenen iki kontrol

| Kontrol | Hesap | Dayanak ve sınır |
|---|---|---|
| Onay–bildirim tarih sırası | Sonuç tebliğ tarihi, bildirilen yetkili onayından önce mi? | 4734 m.41/1 ile koşullu bağlantı. Üç günlük bildirim son günü hesaplanmaz; asıl belgeler ve gerçek tebliğ tarihi gerekir. |
| Bildirim–imza asgari aralığı | Son bildirilen sonuç tebliği ile sözleşme tarihi arasındaki takvim farkı, desteklenen usulün 5/10 günlük alt sınırından kısa mı? | 4734 m.41/3. Tam sınır gününde çekimser kalınır. Yasal son imza günü, tatil, tebliğ saati, davet, ön mali kontrol ve şikâyet süreleri hesaplanmaz. |

İşaret yokluğu bütün imza şartlarının sağlandığı anlamına gelmez. Bildirimlerin türü bu modülün veri sözleşmesinde **aynı ihale sonucuna ilişkin tebliğ** olarak tanımlıdır; iptal, sözleşmeye davet ve genel yazışma kayıtları bu alana verilmemelidir. Farklı ihale sonuçları ayrı kimliklerle girilir. Üst veri ve tamlık beyanı, asıl belgelerin gerçekliğinin doğrulaması değildir.

Kamu hastanesi/kamu kurumu, Türkiye ve belge referansıyla beyan edilen 4734 kapsamı gerekir. Özel kurum, yabancı kayıt, kapsam dışı işlem, doğrudan temin ve desteklenmeyen özel rejim aynı kurala zorlanmaz. İstekli sayısı ile bildirim kayıtları uyuşmuyorsa, referanslar eksikse veya kaynak tarih aralığı yetersizse aykırılık şüphesi yükseltilmez. Bildirilen devam eden başvuru, aralık uzun görünse bile ek değerlendirme ihtiyacı oluşturur.

## Resmî metin ve yürürlük delili

Yeni [kaynak tanımı](../procurement_tender/source_registry.json), mevcut dosyaları değiştirmeden seçili m.41/1 ve m.41/3 parçalarını tanımlar. KİK konsolide 4734 nüshasındaki 703 ve 707 numaralı paragrafların harf dizisi, TBMM 5812 nüshasının **8. PDF sayfasındaki m.14** metniyle karşılaştırıldı. **24. PDF sayfasındaki m.35(b)**, m.14 için yayımı izleyen otuz günlük kuralı gösterir. Yayım kaydı 05.12.2008; türetilen başlangıç 04.01.2009'dur. İki PDF sayfası ayrıca görsel olarak kontrol edildi.

Desteklenen kaynak aralığı **04.01.2009–01.11.2026**. İkinci tarih, eldeki KİK dosyasının kaynak penceresidir; 2 Kasım veya daha sonraki değişikliklerin olmadığı ileri sürülmez. [KİK'in güncel mevzuat dizini](https://www.kik.gov.tr/Mevzuat.aspx?AnaSayfa=true&keyword=4734), [KİK 2026 kararındaki m.41 ve ek imza engelleri açıklaması](https://ekap.kik.gov.tr/EKAP/Vatandas/KurulKararGoster.aspx?KararId=60b3beffab47c027413e242d0b9e8cdbd756fa1ed971594b4e920aff011787b7).

5018'in resmî konsolide adresine yeniden erişim sağlanamadı. Yeniden indirilen HMB nüshasının özeti mevcut 2024 nüshasıyla aynı: `23f7454a5652b5a8acb2b9257c28942dd0d3260bc06632c216ca88e1e5149a63`. Bu eşleşme güncellik boşluğunu kapatmaz; 5018 m.33 LLM dayanağına alınmadı. Erişim kaydı: [kaynak adayları](research/2026-11-02/procurement-source-candidates-v2/attempts.json).

## Kullanıcı akışı

**İhale süreci** menüsünde form veya JSON aktarımı kullanılır. 40 ihale, toplam 400 bildirim ve 1 MB JSON sınırı vardır. Kaydedilmeden veritabanına inceleme yazılmaz. Sonuç; mevcut dosya kaydı, durum/not takibi, rapor ve önizlemeli yedek mekanizmasını kullanır. Yeniden inceleme ilgili ihale formunu açar; eski dosya değişmez. İhale incelemesinin kimliği, temel kayıt analizinin kimliğine ek olarak ayrıca kontrol edilir.

Yerel model yalnız tarih/kapsam ve belge koşulları uygun bulgular için izinli hüküm/belge seçimi yapar. Olgu, mevzuat veya kesin hukuk sonucu ekleyemez. Model kullanılamazsa gerekçe aynı kayıt ve kaynaklardan hazırlanır. Bu seçim görevi bağımsız hukuk doğruluğunun ölçümü değildir.

## Kontrol verisi ve doğrulama

- [Önceden yazılan plan](research/2026-11-02/tender-controls-v1/plan.json), [114 girdi ve geliştirici beklentileri](research/2026-11-02/tender-controls-v1/inputs-and-expectations.json), [sonuç raporu](research/2026-11-02/tender-controls-v1/report.json), [tek tek sonuçlar](research/2026-11-02/tender-controls-v1/results.json).
- 114 farklı kontrollü girdide asgari aralık kontrolü: **29 inceleme adayı, 63 kanıt eksik/sınır çekimserliği, 16 bu dar kontrolde işaret yok, 6 kapsam dışı**. Etiketler geliştirici tarafından tanımlanan takvim alt sınırı sözleşmesidir. Uzman hukuk etiketi, gerçek kurum başarımı veya bağımsız anomali benchmark'ı değildir.
- Bu matriste temel analiz kimliği sabit bir test çıpasıdır. Gerçek oturum, bağlam ve analiz kimliği eşleşmesi ayrı API ve tarayıcı kontrollerinde doğrulandı; test çıpası gerçek kurum kaydı kimliği gibi sunulmaz.
- `tests/test_procurement_tender.py`: 5/10 günlük sınırlar, onay sırası, bildirim sırasının permütasyonu, kapsam dışı işlemler, kaynak penceresi, eksik/tutarsız kayıt, bozuk gerekçe, bağlam ve analiz kimliği, model geri dönüşü, kayıt/yedek/yeniden inceleme.
- Geniş ilgili testler: `output/tender-regression-tests.log` — **153 test geçti**. Web derlemesi geçti; lint hata vermedi, önceki üç geliştirme uyarısı sürüyor.
- Gerçek kullanıcı akışı: `web/e2e/smoke-tender-review.cjs` geçti. Form, kayıt, rapor, yeniden açma, doğrudan temin ayrımı, sınır gün, bir gerçek yerel model çağrısı ve 390 px görünüm sınandı. Ekranlar ve sonuç kaydı `output/playwright/tender-review` altındadır. Seçimin kabul edilmesi hukuk doğruluğu ölçümü değildir.

Kaynak delili yeniden hesaplama: `python -m research_tools.prepare_tender_sources verify`. Kontrollü çalışma bütünlüğü: `python -m research_tools.audit_tender_controls verify`. Sonuç görüntüleri ve kaynak dosyası özetleri farklı sürüm olarak saklanır; geçmiş deneyler yeni sonuçla değiştirilmez.

## Dağıtım kontrolü

[1.2.0 Windows paketi](../output/releases/2026-11-02/satinalma-inceleme-windows-x64-1.2.0.zip) 4.700 dosyayla doğrulandı; kullanıcı veritabanı içermez. Temiz çıkarılan kopya kendi ortamıyla başlangıç kontrolünü geçti. Önceki tespit/gerekçelendirme uygulamasının 32 dosyası önceki paket ve çalışma alanıyla aynı kaldı. Önceki çalıştırmada kaydedilen test ihalesi, paket ortamında tekrar açıldı; bildirim kayıtları ekranda ve raporda göründü. Test hizmeti kapatıldı; 8780 adresinde 1.2.0 kullanıcı uygulaması boş kayıt alanıyla çalışır durumda bırakıldı. Kayıtlar: `output/tender-release-verification.json`, `output/tender-sealed-check.json`, `output/tender-user-instance.json`.

Yeni modül, önceki “bildirim aşaması hiç denetlenmiyor” açığının bir bölümünü kapatır. Teknik şartname, ilan/teklif değerlendirmesi, bütün sözleşme yaptırımları, gerçek kurum başarımı ve uzman hukuk doğruluğu için tam kapsam iddiası devam etmez.
