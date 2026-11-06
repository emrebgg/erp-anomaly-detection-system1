# Tek öncül–tek koşul deneyi · iki yerel model

6 Kasım 2026. Önceki hedef turu ilerleme sağladı: 1.13.0'da 22/f için bağımsız koşul girişi, aktarım ve eski kayıt korunması tamamlandı. Bu tur, LLM'in koşula olgu bağlamasını daha küçük birimlerde ölçer. Çalışan 1.13.0 değiştirilmedi; hedef tamamlanmadı.

## Düzen ve referans sınırı

Model yalnız bir öncül ve bir hipotez alır; `entails`, `contradicts`, `undetermined` seçer. Kimlik, alıntı, kural ailesi veya hukuki sonuç üretmez. Kimlikleri uygulama bağlar; yalnız görevde `facts` olarak verilmiş öncüller koşul değerini belirler. Beyan ilişkisinin olumlu olması beyanı olgu yapmaz. Aynı koşula destek ve karşıtlık varsa uygulama iki öncülü de koruyup `conflict` üretir. Bilinmeyenin olumsuzu yine bilinmiyor kalır.

20 görülmüş geliştirme vakası kullanıldı: önceki üç Sayıştay anlatısı izdüşümü, 15 sentetik vaka ve iki yeni sentetik beyan/olgu ikizi. Bunlar gerçek ERP satırları veya bağımsız hukuk uzmanı etiketleri değildir. İkizlerde aynı aciliyet cümlesi bir kez olgu, bir kez taraf beyanıdır; modele giden aynı metin çifti tek isteği paylaşır, uygulama kaynak sınıfına göre farklı koşul değeri üretir.

Kural ailesi geliştirici tarafından **verilir**; hukuki kaynak bulma veya kural seçme başarımı ölçülmez. Önceki M1 bileşik tanımındaki ek olumsuz dışlama kaldırıldı; ilk ürün grubuna olumlu üyelik sorulur. S0 ve A0 bağlam kapıları verilen aileden gelir. A3, düşük ödenek istisnasının uygulanması yönünde pozitif yazılır ve grafikte olumsuzu alınır. Hesap temelinin doğru olduğunun açık öncül olması, gerçek muhasebe hesabının doğrulanması değildir. Değişen görev, tanımlar ve çıktı bütçesi nedeniyle eski grafik deneyiyle tek değişkenli neden–sonuç karşılaştırması yapılamaz.

178 öncül–koşul kullanımı, aynı metin çiftleri birleştirilince **138 farklı isteğe** iner. Her model her farklı çifti bir kez aldı; yeniden deneme veya yanıt onarımı yapılmadı. İki model toplam **276 kayıtlı gerçek yerel yanıt** verdi. Tekrar kullanımlar bağımsız model üretimi sayılmaz. İsteklerde vaka adı, beklenen etiket, kaynak sınıfı ve geliştirici referansı bulunmaz. Hipotezlerin mevzuata eşlenmesi önceden geliştirici tarafından hazırlanmıştır; model norm metninden kendiliğinden koşul çıkarmamaktadır.

Kaynak dayanağı önceki sabitlenmiş 2023 hüküm metinleri ve rapor kabul kaydıdır. Plan hem kaynak/korpus kimliklerini hem kod baytlarını sabitler. [V2 planı](benchmarks/pair_relations_v2/plan-lock.json) `17238db0ebfded15319a2fd6ee625e2dce8754a0434bdfabe815b91f283f682a`. Eşik çağrılardan önce yazıldı: tüm yanıtlar tamamlanmış ve bağlı, en az %95 farklı çift referans uyumu, 20/20 vakanın bütün koşul değerleri **ve** sonuç durumu aynı. Geçmesi bile otomatik ürün kabulü veya hukuk doğrulaması sağlamaz.

## Sonuç

