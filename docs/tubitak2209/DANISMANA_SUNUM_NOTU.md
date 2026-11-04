# İsmet Karaduman için yöntem ve başvuru kontrol notu

**Ekip:** Emre Berk Güç, Ahmet Melih Bıçakçı. Kocaeli Sağlık ve Teknoloji Üniversitesi, Bilgisayar Mühendisliği 4. sınıf. **Program:** 2209-A. **Süre önerisi:** 8 ay.

## Araştırmanın merkezindeki sorun

Satıcı faturası, ödeme tahsisi ve banka hareketi farklı tablolardadır. Bir tutar farkı veya yakın işlem benzerliği tek başına hata kanıtı değildir. Mevcut ML bazı hedefleri kaçırırken, LLM eksik kanıtı yanlış yorumlayabilir ve doğru ML alarmını kapatabilir. İlk pilot bu riski gösterdi; birlikte precision/recall artışı kanıtlanmadı.

Sonraki V2 ön çalışmasında, önceki kayıtlarla çakışmayan 100 kayıtta EVREN birleşimi SynB2B recall'ını %60'tan %90'a yükseltti; precision %80'den %69,23'e düştü. Altı ek hedefe karşı beş yeni yanlış alarm var. FinRCA'da ek tespit katkısı yok. Dolayısıyla ana ML kararı korunuyor; ölçümdeki katkı ve bedel [sonuç raporunda](../system2_v2/SONUCLAR_20261028.md) birlikte gösteriliyor. Yerel 82, EVREN 75 yanıt yalnız şema/atıf kontrollerini geçti; metin ve atıf kodu tutarsızlıkları ayrıca işaretleniyor. İnsan doğrulaması henüz yapılmadı.

## Hazırlanan prototip

System 1 dondurulmuş ML'dir. System 2, ilişkisel kaynak getirme ve araştırma yöntemi kartlarından oluşan RAG ile çalışır. Tutarlar, tahsis bakiyesi ve hesap geçmişi kodla hesaplanır; LLM gözlenen anomaliyi Türkçe açıklayıp olgu ve kayıt kimliklerine bağlar. Karşı kanıt, eksik bilgi ve somut sonraki kontrol ayrıca üretilir. Doğrulanamayan yanıt ana ML kararını değiştiremez. Kaynaklı açıklama arayüzde incelenebilir; yeni yerel/API açıklaması ayrıca istenebilir.

## Ölçülecek iki ayrı çıktı

- **Tespit:** Kaynak bazında precision, recall, F1, yanlış alarm/kaçırma, ek bulunan/kaybedilen hedefler; teknik hatalar ve çekimserlik paydada kalır.
- **Açıklama:** Otomatik atıf/olgu bağlantısı kontrolleri; destek döneminde insan puanlamasıyla doğruluk, ilgililik, karşı kanıt ve sonraki kontrolün uygulanabilirliği. Mevcut atıf kontrolü insan doğrulaması olarak sunulmaz.

## Yeni araştırma olarak kalacak işler

Mevcut kod ve pilotlar ön çalışmadır. Destek döneminde geliştirmeden ayrılmış yeni veri, önceden sabitlenen karşılaştırmalar ve örneklem büyüklüğü; istem/getirme katkılarının ayrı sınanması; kör/destekli LLM koşulları ve insan açıklama değerlendirmesi yapılacaktır. Aynı sentetik üreticiden yeni tohum, farklı üretici veya gerçek şirket doğrulaması sayılmaz. Hukuki ihlal tespiti mevcut etiketlerin anlamı değildir.

## Başvuru öncesinde tamamlanacak kararlar

1. Dar süreç kapsamı, hipotezler, 6 aylık takvim ve görev dağılımının danışmanla kesinleştirilmesi.
2. Gereken gider varsa miktar, birim fiyat ve gerekçeyle belgelenmesi; ücretsiz model/API için varsayımsal ücret yazılmaması.
3. Üniversitenin gerçekten sunacağı araştırma olanaklarının yazılması; ARBİS/YÖK bilgileri ile güncel öğrencilik koşullarının kontrolü.
4. Üretken yapay zekâ kullanımının gerçeğe uygun açıklanması; öneri, kaynaklar ve sonuçların nihai insan kontrolü.
5. TYBS'ye aktarılan metnin ön izlemesi ve öğrenci/danışman onaylarının tamamlanması. Başvuru bu prototip tarafından gönderilmemiştir.

[Düzenlenebilir araştırma önerisi](BASVURU_TASLAGI_2026.md) · [Güncel uygulama](../system2_v2/UYGULAMA_VE_DOGRULAMA.md) · [Başvuru hazırlığı](HAZIRLIK_LISTESI.md).

[Resmî program sayfası](https://tubitak.gov.tr/tr/burslar/lisans-onlisans/destek-programlari/2209-universite-ogrencileri-arastirma-projeleri-destekleme-programi), 28 Ekim 2026 kontrolü: öğrenci başvurusu ve danışman onayı 11 Kasım 2026 saat 17.30; kuruluş yetkilisi e-imzası 16–23 Kasım 2026. Destek en çok 12 ay ve 12.000 TL'dir. Başvuruda girilen bütçe, başvurular sona erdikten sonra değiştirilemez.

## 28 Ekim kontrollü pilot eki

30 yeni sentetik kayıtta iki model ve üç ortak doğrulayıcılı koşul tamamlandı. SynB2B’de EVREN birleşimi P %100 korunurken R %50’den %100’e çıktı; FinRCA’da yeni yanlış alarmlar oluştu. Güçlendirilmiş komut genel olarak üstün çıkmadı. Bu küçük pilot bağımsız yeni dünya doğrulaması değildir. Başvuruya ölçülü ön çalışma olarak eklendi; insan açıklama değerlendirmesi henüz yapılmadı.

[Güncel sonuç raporu](../system2_controlled/SONUCLAR_20261028.md) · [Deney yöntemi](../system2_controlled/YONTEM_20261028.md). Güncel arayüz: http://127.0.0.1:8777/fatura-odeme?v=controlled-final.

## Güncel başvuru paketi

Öğrenci beyanları işlendi: iki örgün lisans öğrencisi, başka devam eden destek yok, danışman kabul etti. Çalışma kişisel bilgisayarlarda ve altı ay olarak planlandı. Yeni destek dönemi hedefi 600 ayrılmış kayıt ve 60 vaka üzerinde 180 kör açıklama metnidir; bu işler tamamlanmış gösterilmez. Üç aylık aday yazılım hizmeti 60 USD baz ücretlidir; gider uygunluğu ve vergiler dahil TL toplam beklenmektedir.

[Teslim paketi yönergesi](../../output/tubitak2209a_2026/06_Basvuru_Adimlari.md) · [Word](../../output/tubitak2209a_2026/01_Arastirma_Onerisi.docx) · [PDF](../../output/tubitak2209a_2026/02_Arastirma_Onerisi.pdf). TYBS onayları ve kuruluş imzası verilmiş sayılmaz.
