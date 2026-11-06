# Bulgu → RAG → yerel LLM açıklaması

6 Kasım 2026. Geliştirme sürümü **1.16.0**, uygulama commit'i `c37e0fa`. Seçili ana satın alma bulguları artık kendi kayıtları ve hesaplamalarıyla mevzuat getirimine, ardından gerçek yerel LLM açıklamasına bağlanır. Bu çalışma yeni bir Windows dağıtım paketi veya bağımsız hukuk doğruluğu onayı değildir. [Güncel proje kapsamı](PROJECT_SCOPE.md).

## Akış

İnceleme sonucundaki **RAG ile kaynaklı LLM açıklaması** bölümünden bulgu seçilir. Sorgu, o bulgunun başlığı, gözlemi ve hesaplanan olgu etiketlerinden oluşturulur. Başka bulgunun olguları veya kaynak kayıtları eklenmez; inceleme tarihi işlem tarihi yerine geçirilmez. Kaynaklar BM25 sözcük getiriminden gelir; işlem türü, kurum beyanı ve bulguda kullanılan bütün işlem tarihleri ayrıca denetlenir.

Fatura kimliği, ödeme/kabul, seçili doğrudan temin, tıbbi alım ve ihale sonucu mal kabulü/komisyonu için ürün eşlemeleri vardır. Her işlem veya hüküm desteklenmez. İşlem türü/tarih kaynağı yoksa, uygun metin gelmezse, tarihler aynı doğrulanmış hüküm sürümünde birleşmezse veya model bağlamı sınırı aşılırsa model çağrılmadan açık çekimserlik kaydedilir. Bu davranış normal işlem veya mevzuatta hüküm bulunmadığı sonucu değildir.

Gemma 4 12B Q4, olgu özetini ve olgu–hüküm bağlantısını yazar. Hüküm uygulaması açık koşulla başlar; fatura kimliği hükmü yalnız bağlam sağlar. Her bağlantı verilen olgu ve getirilen kaynak kimliklerine bağlanır. Kaynak kapsamının sınırları model metninin üstünde gösterilir. Model, kayıtlı doğrulama konularından öncelik seçer; diğer konular da ekranda ve raporda görünür. Serbest eksik-belge metni üreterek referansın varlığını fiziksel belge yokluğuna çevirmesi bu bölümde önlenir. Serbest olgu/bağlantı metninin anlamı yine bağımsız doğrulanmış değildir.

İstek, kanıt paketi, getirim sonuçları, resmî parçalar, işlem tarihleri, model kimlik kaydı ve ham yanıt saklanır. Yanlış model, eksik yanıt, izin dışı atıf, yeni sayısal değer veya metin sözleşmesi ihlalinde başarısızlık açıkça korunur; şablon model üretimi sayılmaz. Türkçe tutar ve gün/ay/yıl gösterimi, verilen değerle eşdeğerse kabul edilir. Bu sayısal tarama, doğru miktarın doğru hukuki koşula bağlandığını kanıtlamaz.

## Kayıt ve uyumluluk

Yeni sonuç kendi RAG politika ve paket özetine sahiptir; alttaki tespit, olgular ve analiz kimliği değişmez. Yeni oturum eski oturumun üstüne yazılmaz. Kaydetme, görüntülenen RAG paketinin özetini ister; kayıt/yeniden açma/rapor/yedekten dönüşte kaynak getirme ve metin bağlantıları tekrar denetlenir. Son başarısız deneme önceki kabul edilmiş taslağı silmez; başarısızlık bildirimi kendi bulgusuna bağlı kalır.

İnsan değerlendirmesi dışa aktarımında RAG metni, üretim kökeni ve kaynaklar korunur. Yalnız kayıt dışa aktarımı model metnini göstermez. Rapor, alıntı belgesinin gerçek kaynak URL'sini ve işlem tarihlerini taşır. Kullanıcı deposuna test kaydı yazılmadı; bütün canlı denemeler ayrı sentetik test depolarında yürütüldü.

RAG politika sürümü değiştiğinde eski kayıtları desteklemek için ilgili eski politika da korunmalıdır. Güncel uygulama, bu yayının öncesindeki deneme politikalarını kullanıcı kaydı gibi kabul etmez; deneme kanıtları kendi dondurulmuş koduyla denetlenir. Eski, RAG alanı bulunmayan kayıtlar desteklenmeye devam eder. Hesaplama motoru özeti `b360390fb4bcec7c421df5c5c7f4be942f198b3c0d80528a63498b0b567cd44e` olarak kaldı.

