# İlk aşama: muhasebe fişlerinde anomali tespiti

Önerilen çalışma başlığı: **ERP muhasebe fişlerinde bağlam ve kayıt ilişkileriyle anomali tespiti**.

Hocanın kapsam önerisine göre ilk prototip işletmenin **muhasebe bölümündeki fiş kayıtlarına** odaklanır. Bu seçim, elimizdeki alanlar ve etiketlerle sınanabilecek sorulara dayanır. Bütün ERP modülleri veya uçtan uca satın alma/satış zinciri için başarı iddiası taşımaz.

## Araştırma sorusu ve kullanım

Tamamlanmış muhasebe fişleri; hesap, tutar, tarih, kullanıcı ve bağlantılı fiş bağlamıyla incelendiğinde, yayıncının tanımladığı anomaliler kabul edilebilir yanlış alarm yüküyle bulunabiliyor mu?

Değerlendirme birimi **tek muhasebe fişidir**. Bir fişin bütün borç/alacak satırları birlikte işlenir. Kullanıcı tam fiş satırlarını içeren CSV yükler; sistem inceleme adaylarını, kaynak satırları, ilişki göstergelerini ve model katkılarını gösterir. Çıktı bir inceleme önerisidir.

Bu sürüm geriye dönük denetim yapar: denetim zamanında bilinen kayıtlar kullanılır. İşlem anında, henüz oluşmamış kayıtları beklemeden alarm veren bir sistem olarak değerlendirilmez.

## Veri ve değerlendirilen örüntüler

Ana kaynak [DIB General Ledger 2026](https://doi.org/10.5281/zenodo.22014653): tek kurgusal şirket, 102.429 fiş, 256.232 satır ve 850 üretilmiş anomali. Veri sentetiktir. Kaynak dosya yayıncı MD5 değeriyle doğrulanır; etiket ve üretici bayrakları çıkarım girdisi değildir.

| Yayıncı türü | Muhasebe örüntüsü |
|---|---|
| M1 | Yüksek tutarlı kayıt |
| M2 | Yüksek nakit çıkışı |
| M3–M4 | Gecikmiş ve çok gecikmiş giriş |
| M5–M6 | Çalışma saati dışında ve hafta sonu giriş |
| M7 | Yayıncının gölge banka hesabı senaryosu |
| M8 | Yanlış bağlantılı mahsuplaşma |

Bunlar yayıncının senaryo etiketleridir. Hafta sonu, yüksek tutar veya geç giriş tek başına hile/ihlal kanıtı değildir. Bütün türlerde eşit başarı elde edilmedi; özellikle M8 için örnek sayısı çok azdır. Yeni sürümdeki tutarlılık kontrolünün doğrulama desteği yalnız iki alarmdır; nadir tür başarısı ayrıca sınanmalıdır. Tür sonuçları ve kaçırılan fişler ayrı gösterilir.

## İlk aşamanın teslimatı

- Sabit model ve doğrulamada seçilmiş inceleme eşikleriyle çalışan System 1.
- Tam fiş CSV şeması, veri doğrulama, etiketsiz çıkarım ve sonuç dışa aktarımı.
- Kaynak satırlar, fiş referansları ve model katkılarıyla inceleme ekranı.
- Belge bazında precision/recall, yanlış alarm, kaçırılan kayıt, tür kırılımı ve güven aralıkları.
- Kaynak, tarih ayrımı, özellikler, model/eşik seçimi ve sınırlara ilişkin tekrar üretilebilir deney kaydı.

2023 eğitim, 2024 ilk yarı doğrulama, ikinci yarı değerlendirmedir. İkinci yarı geliştirme sırasında görüldüğünden mevcut sonuçlar yeni kör test değildir. Yeni bağımsız değerlendirme ve uzman incelemesi, gerçek kullanım başarısı iddiasından önce tamamlanmalıdır. Yeni test hazırlanırken model/eşik ve kabul ölçütleri test sonuçları açılmadan sabitlenir.

Yayıncının sabitlenmiş veri üreticisi farklı rastgele seed değerleriyle ayrıca çalıştırılır. Model ve eşikler değiştirilmez; tahminler ayrı etiket dosyası açılmadan kaydedilir. Bu, aynı şirket profili ve üretici içindeki dayanıklılık deneyidir; gerçek şirket veya şirketler arası aktarım testi değildir.

Yayınlanan sürümün karşı fiş özellikleri ve mesai örüntüsü kontrolü, yayıncının üretici tanımları ve ayrı bir geliştirme tohumu (20261020) üzerindeki hata analiziyle tasarlandı; model, eşik ve kontrol kabulü yine yalnız eğitim/doğrulama dönemiyle yapıldı. Yayınlanan sürüm tek yapılandırma seçmek yerine beş yapılandırmanın ortalamasını kullanır; doğrulama dönemi bu sürümle bir öncekini ayıramadığı için yayınlama tercihi geliştirme tohumuna dayanır ve kayıt altındadır. Üretici, etiketli anomalilerin yaklaşık %3,5'ini hiçbir alanını değiştirmeden işaretler; bu kayıtlar normal kayıtlardan ayırt edilemez ve recall için üst sınır oluşturur. Ayrıntı [README.md](README.md) içindedir.

## Yardımcı deneyler ve sonraki aşama

BPI 2019 satın alma analizi, ERPsim deneyleri ve önceki satış demosu yardımcı araştırma olarak saklanır. Sonuçları ana muhasebe ölçümüne eklenmez. BPI'de gerçek anomali etiketi yoktur; satış demosu bağımsız başarı kanıtı değildir.

Satın alma, satış, üretim, stok ve tam ERP entegrasyonu sonraki kapsam genişlemeleridir. Muhasebe fişlerinden uçtan uca sipariş, teslimat veya ödeme zincirinin doğrulandığı varsayılmaz.

System 2/LLM ve mevzuat gerekçelendirme sonraki aşamadır. VUK/KDV/MASAK ve diğer mevzuat için ayrı kanıt alanları, kural eşlemesi ve uzman doğrulaması gerekir. Mevcut yabancı sentetik etiketler Türk mevzuatı ihlali olarak yeniden adlandırılmaz.

## Hocaya sunulacak kapsam cümlesi

“Kapsam öneriniz doğrultusunda ilk prototipi, mevcut veri setiyle uyumlu olarak muhasebe bölümündeki fiş kayıtlarıyla sınırlandırıyoruz. Tutar, hesap, zaman, kullanıcı ve fişler arasındaki referans ilişkilerinden anomalileri tespit edip kaynak kayıtlarla incelemeye sunacağız. İlk aşamada System 1'in tespit başarısını ve yanlış alarm yükünü değerlendireceğiz; sonraki aşamada mevzuat gerekçelendirme ve diğer süreçlere genişlemeyi ele alacağız.”