| Ölçü | Gemma 4 12B Q4 | Qwen 3.5 9B Q8 |
|---|---:|---:|
| Tamamlanmış/biçimsel bağlı yanıt | 138/138 | 138/138 |
| Farklı çiftte geliştirici etiketiyle uyum | 131/138 (%94,93) | 134/138 (%97,10) |
| Bütün koşul değerleri ve durum eşleşen vaka | 15/20 | 18/20 |
| Yalnız son durum eşleşen vaka | 18/20 | 19/20 |
| İstek süresi medyanı | 0,381 sn | 0,295 sn |
| İlk istek, model yükleme dahil | 18,137 sn | 21,496 sn |
| Önceden yazılmış eşik | Geçmedi | Geçmedi |

Üç dış anlatı izdüşümünde her iki model 2/3 bütün değer, 3/3 son durum eşleşmesi verdi. Önceki yedi sentetik örnekte bütün değer+durum 5/7 ve 6/7; sekiz daha önce görülmüş koşul karşı örneğinde 6/8 ve 8/8. İki yeni kaynak sınıfı ikizinde iki model de 2/2 verdi. Bu katmanlar bağımsız test kümesi değildir; aynı metin çiftleri vakalar arasında paylaşılır.

Qwen bu küçük ilişki görevinde daha hızlı ve referansa daha yakın. Bu sonuç, uygulamadaki serbest gerekçe yazımında Gemma'dan genel olarak daha iyi olduğunu göstermez. Çalışan model seçimi değiştirilmedi.

### Sonucu değiştiren somut örnekler

- **Qwen, açık bölme öncülünü ters aktardı.** “İhtiyacın, eşik altında kalmak amacıyla ayrı alımlara bölündüğü açık görev öncülüdür.” cümlesini hem tek ihtiyaç hem eşik altında kalma amacıyla çelişiyor diye etiketledi. Sonuç, referanstaki koşullu inceleme adayından bu dar kapsamda işaret yok durumuna kaydı. Bu nedenle %97,10 çift uyumu ürüne almak için yeterli görülmedi.
- **Gemma, toplam tutarla bölme amacını karıştırdı.** Tek ihtiyacın toplamının eşiği aşmasını, parçalamanın eşik altında kalma amacıyla çelişkili saydı. Başka öncüldeki açık amaçla yapay `conflict` doğdu ve aday kanıt eksik sonucuna döndü. Toplamın eşik üstünde olması, parçaların eşik altında tutulma amacını dışlamaz.
- Gemma, bazı %15,36 oranı öncüllerinde yüzde ondan büyük olmayı belirlenemiyor seçti; birinde aday kanıt eksik durumuna kaydı. Tek öncülde “21/f–22/d oranı” ile hipotezdeki “harcama/ödenek oranı” aynı kavram kabul ediliyor. Bağlamın çıkarılması bu terminoloji eşlemesini zorlaştırmış olabilir; hesap temeli ayrıca doğrulanmış sayılmaz.
- Gemma, tedavinin sürmesi ve nakit sıkıntısını bildiren taraf beyanından aciliyet çıkardı. Kaynak sınıfı filtresi bu seçimi koşulun gerçekliğine dönüştürmedi. Bu örnek, uygulama katmanındaki beyan ayrımının somut katkısıdır; bütün anlam hatalarını yakaladığını göstermez.

**İki referans bağlantısı tartışmalıdır:** dış tıbbi anlatı “bazı ilaç alımları” derken hipotezler tekil alımın yöntemi ve ürün grubunu sorar. İki model de burada `undetermined`, geliştirici referansı `entails` verdi. Çoklu anlatıyı tek işlem gibi temsil etmenin haklı bir çekimserlik üretmesi mümkündür. Bu iki uyumsuzluk kesin model hatası veya hukuki hata diye sunulmaz; dondurulmuş etiketler ve ana sonuçlar değiştirilmedi, daha iyi görünen yeni puan hesaplanmadı.

Sonradan yapılan betimsel karşılaştırmada modeller 131/138 çiftte aynı etiketi seçti; ortak iki referans uyumsuzluğu yukarıdaki tartışmalı anlatı çiftleridir. Bu bir önceden tasarlanmış ensemble değerlendirmesi veya iki modelin anlaşmasının doğruluğu kanıtladığı iddiası değildir. Farklı referans/model hataları kalabileceği için ikinci model onayı uygulanmadı.

## Yürütme, test ve yeniden inceleme

