# System 2 V2 · hata analizi, görev sözleşmesi ve ilişkisel RAG

28 Ekim 2026. Bu belge, tamamlanmış `pilot-20261028-b` deneyinin ilk geliştirme incelemesidir. V1 kodu, girdileri, yanıtları, raporları ve sonuçları değiştirilmez. İlk istem taslağının altı bilinen örnekteki kontrolü [ayrı belgede](GELISTIRME_KONTROLU.md) korunur. Sonraki uygulamada ilişkisel RAG ve açıklama katmanı tamamlandı; güncel yöntem, deney sınırları ve komutlar [uygulama belgesindedir](UYGULAMA_VE_DOGRULAMA.md). Bu tarihsel plandaki gelecek zaman ifadeleri tamamlanmış başarı ölçümü iddiası değildir.

## Karar

System 2'yi tek adımda genel sınıflandırma yapan LLM yerine, açık görev tanımı ve odaklı kanıt getirme ile çalışan, ML kararına kanıtla itiraz edebilen bir inceleme katmanına dönüştürmek önerilir. Öncelik: görev/etiket anlamı → kaynak kanıtı ve hesaplama → istem → seçici birleşim → ayrı doğrulama.

## Önceki 100 kayıtta doğrulanan bulgular

1. **Yakın tekrar anlamı açık değil.** EVREN, SynB2B'deki dokuz `invoice_repeat` örneğinin tamamını normal sınıfladı. Bazı gerekçeler farklı tutarları otomatik olarak tekrar dışı sayıyor. Oysa veri kaynağı yakın tutarlı, yakın zamanlı işlem tekrarları da içeriyor. Bu, prompttaki “duplicate invoice” ifadesiyle görev anlamının örtüşmediğine ilişkin somut bir işarettir. Kaynağın üreteç eşiklerini modele ezberletmek genellenebilir araştırma katkısı sayılmaz.
2. **Kaynağa ait olmayan kanıtlar isteniyor.** Yerel model SynB2B örneklerinde fatura numarası, ödeme tahsisi ve açık tekrar bayrağı istiyor. Bu alanlar kaynakta yok; ayrıca hata/gerçek etiket bayrağı zaten LLM'ye verilmemelidir. Bir ödeme tablosunun yokluğu, işlem geçmişiyle tekrar veya hesap değişimi incelemesini kendiliğinden olanaksız yapmaz.
3. **Gözlenen uyuşmazlık ile kesin neden/çözüm karıştırılıyor.** Yerel model bir örnekte ödeme öncesindeki hesap değişikliğini ve eski hesaba gönderilen başarısız ödemeyi okuyabildiği hâlde kesin banka dönüş nedeni ve yeniden ödeme sonucu olmadığı için çekimser kaldı. Bu kanıtlar gözlenen hesap uyumsuzluğunu incelemeye yeterli olabilir; hukuki veya kesin kök neden sonucu için yeterli olmak zorunda değildir.
4. **Genel eksik-kanıt bayrağı ve bağlam gürültüsü olası etkenler.** Bütün paketlerde `complete_required_evidence_verified=false` var. FinRCA örneklerinde 30 muhasebe satırı ve çok sayıda aynı satıcı adayı bulunuyor. Yerel model, paket içinde mevcut iki tahsisten birini yok sayan gerekçe de üretti. Tek nedenin RAG eksikliği olduğu kanıtlanmadı; dikkat/okuma ve görev tanımı sorunları da ayrı sınanmalıdır.
5. **Hata ailesi tanımları çakışıyor.** Mevcut etiket eşlemesinde banka–ERP tutar farkı `account_matching` içindedir. EVREN'in dört FinRCA hesap/eşleşme hedefini `payment_balance` sayması, aile doğruluğunu düşürdü. Bu dört vakanın bir hedef aileye alarm vermesi ikili tespit açısından doğru olabilir; aile hatası ile kaçırma ayrı raporlanmalıdır.
6. **Birleştirme kuralı doğru alarmları silebiliyor.** Mevcut seçici birleşim, geçerli bir LLM `normal` yanıtının ML alarmını doğrudan değiştirmesine izin veriyor. Pilot bu yolla SynB2B'de yedi, FinRCA'da iki doğru hedefi kaybetti. Geçerli biçim ve atıf, bu değişikliğin doğru olduğunu garanti etmiyor.

## Önerilen mimari

```mermaid
flowchart LR
  A[Fatura / ödeme adayı] --> B[System 1 · hipotez ve skor]
  A --> C[İlişkileri izleyen kaynak getirme]
  C --> D[Kesin hesaplar ve ilişki kapsamı]
  D --> E[Kaynağa özel System 2 istemi]
  K[Onaylı iş kuralları / geçerli istisna kartları] --> E
  B -. ayrı yardımlı deney koşulu .-> E
  E --> F[Atıf, hesap ve karşı kanıt doğrulama]
  F --> G[Kalibrasyonda belirlenen birleşim]
  B --> G
  G --> H[İnceleme adayı / ML kararını koru]
```

### Operasyonel RAG

