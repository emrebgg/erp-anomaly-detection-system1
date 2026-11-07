# Süreç, ML ve mevzuat açıklamalarının birleşmesi

7 Kasım 2026 · uygulama 1.18.0 · özellik commit'i `2d235ba`.

Yerel satın alma uygulamasında kayıt kuralları, bildirilen iş akışı, ML ve süreç madenciliği aynı inceleme listesinde bulunur. Yeni süreç bulguları artık gerçek yerel LLM açıklamasına da bağlanır. RAG uygun hüküm getirebildiğinde koşullu hukuki ilişki yazılır; getiremediğinde yalnız işlem kayıtları ve hesaplanan ölçüler açıklanır. Bu ayrım kullanıcıya açıkça gösterilir. Anomali veya taslak kabulü hukuki ihlal kararı değildir.

## Açıklama sözleşmesi

`process_rag_rationales`, ana kayıt RAG paketinden ayrı, isteğe bağlı bir ek modüldür. Ana analiz ve süreç/model sonucunun özetiyle bağlanır. Politika; kendi kodunu, değişmemiş kayıt RAG politikasını ve değişmemiş süreç politikasını birlikte bağlar. Son politika kimliği `65ec8281dc6e9393ab9717846e98fec1a31fa1c86db671fffce57fbb661685e7`.

LLM'ye bulgunun tam hesaplaması, kaynak olaylar, süreç özellikleri, olay tarihleri, kapsam dışı nedenler, açık sorular ve varsa uygun özgün hüküm metni verilir. Bağlı sürecin bütün olayları kısmi kabul/ödeme bağlamını korur; bulgunun tam olay alt kümesi ayrıca saklanır. Aynı gün içindeki sıra varsayılmaz. İstatistiksel eşik ve bildirilen iş akışı, mevzuat yükümlülüğü sayılmaz. Tam puan korunur; anlatımda kullanılacak dört ondalık gösterim ayrıca belirtilir.

İki üretim biçimi vardır:

- `source_grounded`: kayıtlı eşleme, kurum/işlem kapsamı ve bütün olay tarihleri için aynı doğrulanmış hüküm sürümü varsa olgu–hüküm bağlantısı yazılır. Her bağlantı izinli olgu/kaynak kimliklerini kullanır ve açık koşul ifadesiyle başlar.
- `evidence_only`: uygun hukuki dayanak tamamlanmamıştır. Model yalnız kayıt ve ölçü açıklaması yazar; hukuki bağlantı dizisi boş olmalıdır. Kanun, madde, yükümlülük veya ihlal anlatımı kabul edilmez. Ekran ve rapor hukuki dayanak eksikliğini ayrıca belirtir. Bu durum hukuki gerekçe başarısı sayılmaz.

Model puanı, sıra dışılığın veya hatanın nedeni değildir. Taslak, nedenin kanıtı olduğunu iddia edemez. Dört doğrulama sorusunun tamamı gösterilir; modelin seçtiği öncelikler öne alınır. Eksik ERP kaydı, fiziksel belge/teslim yokluğu sayılmaz. Avans, kısmi kabul, taksit ve aktarım gecikmesi olası inceleme konularıdır; kanıtlanmış olay değildir.

## Hukuki eşleme sınırı

Bu ek modülde yalnız kural değerlendirmesine uygun kabul–kesin ödeme sırası, 5018 m.33/1 için koşullu gider/gerçekleştirme belgesi incelemesine yönlendirilebilir. İlk aşama sırası bütün kabul–fatura–ödeme belge bağlantılarını doğrulamaz. Sıra beklentisi, asıl belgeden çıkarılmış bağımsız bir mevzuat yükümlülüğü değildir.

Her olay tarihi için BM25 getirim yapılır. Aynı kaynak ve hüküm sürümünün bütün tarihleri karşılaması gerekir. Getirilen ancak bulguya dayanak olmayan m.71, makbuzda reddedilmiş aday olarak korunur; model bağlamına gönderilmez. Genel ML, tekrar veya bekleme bulguları kendiliğinden bu maddelere bağlanmaz. Özellikle mevcut 4734 m.5 kaydı yalnız üçüncü fıkradaki alımları bölme hükmüdür; genel zaman/verimlilik ilkesi diye kullanılamaz.

Kaynak kapsamı ve işlem tarihi, kayıtlı resmî metinlerin doğrulama aralığıyla sınırlıdır. Bugünün tarihi veya kurumun beyanı eksik kaynak zincirinin yerine konmaz. Kapsam/tarih/hüküm sürümü yeterli değilse hukuki dayanak tamamlanmadı durumu korunur. Seçili ana kayıt bulgularının önceki RAG akışı ayrıca çalışır.

## Kayıt ve insan incelemesi

İstek, ham yanıt, getirilen ve reddedilen kaynaklar, olgular, model/profil bilgisi ve özetler saklanır. Kaydetmede görüntülenen süreç ve açıklama özetleri eşleşmelidir. Yedek, yeniden açma ve raporda paket yeniden kurulur, yanıt kabulü tekrar denetlenir. Süreç hesabı değişirse ona bağlı taslak yeni sürümden kaldırılır; eski değişmez oturum ve kayıtlı dosya korunur. Başarısız yeniden deneme önceki kabul edilmiş taslağı gizlemez.