## Doğrulama ve başarısızlıklar

- Son tarih gösterimi düzeltmesi ve 1.16.0 üzerinde **46 Python testi** geçti: 29 yeni RAG akışı ve 17 yerel uygulama testi. Önceki ortak koşuda, bu son tarih düzeltmesi öncesinde, **126 ilgili test** geçti. Bunlar farklı koşulardır; tek bir nihai geniş koşu diye birleştirilmez.
- **14 RAG arayüz sözleşme kontrolü**, ayrıca mevcut gerekçe akışının dört alan/sürüm fikstüründeki **318 kontrolü** geçti. Arayüz derlemesi ve lint geçti; mevcut üç Fast Refresh uyarısı sürer.
- Son politika ve 1.16.0 ile gerçek model üretimi, doğrulanmış ekran gösterimi, ham kayıt indirme, kaydetme/yeniden açma, rapor ve 390 piksel görünümü geçti. Bu altı akış aynı tek gerçek üretimi kullanır.
- Üç pilotta toplam **12 gerçek model çağrısı**, 18 vaka makbuzu vardır. Her pilotta iki vakada çağrı yapılmadan çekimser kalındı. Önceki başarısız model çıktıları ve değişen metin sözleşmeleri değiştirilmeden korunur.
- İlk pilot, serbest eksik-belge anlatımında temelsiz yokluk ifadeleri gösterdi. Doğrulama konuları kayıtlı kimliklere bağlandı. Türkçe tutar yazımı ve daha sonra tarih gösterimi, değer eşdeğerliği korunarak düzeltildi. Son tarih düzeltmesinde model istekleri değişmedi; önceki dört ham yanıt yeniden denetlendi ve dördü geçti. Bunlar yeni model yanıtı, yeni örnek veya hukuki doğruluk puanı değildir.
- Son yerel model metninde açık koşul, kaynak kapsamı ve bütün doğrulama konuları birlikte gösterilir. Yine de kaynağın somut olaya uygulanması, anlatının anlamı ve hukuk yeterliliği bağımsız ölçülmedi.
- Ücretsiz DeepSeek incelemeleri toplandı. Belge yokluğu anlatımı bulgusu düzeltmeye yön verdi. Eski oturumun silindiği iddiası doğrulanmadı: `MemoryVault.put()` ayrı, değişmez oturum üretir; koruma testi eklendi. Aynı tarihte iki sürüm iddiası da `Corpus.resolve()` kapısıyla çelişiyordu; buna rağmen tarih birleştirmede sürüm kimliği açık eşleştirildi. İşçiler bağımsız hukuk uzmanı değildir.

[Dondurulmuş kanıtlar ve gözlem kayıplarının açıklaması](benchmarks/rag_rationales_v1/README.md). 67 dosyanın özetleri, 18 pilot makbuzunun kendi politikası, dört ham yanıtın yeni denetimde tekrarı ve son tarayıcı makbuzu çevrimdışı doğrulandı. Kaynak ve makbuz özetleri model kökenini bağımsız doğrulamaz.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_procurement_rag_rationales.py tests/test_procurement_desktop.py -q
.\.venv\Scripts\python.exe -m research_tools.verify_procurement_rag_receipts docs/benchmarks/rag_rationales_v1
cd web
npm run build
npm run test:rag-rationale
npm run smoke:rag-rationale -- http://127.0.0.1:8793
```

Son komut yalnız yeni kodla, ayrı test deposunda açılmış yerel hizmete karşı çalıştırılmalıdır. Bir gerçek yerel model çağrısı yapar. Bu evrede yeni Windows paketi üretilmedi; kurulu kullanıcı sürümünün yükseltildiği iddia edilmez.

## Kalan hedef

Bu adım seçili bulgularda RAG–LLM bağlantısını ve saklama akışını sağlar. ML, kural ve süreç madenciliği sonuçlarının ortak karar destek akışındaki kapsamı henüz tamamlanmadı. Karma hüküm dönemleri, desteklenmeyen bulgu aileleri, bağımsız getirim değerlendirmesi, gerçek kurumda yanlış alarm/kaçırma oranı ve gerekçenin bağımsız hukuk yeterliliği açık kalır. Hedef aktif; tamamlandı sayılmadı.