İlk RAG kanalı, belge parçaları arasında yalnız metin benzerliği aramak yerine kayıt ilişkilerini izlemelidir. V1'de zaten sınırlı ilişkisel getirme vardır; V2 bunun daha odaklı ve denetlenebilir hâlidir. FinRCA-Bench'te aynı LLM altında farklı getirme mimarilerinin büyük fark üretmesi bu önceliği destekler; o yayının kayıt-getirme recall'ı bizim anomali recall'ımız değildir [1].

**FinRCA:** Birincil kayıt → fatura/tahsis → ödeme → banka referansı → ilgili muhasebe kaydı → satıcı hesap geçmişi. Açık kimlik bağları ile yakınlık temelli adaylar farklı ilişki türleri olarak tutulur. Fatura ve ödeme ile bağlantısı olmayan aynı satıcı belgeleri ilk bağlamı doldurmamalıdır. Banka ücretleri/FX/iptal gibi açıklamalar için ek alan gerekirse önceden tanımlanmış, izin listeli genişletme yapılır. `memo`, `change_reason`, `duplicate_reference` gibi alanlar otomatik eklenmez: operasyonel olarak meşru olup olmadıkları ve senaryo cevabını doğrudan ele verip vermedikleri önce denetlenir.

**SynB2B:** Kesin geçmişten aynı alıcı–satıcı kayıtları; son işlemler, tutarca yakın adaylar, işlem aralıkları ve satıcının geçmiş hesap örüntüsü birlikte getirilir. Aynı zaman ve gelecek kayıtlar kullanılmaz. Son beş tutarca yakın kayıt tek bağlam olmamalıdır. Aday pencereleri/toleransları geliştirme verisinde belirlenip sabitlenir; benzerlik kesin tekrar bağlantısı yapılmaz.

**Hesapları kod yapsın:** Para birimi uyumu, Decimal ile tahsis toplamı, fatura–tahsis farkı, ödeme–banka farkı, zaman farkı ve hesap değişiminin ödeme öncesi/sonrası durumu hesaplanır. Her hesap girdilerinin kayıt atıflarını ve birimini taşır. Fark sıfır değil diye otomatik hata etiketi üretilmez. Kısmi ödeme, kur ve ücret gibi açıklamalar ayrıca kontrol edilir.

**Kapsam bilgisi ilişki bazlı olsun:** “Yerel snapshot'ta birincil faturanın tüm tahsisleri getirildi”, “ilgili ödeme referansları arandı”, “satıcı geçmişi şu aralıkta tarandı”, “şu alanlar kaynakta yok”, “şu kayıtlar bütçe nedeniyle kesildi”. Bunlar ölçülebilir arama kapsamıdır; tüm gerçek dünya kanıtının getirildiği iddiası değildir.

### İş kuralı ve mevzuat RAG'i

İkinci kanal, meşru bölünmüş ödeme, bekleyen mutabakat ve belgelenmiş ücret gibi kısa iş kuralı kartları olabilir. Kartlar geliştirme verisinden veya doğrulanmış alan bilgisinden hazırlanır; test cevaplarından örnek devşirilmez. Küçük bir koleksiyonda önce açık anahtar sözcük/filtre araması yeterli olabilir; embedding ve reranker katkısı ayrıca ölçülür.

VUK/KDV/MASAK kaynakları sonraki açıklama katmanında; sürüm, yürürlük tarihi, kapsam ve gerekli veri alanlarıyla getirilmelidir. Yabancı sentetik hata etiketleri Türk mevzuatı ihlali etiketi değildir. Mevzuat RAG'i eklemek, mevcut benchmark precision/recall'ını hukuki olarak doğrulamaz.

## System prompt ve çıktı düzeni

Yeni başlangıç istemi `SYSTEM_PROMPT_V2.txt`, kaynak anlamları `SOURCE_CONTRACTS.json`, çıktı taslağı `OUTPUT_SCHEMA.json` dosyalarındadır. Temel değişiklikler:

- Görev “kanıtlanmış hile/nihai neden” yerine “desteklenen inceleme adayı” olarak tanımlanır.
- Normal, çekimserlik ve kapsam dışı ayrılır; çekimserlik için aileye özgü kritik eksik belirtilir.
- Farklı tutarın yakın tekrarı dışlamadığı, yapısal olarak bulunmayan alanların her incelemeyi engellemediği açıklanır.
- Her kayıt `R001` gibi kısa bir atıf kodu taşır. Çalıştırmada şema bu kaydın izinli atıf listesiyle sınırlandırılır ve kodlar özgün kaynak kimliğine çözülür. Özgün kimlikler denetim kaydında korunur.
- LLM'nin “karşı kanıt doğrulandı” demesi tek başına karar değiştirme yetkisi vermez. Atıf, ilişki kapsamı ve hesap kontrolleri çağıran kod tarafından da doğrulanır.
- ML tahminini gören yardımlı koşul, ML'yi görmeyen karşılaştırmadan ayrı tutulur. Hipotez tekrarının doğrulama gibi ölçülmesi önlenir.

## Birleştirme için iki ayrı görev