İlk V1 başlatma, ortak taşıma katmanının en az 100 çıktı tokenı koşuluna 64 verilmesi yüzünden **model isteğinden önce** durdu. İlk plan/kod ve [başarısızlık kaydı](benchmarks/pair_relations_v1/launch-failure.json) korundu; sıfır yanıttan kalite sonucu çıkarılmadı. Sahte istemcili ilk 11 test bu gerçek kurucu sınırını kapsamıyordu. Gerçek istemciyi ağ isteği yapmadan kuran kontrol eklendi; V2 100 tokenla ayrı sabitlendi ve iki kol eksiksiz çalıştırıldı.

V2 için **34 odak test geçti** (145,31 sn): olgu/beyan ayrımı, çelişkinin sıradan bağımsız birleşmesi, bilinmeyen, dokuz OR birleşimi, pozitif istisna yönü, yinelenen JSON anahtarı/kimlik reddi, istek etiketi sızıntısı, gerçek kurucu, yanlış model, başarısız taşıma, değişen plan/kod/yanıt ve plan dışı kayıt reddi. İlk tam V2 koşusunda parametre üreticisinin gelecekteki pytest uyumsuzluğu uyarısı vardı; yalnız test tanımı listeye çevrildi, 22 mantık testi tekrar geçti (9,33 sn, uyarısız). Bu tekrar ek 22 farklı test değildir. Testler hukuki kalite puanı üretmez.

Ücretsiz DeepSeek tasarım incelemesi ve doğru modelle tamamlanan Gemini tasarım incelemesi toplandı. Test yazıcı DeepSeek işi süreyi aştı, dosya üretmedi; testleri ana ajan yazdı ve çalıştırdı. İkinci Gemini incelemesi tamamlandı fakat dört iddiası gerçek kod/öncüllerle desteklenmedi: `(destek, karşıtlık)` ikilisini ters okudu; açık “görüş yoktur”, ürün grubu olumsuzluğu ve eşik-altı amaç cümlelerini görmeden eksik bilgi sandı. Yalnız iki dosyayla sınırlı inceleme görevi, içe aktarılan öncülleri kapsamıyordu. Bu sonuç bağımsız etiket doğrulaması sayılmadı; ham yanıt ve ana ajan karşı kontrolleri korundu. Dört işin tamamı toplandı; ücretli modele geçilmedi.

[Yayımlanan kanıt dizini](benchmarks/pair_relations_v2/manifest.json), tam planı, dondurulmuş modülleri, 276 ham yanıt/istek kaydını, sonuçları ve sonradan yapılan açıklayıcı incelemeyi içerir. 294 dosya manifestoya bağlandı; kopyalanan yayın aynı inceleme sonucunu çevrimdışı model yanıtlarından verdi. Bu yeniden inceleme model çağırmaz; raporun kaynak makbuzunu yeniden kontrol etmek için özgün PDF'nin kayıtlı SHA ile yerel dosyada bulunması gerekir. Dosya özetleri imza veya model kökeninin bağımsız doğrulaması değildir.

Yerel ek kanıt `output/pair-relations-v2-20261106/`: `pair-disagreements.json`, `model-agreement.json`, `strata-and-timing.json`, işçi makbuzları ve `user-app-check.json`. Çalışan 1.13.0 motoru `0088ab43…8e87`, V4 taslak politikası `e668ddbc…3a62` aynı. Kullanıcının bir mevcut dosyası, notları, olay tablosu ve yedek içeriği değişmedi; test kaydı eklenmedi. 30/30 kaynak dosyası bütünlüğü açık.

Bu çalışma, beyan ve çelişki işlemlerini modelden ayırmanın uygulanabilirliğini gösterir; eksiksiz hukuki gerekçe üretimini kanıtlamaz. Sonraki teknik açık, anlatıdaki nicelik/bağlam ile tek işlem hipotezinin uyumunu ve açık bölme amacının ters çevrilmesini ölçmektir. Gerçek kurumdaki yanlış alarm/kaçırma oranı ve bağımsız hukuk yeterliliği hâlâ açık; kullanıcıdan daha önce sağlayamadığını belirttiği veri/uzman tekrar istenmedi.
