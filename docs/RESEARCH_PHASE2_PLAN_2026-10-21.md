# İkinci geliştirme turu: uygulama ve kabul koşulları

Kapsam: alarm yükü, eksik geçmiş dayanıklılığı, şirket/zaman genellemesi,
tam tarama hızı ve DataCo satış/tedarik deneyi. Üretim modeline otomatik terfi yoktur.

1. Tam tarama: yeni sentetik FinRCA kalibrasyon/test defterleri, sabit eski model.
   Kalibrasyondan seçilen eşik ve etiketten bağımsız %1/%5 kapasiteli kuyruklar.
   Bilinen vaka yakalama ve alarm yükü ayrı raporlanır. Etiketsiz ana kayıtlar
   negatif yapılmaz; tüm defter precision/recall bilinmiyor kalır. Sekiz
   varlık/alarm katmanından olasılıklı uzman örneği, dahil edilme olasılıkları
   ve ağırlıklı tahmin aracı teslim edilir. İnsan etiketi üretilmez.
2. Sağlamlık: aynı eğitim satırları ve bütçeyle standart CatBoost, geçmişi
   kısmen/tamamen eksiltilerek eğitilen CatBoost ve HGB, geçmişsiz temel
   CatBoost. Üç eğitim tohumu. Yeni kalibrasyon, modeller/eşikler dondurulduktan
   sonra iki yeni sentetik test dünyası. Tam/kısmi/eksik geçmiş ayrı ölçülür.
   Hedef: eksik geçmiş yakalaması >=%65 ve precision >=%85; tam geçmişte
   standart adaya göre yakalama kaybı <=3 puan. Sonuç olumsuzsa da yayımlanır.
3. Avrupa gerçek verisi: kartel ve tedarikçinin birlikte bağlı bileşenlere
   ayrılması; ayrı ileri dönem testi; birleşik zaman+bileşen ayrımının
   uygulanabilirliği. Bütün bu veri daha önce incelendiğinden sonuçlar yeni
   kör dış doğrulama değil, geriye dönük daha sıkı yeniden değerlendirmedir.
   Dönem göstergesi tender_year modelden çıkarılır. Yeni model/eşik seçimi
   test etiketlerine göre yapılmaz. Boş/tek sınıflı ayrımda metrik uydurulmaz.
4. Hız: eski 35.196 kayıtlık taramanın bütün özellikleri ve model skorlarıyla
   birebir eşitlik; aynı sınırlı kaynak erişimi. Hedef >=2 kat hızlanma.
   Eski yayımlanmış kod/kaynak baytları değiştirilmez.
5. DataCo V5: doğrulanmış yerel yayıncı dosyası; sipariş bazında toplama,
   durum/teslimat/kişisel veri/kimlik sızıntısını dışlayan izin listesi.
   Zaman sıralı ve müşterileri ayrılmış eğitim/kalibrasyon/test.
   CatBoost/HGB, üç tohum, eşikler yalnız kalibrasyonda. Hedef SUSPECTED_FRAUD
   şüphe durumudur; kesinleşmiş fatura hilesi değildir.

Yeni kod ve kaynaklar planlarla; modeller/eşikler freeze kayıtlarıyla;
test tahminleri etiket değerlendirmesinden önce prediction_lock ile bağlanır.
Önceki testler yeni kör test diye sunulmaz. Arayüz yalnız tamamlanmış,
kimliği ve dosya bütünlüğü doğrulanmış raporları okur; istekler eğitim başlatmaz.