**Kurtarma:** ML'nin alarm vermediği, önceden belirlenen aday havuzunda güçlü operasyonel kanıtla yeni inceleme adayı bulmak. Havuz gerçek etiketlere göre seçilmez; düşük skor bölgesinden de denetim örnekleri alınır.

**Yanlış alarmı azaltma:** ML alarmını ancak ilgili aileyi açıklayan gözlenmiş geçerli istisna/karşı kanıt, yeterli arama kapsamı ve doğrulanmış atıflar varsa düşürmek. Sadece “ben hata göremedim” veya “belge eksik” ML alarmını kapatmaz. İlk geliştirmede ayrıca ML alarmlarını hiç silmeyen bir kurtarma kolu ölçülür; bunun precision'ı koruyacağı varsayılmaz.

Kaynak bazında birincil amaçlar farklıdır: SynB2B'de zor tekrar yakalaması; FinRCA'da zaten yüksek ML recall'ını korurken yanlış alarm ve aile/kanıt doğruluğunu iyileştirmek. Bir kaynaktaki artış diğerinin düşüşünü tek toplam oranla örtmez.

## Deney sırası ve karar ölçütü

1. İlk 100 kayıt artık geliştirme ve hata inceleme havuzudur. Bu kayıtlara bakılarak yazılan V2 istemi aynı kayıtlarda bağımsız başarı olarak sunulmaz.
2. İlk karşılaştırma 2×2 düzenidir: eski/yeni görev istemi × eski/yeni kaynak getirme. Aynı model, bilgi erişim yetkisi ve kaydedilmiş bütçe kullanılır. Böylece prompt ve RAG katkıları ayrılabilir. Atıf kodları gibi ek değişiklikler de kaydedilir; toplu V2 farkı tek bir nedenin etkisi diye sunulmaz.
3. ML hipotezi gösterme/göstermeme ve yerelde düşünme açık/kapalı koşulları, temel karşılaştırmadan sonra ayrı ek deneylerdir. Düşünme açık koşulun toplam çıktı/düşünme bütçesi ayrıca tanımlanır; eski 700 token sınırı otomatik kopyalanmaz.
4. Geliştirme dışı doğrulama örneklemi ve nihai test, istem/getirme/birleşim kuralı sabitlendikten sonra ayrılır. Mümkünse yeni üretici tohumlarıyla yeni dünyalar kullanılır; aynı yayıncı üreticisinin yeni tohumu gerçek işletme veya farklı üretici doğrulaması değildir. Pilot verisindeki gerçek etiketler LLM'ye veya örnek getirme indeksine girmez.
5. P/R/F1, aileye özgü yakalama, ek kazanılan/kaybedilen hedefler, yanlış alarm, çekimserlik, geçersiz atıf ve maliyet/süre birlikte raporlanır. Örnekleme ağırlıkları ve evren tahmini sınırı korunur. Model seçimi final test sonucuna göre yapılmaz.
6. Getirme başarısı, kaynakta bağımsız kayıt düzeyinde kanıt gereksinimi mevcut olduğunda ayrı ölçülür. Mevcut V3 dünyalarının yalnız sınıf etiketi ve başlangıç rotası, tek başına eksiksiz gold kanıt listesi değildir. Yeni üretimde değerlendirici kanıtı ayrı ve LLM'den kapalı tutulmalıdır.

Kabul kararı için birincil hedef, önceden belirlenen yanlış alarm/inceleme bütçesinde daha fazla hedef yakalamaktır. Precision kaybı sınırı ve örneklem büyüklüğü geliştirme sonuçlarıyla gerekçelendirilmelidir. Önce küçük geliştirme denemeleriyle çekimserlik ve atıf hatası düzeltilir; ardından ayrı doğrulamada tespit başarısı ölçülür. Güçlü istem veya RAG'in tek başına artış sağlayacağı garanti edilmez.

## Başvuruya araştırma sorusu

“Kaynağa özgü görev tanımı, ilişkisel kanıt getirme ve kanıtla sınırlandırılmış seçici LLM incelemesi, yalnız makine öğrenmesine göre sabit inceleme kapasitesinde tespit başarısını ve yanlış alarm yükünü nasıl değiştirir?”

## Kaynaklar ve inceleme kaydı

[1] Ghawate,P. (2026). FinRCA-Bench. https://arxiv.org/abs/2608.18534

[2] Ollama. Structured Outputs. https://docs.ollama.com/capabilities/structured-outputs

[3] OpenAI Docs. Evaluation best practices. https://developers.openai.com/api/docs/guides/evaluation-best-practices

Yerel kanıtlar: `payables_system2/protocol.py`, `payables_system2/adapter.py`, `payables_model/evidence.py`, `payables_pilot/core.py`; `outputs/payables_system2_v1/pilot-20261028-b/` girdileri ve yanıtları; `outputs/system2_prompt_audit_20261028.json`. Salt okunur ücretsiz DeepSeek incelemesi tamamlandı; önerileri ana ajan kaynaklarla karşılaştırdı. Önerilerdeki fatura numarası şartı SynB2B'ye uygulanmadı; bu kaynağın görev anlamıyla uyuşmuyor.
