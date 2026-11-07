# Türkçe kaynak araması: sabitlenmiş sorgu karşılaştırması

24 sorgu, kaynak metinlerinden hareketle ücretsiz DeepSeek çalışanına yazdırıldı; arama puanları sorgu yazımında verilmedi. Hedefler geliştirici tarafından kontrol edildi. Bunlar bağımsız hukuk uzmanı etiketleri ve bütün ilgili hükümleri kapsayan etiketler değildir. Bu nedenle ölçüler hedef kaynak hit@k ve MRR@3; hukuki precision/recall yoktur.

Girdiler ve 16 geliştirme / 8 ayrılmış sorgu ayrımı, ilk puanlamadan önce 4258663 commitinde sabitlendi. Geliştirme sonuçları görüldükten sonra aday seçildi; bu seçim önceden kaydedilmiş aday seçimi değildir. Son aday ve ayrılmış grup kabul koşulları e98d99d commitinde, ayrılmış grubun sonuçları görülmeden sabitlendi. Sonrasında ayrılmış grup bir kez puanlandı. Eski başarısız aday korunuyor.

| Yöntem / grup | Hedef ilk 1 | Hedef ilk 3 | MRR@3 | Kapsam/tarih sızıntısı |
|---|---:|---:|---:|---:|
| Sözcük BM25 / geliştirme | 13/16 | 15/16 | 0.875000 | 0/48 |
| Yalnız kök / geliştirme, reddedildi | 14/16 | 15/16 | 0.906250 | 0/48 |
| Alan ağırlıklı / geliştirme, seçildi | 13/16 | 16/16 | 0.895833 | 0/48 |
| Sözcük BM25 / ayrılmış | 7/8 | 8/8 | 0.937500 | 0/24 |
| Alan ağırlıklı / ayrılmış | 7/8 | 8/8 | 0.937500 | 0/24 |

Somut kusur: “doğrudan teminle yapılabilecek mal alımının parasal üst sınırı hangi tutar” sorgusunda TR-LIMIT-22D ilk üçe girmiyordu. Yalnız kök adayı bu kusuru gideremedi; ortalama puanı yüksek olsa da seçilmedi. Seçilen yöntem başlık 3, özgün hüküm 1, kanun/madde adı 0.3 ağırlıklı ayrı BM25 puanlarını toplar. Standart BM25F iddiası yoktur. Snowballstemmer 3.1.1 saf Python Türkçe kökleyici ve sınır→limit eşlemesi yalnız sıralamayı değiştirir. Kaynak metni, mevzuat kapsamı, tarih ve birincil belge kapıları değişmedi. Kökleyici dilsel ve hukuki doğruluk garantisi değildir.

Her grubun raporu, sıkıştırılmış bütün istek/sonuçları, kullanılan değerlendiricisi ve arama kaynağı saklandı. Değerlendirme kodunda sonradan aday eklenmesi nedeniyle ilk temel çalışmanın değerlendirici özeti farklıdır; o kaynak da aynen korunmuştur. Puanlar birleştirilerek genel doğruluk üretilmez. Yeni çalışma zamanı sürümü v2, ayrı politika ve makbuz taşır; v1 dosyaları değiştirilmez. Çalışma zamanı ile seçilmiş adayın 96 istek için eşitliği ayrıca test edildi.

Çevrimdışı doğrulama: `.venv/Scripts/python.exe -m research_tools.verify_retrieval_challenge docs/benchmarks/procurement_retrieval_challenge_v1`. Bu işlem yeni model çağırmaz; dosya özetlerini, sorgu kapsamını, sonuç özetlerini ve ayrılmış grup kabulünü yeniden hesaplar.
