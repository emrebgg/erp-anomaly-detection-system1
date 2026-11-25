# Hata analizi ve yeni ağ doğrulaması V5

11 Kasım 2026. Yeni ağlar oluşturulmadan sabitlenen plan.

1. Aktif beş kaynağın bütün etiketli değerlendirme hataları sayılır. Yayıncı
   senaryo/şablonları yalnız bu tanı içindir; özellik veya model hedefi olarak
   bu çalışmada eklenmez. Her dilimde destek ve hata sayısı görünür. Yalnız
   pozitif tür diliminden kesinlik hesaplanmaz.
2. SynB2B'de 64 kaçırılan hedefin tamamı T2 yakın tutarlı fatura türündedir.
   Mevcut kütüphane özelliklerinde 7/30/90 günlük geçmiş çift bağlamı yoktur.
   Projede daha önce geliştirilmiş, 74 yalnız geçmişe bakan özellikli V2 ve
   ayrı öğrenme/doğrulama ağlarında eğitilmiş V3 modelleri bu hedefli yöntemi
   sağlar. Eski kaynak/kod/model/mühür özetleri doğrulanmadan kullanılmaz.
3. Kütüphane V3 ve geçmiş-bağlamlı V2/V3 modelleri yeniden eğitilmeden,
   eski eşikleriyle dondurulur. V3 aday seçimi geçmiş çalışmanın doğrulama
   seçimidir; yeni ağlarda model, eşik, özellik veya rastgelelik ayarı yapılmaz.
4. Yeni tohumlar **2026111101, 2026111102, 2026111103**. Yayıncının sabit
   üreticisi, her ağda 100.000 işlem / %1,5 enjekte hedef / 540 gün / başlangıç
   2024-01-01 ile çalışır. Eski V2/V3 ağ tohumlarıyla kesişme reddedilir.
   İşlem, alıcı, tedarikçi, fatura ve banka kimlikleri ağ önekiyle ayrılır.
   Ağlar model/parametre/eşik özetleri kaydedildikten sonra üretilir.
5. Bütün 300.000 işlem ve 4.500 enjekte hedef paydaya girer. Her ağ ve
   yayıncı türü ayrı raporlanır. Kesinlik, yakalama, F1, AP, genel/dengeli
   doğruluk, TP/FP/TN/FN birlikte saklanır. Herhangi bir başarısız ağ çıkarılmaz.
6. Kütüphane modelinin tam alıcı grubunu gören retrospektif bağlamı ile
   V2/V3'ün yalnız geçmiş bağlamı ayrı yazılır. Yeni sentetik ağlara aktarım,
   bağımsız gerçek şirket veya farklı üretici başarısı değildir.
7. Yeni ağlarda incelemeye yönelik örnek kayıtlar ve önceki işlem kanıtları
   saklanabilir. Sayısal/kimlik/kaynak denetimleri makine kontrolüdür;
   anlam/hukuk onayı değildir. Uzman formu ilk durumda bekler; hayalî uzman,
   puan veya onay üretilmez. Aktif 16 rapor değiştirilmez.

Kaynak: [SynB2B-Fraud yayıncı kaydı](https://zenodo.org/records/21668281),
CC BY 4.0. Üretici SHA-256:
`f2dccd5b603062ef36955ee5459e8c0a40cb353b4652371e18d80d5653a94e1a`.