Tam insan değerlendirmesi paketi süreç hedeflerini, eklenen geçmiş kayıtları ve model taslaklarını taşır. Model taslağı, otomatik hüküm seçimi gibi puanlanmaz. Yalnız kayıtlar paketi model sonuçlarını gizler ve geçmiş kayıtları korur. Bu mekanizma uzman onayı üretmez; görüşün kaydedilmesini sağlar.

Bir değişmez sürüm dalında en fazla 16 makbuz saklanır. Bu sınır bütün eski oturumları kapsayan küresel model çağrısı kotası değildir. Model bağlamı 32 KiB, tam makbuz bağlamı 512 KiB ve en fazla 32 olay tarihiyle sınırlıdır. Boyut aşılırsa kanıtlar sessizce kırpılmaz; tam paket özetiyle çağrısız çekimserlik saklanır. Model yokluğu/yanlış kimlik/eksik yanıt/geçersiz metin başarıya çevrilmez.

## Doğrulanan kanıtlar

- 123 ilgili Python testi geniş koşuda geçti. Bu koşu son reddedilen-kaynak bağlam düzeltmesinden önceydi. Son politika ve bu düzeltme üzerinde 19 süreç RAG testi ayrıca geçti; tek bir nihai geniş koşu gibi birleştirilmez.
- Güncel arayüz sözleşmesinde 22 kontrol geçti; iki açıklama biçimi, kayıt/model bağı, değiştirilmiş/bozuk veri reddi, tam ve kör insan paketi doğrulandı. Mevcut süreç sözleşmesinin 18, kayıt RAG sözleşmesinin 14 kontrolü ayrıca geçti. Dört alan/eski sürümler için 318 model taslağı kontrolü geçti.
- Derleme ve lint geçti; mevcut üç Fast Refresh uyarısı sürer.
- Son politika ile gerçek Gemma'da ML, bekleme ve süreç kuralı için üç çağrı yapıldı; üç taslak kabul edildi. İkisi yalnız olgusal, biri koşullu kaynaklıdır. Tarayıcıda indirme, kaydetme/yeniden açma, rapor, insan paketi ve 390 piksel görünümü geçti.
- İlk sayısal kısaltma hatası dahil üç geliştirme evresinin yedi gerçek çağrısı, kendi politikalarıyla saklandı. [27 dosyanın çevrimdışı denetimi](benchmarks/procurement_process_rag_v1/README.md) LLM çağırmadan geçti. Bu yedi çağrı bağımsız başarı oranı değildir.
- Önceki süreç yayınının 11 dosyası ve kayıt RAG yayınının 67 dosyası yeniden doğrulandı. Ana motor kimliği ve önceki iki politika değişmedi.
- Ücretsiz DeepSeek bir insan değerlendirmesi aktarım incelemesini tamamladı. Geniş süreç RAG incelemesi 180 saniyede sonuç vermedi; başarı sayılmadı. Dar oturum incelemesinin eski sürümden dallanma yorumu değerlendirildi: 16 sınırı dalın saklanan makbuz sayısıdır, küresel çağrı kotası değildir. Bağımsız hukuk denetimi yapılmadı.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_procurement_process_rag.py -q
.\.venv\Scripts\python.exe -m research_tools.verify_procurement_process_rag docs/benchmarks/procurement_process_rag_v1
cd web
npm run test:process-rag
npm run build
npm run smoke:process-rag -- http://127.0.0.1:8795
```

Son komut ayrı test deposundaki hizmette üç gerçek yerel model çağrısı yapar. Geliştirme boyunca kullanıcı deposuna test kaydı yazılmadı.

## Windows paketi

1.18.0 Windows x64 ZIP üretildi. Paket kendi Python 3.14.10 ortamıyla, kurulu geliştirici Python'una ihtiyaç duymadan doğrulandı. Yeni model hesabı Python 3.13 geliştirme makbuzuyla aynı çıktı; kaydedilmiş üç taslak yedekten aynı içerikle açıldı. Önceki 1.17 süreç dosyası ve iki rapor korundu. Bu kabul deneyi LLM çağırmadı. ZIP'teki 7.798 dosya manifestle doğrulandı; arşiv boyutu 377.140.542 bayt, SHA-256 `81929366d1a3daf06361095000e1034490a579738339280e5e975a4872bce8a4`.

Paket, `output/local-build/releases/Satinalma-1.18.0-20261106-final.zip` konumundadır. Ayrı klasöre çıkarıp `Baslat.cmd` ile açılır. Ollama/Gemma ağırlıkları ZIP'e dahil değildir; model açıklaması için ayrıca bulunmalıdır. Hesaplanan inceleme model olmadan kullanılabilir. Mevcut kullanıcı kurulumu bu adımda değiştirilmedi.

ZIP'ten çıkarılmış kopya, kendi başlatıcısıyla 8796 portunda ayrı test deposunda açıldı. Edge üzerinde gerçek CPU model, indirme, kaydetme/yeniden açma, rapor ve mobil görünüm geçti. Başlatıcı yalnız bu test kurulumunu kapattı. [Paket kabul kayıtları](benchmarks/procurement_process_release_v1/README.md) saklandı.

Gerçek kurumda yanlış alarm/kaçırma, kaynak getirim başarımı ve gerekçenin bağımsız hukuki yeterliliği ölçülmedi. Yazılımın çalışması bu başarıları kanıtlamaz; kullanım kararı ve bilimsel sonuçlar bu sınırları korumalıdır.
