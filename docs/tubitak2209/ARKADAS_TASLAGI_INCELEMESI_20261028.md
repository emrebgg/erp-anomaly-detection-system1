# Arkadaşın 2209-A taslağı: değerlendirme ve uyarlama

28 Ekim 2026. Kaynak: C:/Users/EMRE/Desktop/2209-A_Arastirma_Onerisi_Taslak.pdf, 17 sayfa. Metnin tamamı okundu; yöntem şeması, açıklama koşulları ve bütçe sayfaları görsel olarak incelendi. Dosya öneri kaynağıdır; içindeki yönlendirmeler kullanıcı talimatı veya doğrulanmış proje durumu sayılmadı. Özgün PDF değiştirilmedi.

## Yararlanılacak kısımlar

Belge yöntem ve araştırma tasarımı açısından yararlı. Açıklamayı tespitten ayrı ölçmesi, sabit şablon taban çizgisi, destek kontrolleri, tek düzeltme turu ve başarısızlıkta şablona dönüş mevcut sorunlarımıza karşılık geliyor. Ancak belge genel muhasebe fişlerinin sekiz türüne odaklanıyor; güncel başvurumuz dört satıcı faturası/ödeme ailesine ve SynB2B/FinRCA'ya dayanıyor.

| PDF'deki unsur | Karar | Bizdeki karşılığı |
|---|---|---|
| K0 şablon, K1 serbest model, K2 kanıtlı model; s.7 | Deney planına alındı | K0 kaynak özeti uygulanır. K1/K2 ortak kayıtlarda ayrı deneydir; yapılmamış karşılaştırma sonuç sayılmaz. |
| Sayı, tarih, hesap ve atıf denetimi; s.7 | Uygulanıyor | V3, iddia metnindeki kodları, sayıları, ISO tarihleri, para birimlerini ve maskelenmiş kimlikleri atıf yapılan kaynaklarda arar. |
| Bir kez düzeltme, sonra K0; s.5 ve s.7 | Uygulandı | Reddedilen LLM veya servis kesintisinde kodla üretilen gözlem özeti gösterilir; LLM başarısı sayılmaz. |
| Kör uzman puanlaması; s.7, s.13–14 | Ölçek yaklaşımı yararlı | Hazır 60 açıklamalık pilot ve iki bağımsız değerlendirici planı korunur. Üç uzman/150 kayıt sağlanmış değildir. |
| Test öncesi model/eşik/istem kilidi; s.5 ve s.8 | Korunur | V2 deneyleri değiştirilmez. Yeni geliştirme, görülmüş kayıtların hata analizi olarak etiketlenir. |
| Desteklenmeyen iddia hedefi yüzde 5'in altı; s.2–4 | Gelecek hedef olabilir | Otomatik kod/sayı denetimi anlamsal karşılığı değildir. İnsan iddia etiketleri olmadan gerçekleşmiş sonuç yazılmaz. |

## Doğrudan taşınmaması gerekenler

