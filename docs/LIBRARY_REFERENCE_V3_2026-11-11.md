# Grup dışı referans ve ölçülmüş model gerekçesi V3

11 Kasım 2026. Öğrenme kaydı kendi alıcı/fatura referansına katıldığında
öğrenmede bilinen görünen varlıklar, ayrı kaynak grubunda kayboluyordu.
SynB2B'de öğrenmedeki alıcı/fatura bilinirliği 1'den 0'a; AB verisinde
alıcı/teklif veren bilinirliği 1'den 0'a düştü. Tanı yalnız öğrenme
gruplarında yapıldı; hedef etiketi okunmadı.

[Önceden sabitlenen protokol](LIBRARY_REFERENCE_PROTOCOL_V3_2026-11-11.md)
uygulandı. Beş grup kovasının her biri diğer kovaların referansıyla
dönüştürülür. Doğrulama ve değerlendirme yalnız öğrenme referansını
kullanır. Eski ve yeni referansla dört sabit model karşılaştırılır;
model/eşik yalnız doğrulamada seçilir. Eksik kimlikler ortak sahte varlık
olarak sayılmaz. Değerlendirmeden sonra eşik veya özellik ayarı yapılmadı.

## Aynı değerlendirme kayıtlarında V2 → V3

| Kaynak | Precision | Recall | F1 | AP |
|---|---:|---:|---:|---:|
| SynB2B | %94,71 → %87,64 | %72,15 → %78,52 | %81,90 → %82,83 | %75,19 → %79,79 |
| AB kartelleri | %40,76 → %40,76 | %96,02 → %97,73 | %57,22 → %57,53 | %47,22 → %40,05 |
| SAP muhasebe | %62,38 | %71,07 | %66,44 | %72,26 |
| SAP değişiklik | %83,54 | %73,91 | %78,43 | %86,69 |
| ERPsim | %31,58 | %60,00 | %41,38 | %62,68 |

Son üç kaynakta kararlar değişmedi. SynB2B'de 298 pozitif içinde bulunan
kayıt 215'ten 234'e çıktı; yanlış işaret 12'den 33'e çıktı. AB'de 528
pozitif içinde bulunan kayıt 507'den 516'ya, yanlış işaret 737'den 750'ye
çıktı. AB'nin AP düşüşü korunur; genel sıralama kalitesinde iyileşme
iddia edilmez. **Beş kaynağın hiçbirinde precision ve recall birlikte
%80 olmadı.** SynB2B doğrulaması bu sınırı geçti; değerlendirme geçmedi.

Önceki değerlendirme görülmüştür; bu keşif karşılaştırması bağımsız kör
test değildir. SAP değerlendirmesinde üç bileşen, AB'de iki bileşen,
ERPsim'de yalnız on pozitif vardır. Oranlar gerçek kurum veya hukuk
doğruluğuna çevrilemez; kaynak aileleri tek bir başarı oranında toplanmaz.

## Kayıtta gösterilen ölçülmüş gerekçe

İşaretlenen değerlendirme kaydında her model-girdi alanı ayrı ayrı
öğrenme referansıyla değiştirilir. Aynı donmuş model yeniden puanlar.
En büyük üç mutlak fark; gözlenen değer, kullanılan referans, yeni puan
ve farkın yönüyle gösterilir. Pozitif fark, gözlenen alanın referansa göre
puanı yükselttiği anlamındadır; negatif fark düşürdüğü anlamındadır.

Sayısal referans öğrenme matrisinin medyanıdır; eksiklik göstergesi
çoğunluk değeridir. Kategori sütunları birlikte değiştirilir; öğrenmede
gerçekten gözlenen en sık kategori vektörü seçilir (eşitlikte sabit
sözlük sırası). Ham kaynağı veya diğer türetilmiş alanları değiştirmez.
Bağımlı alanlar nedeniyle bu deney gerçekçi bir işlem değişikliği
olmayabilir. Sayısal medyan/eksiklik ikilisi özgün bir satır olmak
zorunda değildir. Farklar toplanmaz; nedensellik, hile veya hukuki ihlal
kanıtı değildir. Sıfır tepki varsa gerekçe uydurulmaz. Kullanıcı ekranı
ve yerel model talimatı bu sınırları açıklar.

79 ilgili Python testi, 65 arayüz testi, lint ve derleme geçti. Testler
değerlendirme etiketi değiştiğinde model/seçim/skorun değişmediğini;
duyarlılık hesabı açılıp kapandığında ağırlık/eşik/skorun aynı kaldığını;
özgün kayıtların değiştirilmediğini sınar. Gerçek uygulama kabulü ve
yeniden açma kanıtları [kabul dizininde](benchmarks/library_reference_v3/README.md)
tutulur. Önceki 1.672 testlik kapsam denetimi bu değişikliğin testi diye
yeniden sayılmaz.

Gerçek uygulamada 16 paketin 306.884 girdisi işlendi; beş öğrenilmiş
kaynakta 2.597 adayın duyarlılığı hesaplandı. Açıklama hesabından önceki
aynı V3 çalışmasıyla bütün ağırlık, eşik, skor ve kararlar aynı kaldı.
Beş kaynağın ekranları dört genişlikte; kaynak sürümde iki ve temiz
kurulumda iki gerçek model üretimi sınandı. Tam BPI'nin mevcut
251.734 kayıt/1.595.923 olay sonucu korundu; güncel yazıcıyla bir gerçek
taslak daha üretildi ve yeniden açıldığında aynı geri geldi.

Kaynak çalışmada 16 paket vardır. Taşınabilir ZIP, dağıtım lisansı
doğrulanmış 14 paketi ve ayrıca tam özgün BPI kaynağını içerir;
ERPsim ve InvoiceAgent girdileri lisans belirsizliği nedeniyle eklenmez.
Kaynaklar katalogda görünmeye devam eder. Kullanıcının üç dosyası/yedi
olayının bütün satırları değişmedi. Bütün üretim ve kabul değişiklikleri
ayrı commitlerle kaydedildi.

[Windows paketi](../output/local-build/releases/Cerno-20261111-reference-v8.zip):
478.151.672 bayt, 8.208 doğrulanmış dosya; SHA-256
`4f7cbf3cc1c6d81529f7fc7818e06094a174e55259ddcff4e7c00c9c0c165b75`.
Paket içindeki belge üretim anını; bu dış kabul paket üretiminden sonraki
kanıtları gösterir. Ham model yanıtlarının şema/kaynak bağı kabulü,
anlam veya hukuk doğrulaması değildir.
