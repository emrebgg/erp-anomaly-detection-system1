# İşlem kapsamıyla sorgudan mevzuat getirme

**Aynı günün sonraki adımı:** Seçili bulgularda kaynak getirme, yerel LLM açıklamasına ve kayıt/rapor/yedeğe bağlandı. [1.16.0 geliştirme kanıtları](PROCUREMENT_RAG_RATIONALES_2026-11-06.md). Aşağıdaki “devam eden iş” bölümü ilk getirim commit'inin tarihli durumudur.

6 Kasım 2026. [Güncel proje özetinin](PROJECT_SCOPE.md) kaynak getirme adımı için geliştirme kodu eklendi. Bu belge yeni Windows paketi, bütün RAG–LLM zincirinin tamamlanması veya bağımsız hukuk doğruluğu ilanı değildir.

## Davranış

`/mevzuat` sayfasındaki **İşleme uygun mevzuat ara** formu, `/api/procurement-rag/retrieve` üzerinden kayıtlı seçili hükümlerde sorgu yapar. Ana satın alma bulgularının mevcut sabit kaynak eşlemelerinden bağımsız bir aramadır. Hem yerel uygulama hem araştırma API'si aynı kaynağı kullanır.

Önce mevcut kurum/kapsam politikası, işlem tarihi ve açıkça bildirilen işlem türü uygulanır. Bilinmeyen işlem türü kendiliğinden sınıflandırılmaz. İhale sonucu mal kabulü için ayrıca mal alımı kapsamı ve belge referansı gerekir. Tıbbi 22/f metni, 22/d standart parasal sınırı veya mal komisyonu metni başka işlem türüne otomatik taşınmaz. Bunlar ürünün desteklediği kapsam kapılarıdır; kaydın hukuki niteliğinin bağımsız tespiti değildir.

Uygun kaynaklarda **BM25 sözcük eşleştirmesi** yapılır; eğitimli anlamsal/vektör getirici kullanılmaz. İndeks; başlık, kanun adı, madde adı ve işlem tarihinde çözülmüş özgün hüküm parçalarından oluşur. Arama sırası hukuki doğruluk veya olasılık puanı değildir. Eş anlam, ek farklılığı veya kayıtlı olmayan hükümler kaçabilir. Henüz bağımsız etiketli getirim precision/recall ölçümü yoktur.

Gönderilen metin, `PRIMARY_EXCERPTS` ile `Corpus.resolve()` sonucunun kesişimidir. 2025 ve 2026 limit parçaları birlikte gönderilmez. Kaynağın gözlem tarihi ileri taşınmaz. Asıl hüküm sağlam olsa bile yürürlük delili bozuksa kaynak dışlanır. Sorgu ve kapılar altında metin bulunamazsa çekimser sonuç döner; mevzuatta hüküm bulunmadığı iddia edilmez.

Ekran, yanıtı açılışta alınan kaynak kataloğuyla karşılaştırır: kaynak adı, sürüm, tarih, alıntı kimliği, belge kimliği, özgün metin ve dosya/metin özetleri eşleşmelidir. Yabancı alıntıyı kendi özeti ve yeniden hesaplanmış yanıt özetiyle göndermek de kabul edilmez. Bu yerel bütünlük kontrolüdür; imza veya bağımsız kaynak/model kimlik doğrulaması değildir.

JSON indirme; sorgu, bildirilen kapsam ve tarih, özgün parçalar, sürüm/konum/özetler, elenen kaynakların nedenleri ve sonucun bütünlük özetini içerir. Arama mevcut incelemeyi ve kayıtlı kullanıcı dosyalarını değiştirmez. Paket oluşturucu yeni modülü içerir; uygulama yapı kimliği de modül dosyalarına bağlıdır.

## Doğrulama

- Son Python koşusu: **53 test geçti** (`test_procurement_rag.py` içindeki 36 test ve 17 yerel uygulama testi).
- Daha önceki ortak koşu: o andaki 35 getirim testiyle birlikte korpus, mevcut LLM taslağı ve tek hüküm gerekçesi testlerinde **116 test geçti**. Sonradan yalnız erken tarih karşı örneği eklendi; sayılar toplanarak bağımsız gözlem gibi kullanılmaz.
- İlk 35 testlik koşuda dört test hatası vardı: iki özel kurum örneği çelişkili bütçe beyanı nedeniyle şemadan reddedildi; iki yıl sınırı örneğinin sorgusu hedef parçayla ortak sözcük taşımıyordu. Özel kurum örnekleri geçerli bütçe beyanıyla, yıl sınırı örnekleri ilgili özgün metin sorgusuyla düzeltildi. Sonuçlar getirim başarımı ölçümü değildir.
- Arayüz derlemesi geçti. Lint geçti; mevcut üç UI bileşenindeki Fast Refresh uyarıları sürüyor.
- Gerçek yerel API ve Edge ile **sekiz senaryo geçti**: kaynak getirme; metin özetli indirme; kapsam değişince eski sonucu gizleme; yabancı ülke; gözlem tarihi sınırı; değiştirilmiş metni reddetme; yeniden özetlenmiş başka kaynak alıntısını reddetme; 390 piksel görünümü. İlk tarayıcı koşusu erişilebilir etiket sorununu yakaladı; etiket–alan bağlantısı düzeltilip nihai koşu geçirildi.
- Ücretsiz DeepSeek tasarım ve son incelemeleri toplandı. Katalogla bağımsız eşleştirme önerisi uygulandı. Erken tarihin boş çözüm listesi üreteceği iddiası mevcut `applicability()` davranışıyla doğrulanmadı; 1900 tarihli karşı test çekimserliği doğruluyor. İşçi hukuk uzmanı değildir.

Tekrar üretim:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_procurement_rag.py tests/test_procurement_desktop.py -q
cd web
npm run build
npm run lint
npm run smoke:procurement-rag -- http://127.0.0.1:8792
```

Son komut, yeni kodla ve ayrı test deposuyla açılmış yerel uygulama ister. Tarayıcı makbuzu ve görseller `output/playwright/procurement-rag/` altında yerel test çıktılarıdır; kullanıcı deposuna sentetik inceleme yazılmadı.

## Devam eden iş

Bu özellik kaynak getirme bileşenidir; yeni getirilen parçalar henüz mevcut LLM gerekçe üretimine veya kayıtlı bulguya otomatik eklenmez. Mevcut kaynaklı LLM taslak akışı ayrı çalışmaya devam eder. Sonraki adım; getirilen kaynağı gerçek bulgu olgularıyla ilişkilendirme, model isteği/yanıtı ve kaynak kökenini birlikte saklama, anlamsal hataları karşı örneklerde sınamadır. ML, kural ve süreç madenciliği sonuçlarının ortak karar destek akışındaki kapsamı ayrıca tamamlanmalıdır. Gerçek kurum başarımı ve bağımsız hukuk yeterliliği açık kalır; hedef tamamlanmadı.