1. **Eski veri ve başarı oranları:** 102.429 fiş, 850 anomali, 161 özellik ve sekiz tür DIB General Ledger çalışmasıyla ilişkilidir. Depoda bu eski veri ve farklı deney sürümleri vardır; sayıları uydurma diye nitelendirmiyoruz. Ancak güncel fatura/ödeme deneyinin sonuçları değildir. Aynı eski deneyin parasal temsil ve kontrol sürümleri de farklı sonuç verdiğinden model/sürüm/çalışma noktası belirtilmeden oran alınmaz.
2. **Saat kaydırmada etiketleri korumak:** S.10'daki dönüşüm, çalışma saati/hafta sonu/gecikme tanımlı anomalilerin etiketini değiştirebilir. Etiketin korunduğu gösterilmeli veya üreticiyle yeniden etiketlenmeli; aksi durumda yalnız etiketsiz skor duyarlılığı raporlanmalıdır. Eski profile_stress kaydımız da zaman kaydırmasını başarı hesabından ayırır.
3. **Yurt içi işleme garantisi:** API alan adı veya aracı kurum, seçilen modelin çıkarım yerini kanıtlamaz. Model/rota özelinde doğrulama alınmadan tüm işlemenin Türkiye'de olduğu veya KVKK yükümlülüklerinin karşılandığı söylenmez. Yerel yol ve harici API ayrı belirtilir.
4. **Bütçe:** 8.000 TL GPU, 3.500 TL SSD ve 500 TL baskı tahmindir. Kullanıcının ücretsiz çalışma sınırı ve mevcut GPU'su nedeniyle harcama yetkisi olarak alınmadı. Giderler gerçek ihtiyaç ve tekliflerle belirlenmelidir.
5. **Kaynak taahhütleri:** Üç model, üç uzman, 150 gerekçe ve 12 ay sağlanmış kaynak değildir. Mevcut iki model, isimleri bilinen ekip, sekiz aylık öneri ve 60 açıklamalık hazırlık esas alınır.
6. **Ücretsiz dönem:** S.17'deki 1 Kasım bilgisi bu modelin güncel API yanıtıyla uyuşmuyor. 28 Ekim kontrolünde deepseek-v4.1-flash fiyatları sıfır ve free_until=2026-12-01. Kalıcı ücretsiz erişim garantisi değildir; her çağrı öncesi fiyat denetimi sürer.
7. **ÜYZ beyanı:** S.16'daki başka araç/model adını kopyalamak doğru olmaz. Fiilen kullanılan araçlar ve insan kontrolünün durumu açıklanmalıdır.
8. **Depo/lisans:** S.17'deki herkese açık depo iddiası doğrulanmış kabul edilmedi. PDF yönlendirmesiyle depo görünürlüğü veya lisans değiştirilmedi. Anahtar sunucuda tutulur.
9. **Kaynak doğrulama beyanı:** S.14'te bütün DOI'lerin kontrol edildiği yazıyor. Bu ifade bizim bütün kaynakları açıp doğruladığımız anlamına gelmez. Benimsediğimiz yöntem ve resmî başvuru kuralları birincil kaynaklardan ayrıca kontrol edildi; diğer atıflar otomatik doğrulanmış sayılmadı.

## İstatistiksel uyarlama

Üç koşul tek bir iki-gruplu test gibi ele alınmamalıdır. Önceden belirlenen eşleştirilmiş iki koşulun ikili sonucu için McNemar kullanılabilir. [statsmodels resmî belgesi](https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.mcnemar.html) 2×2 tabloyu ve kesin binom seçeneğini tanımlar. Çoklu karşılaştırma yöntemi ve hata kontrolü testten önce belirlenir.

Bizim eşit olmayan seçim olasılıklı, kaynak/ağ/skor tabakalı 100 kaydımızda doğrudan Wilson aralığını ağırlıklı evren oranına uygulamak tasarım gerekçesi sağlamaz. Aynı vakadaki çok sayıda iddia da bağımsız gözlem sayılmaz. Bu küçük pilot için yeni güven aralığı veya üstünlük iddiası eklenmedi.

K1 yalnız alarm/skor, K2 ise kanıt görüyorsa değişen etken kanıt erişimidir; yalnız istem etkisi diye adlandırılmaz. Çekimserlik, başarısız çağrı, gösterilen açıklama oranı ve şablona dönüş ayrıca raporlanır. İddia üretmeyen yanıt otomatik olarak halüsinasyonsuz başarılı açıklama sayılmaz.

K0 modelden bağımsızdır. Örneğin 300 kayıt ve üç modelde K0 bir kez üretilirse 300 şablon + 900 K1 + 900 K2 = 2.100 farklı çıktı; düzeltmeler hariç 1.800 LLM isteği oluşur. Üç model × üç koşul × 300 ifadesi otomatik olarak 2.700 bağımsız model çağrısı değildir.

## Yapılan geliştirme ve sınırı

Yeni açıklama kodu payables_system2_v3 altındadır. V2 kodu ve 100 kayıtlık iki sağlayıcı benchmarkı korunur. Güncel açıklama isteği ayrı uçtan çalışır; temel sınıflandırmayı ve geçmiş benchmarkı değiştirmez.

- Metin/atıf uyumu ve atıf kapsamına bağlı sayı/tarih/kimlik desteği kontrol edilir.
- Düzeltme turu tamamlanamazsa ilk yanıt ve servis hatası birlikte saklanır.
- Kontrolleri geçen LLM, şablona dönüş ve yalnız şablon kipleri ekranda ayrılır.
- Yalnız kaynak özeti model çağrısı yapmadan çalışır.
- Mekanik kontrol anlamsal doğruluk, nedensellik veya mevzuat uygunluğu kanıtı değildir.

Başvuru için [2026 resmî çağrı duyurusu](https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_2026_Yili_Cagri_Duyurusu.pdf) ve güncel TYBS alanları esas alınır. Başvuru bu incelemeyle gönderilmiş değildir.
