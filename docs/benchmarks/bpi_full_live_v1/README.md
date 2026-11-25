# Tam özgün veri üzerinde canlı analiz kabulü

10 Kasım 2026. Kaynak: [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1),
van Dongen, B.F. (2019), CC BY 4.0. [Veri sahibinin süreç tanımı](https://research.tue.nl/p/en/datasets/bpi-challenge-2019)
kontrollerin dört akışa göre uygulanmasının dayanağıdır.

## Gösterilen sonuç

Uygulamanın **Tam veri taraması** ekranı, kaynağın bütün **251.734 kalemini /
1.595.923 olayını / 76.349 belgesini** bu çalıştırmada okur. Saklanmış alarm,
etiket veya önceki sonuç dosyası okunmaz. Altı deterministik kontrol:

| Sonuç | Kalem |
|---|---:|
| İnceleme adayı | 79 |
| İşaret yok | 210.125 |
| Kapsam dışı | 41.530 |

Kontrol işaretleri sırasıyla **51, 14, 3, 11, 0, 0**. Her adayın bütün özgün
olayları, hesapları, beklenen/gözlenen süreç ve gerekçesi açılır. Diğer iki
gruptan ilk 12'şer örnek tutulur; toplamlar bütün kaynaktan hesaplanır.
Rapordaki 103 kalem / 1.892 olay, bütün 79 aday ve bu 24 örneğin tam geçmişidir.

## Bağımsız hesap karşılaştırması

`reference_verification.json`, ekrandan indirilen raporun bütün aday kimliklerini
ve kontrol sayılarını, normalize özgün kaynakta tekrar çalışan ayrı vektör
tabanlı `procurement.analysis.extract` uygulamasıyla karşılaştırır.
**Aday kimliği, kontrol toplamı, kaynak olayı ve sayısal gerekçe farkı sıfır.**

`2000013508_00001` kaleminin yalnız bellekteki deneme kopyasında ilk kapatma
zamanı ilk mal kabul zamanına eşitlendi. Erken kapatma bulgusu kayboldu;
özgün dosya ve indirilen rapor değiştirilmedi. Bu kontrol, çıktının olay
zamanından hesaplandığını sınar; gerçek belgede düzeltme yapıldığı anlamına gelmez.

Kaynak SHA-256:
`af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7`.
Son motor kimliği: `f02480a5358b4cfe4e64ac1f1d05a2387f0372e391a635a6fdcfec4cbd57800b`.
Tekrarlanabilir analiz özeti: `4547c46bbf2652c351a6ee02cfb3cfb44017e6c6edd06c2e34b1ebe487d73efb`.
Çalışma kimliği, zaman ve süre özete dahil değildir; hariç alanlar raporda yazılıdır.

## Arayüz ve teknik kabul

`source_acceptance.json` gerçek kaynak sunucusundaki son kabulü kaydeder:

- Ana sayfadan erişim; gerçek işlenen kalem/olay ilerlemesi; sayfa değiştirip
  dönünce aynı taramaya bağlanma.
- Bütün 79 aday, sayısal gerekçe, tam olay geçmişi ve doğrudan dayanak kimlikleri.
- İndirilen JSON'dan tarayıcı tarafında analiz özetinin bağımsız yeniden hesabı.
- Durum/kontrol filtreleri, toplam–örnek ayrımı; 320/390/768/1440 piksel ve koyu tema.
- Yenilemeyle tamamlanan çalışmaya dönüş; durum isteği hatasından sonra kurtarma;
  geciken yeni başlangıçta eski ilerleme/iptal hedefi göstermeme; durdurma ve
  başlatma hatasında eski/kısmi sonuç göstermeme; gerçek yeniden denemede aynı özet.

Son durumda **40 Python testi**, **64 arayüz birim testi**, üretim derlemesi ve
kod denetimi geçti. Eski 87 kalemlik gösterimin ayrı 10 kabul adımı da geçti.
Python testleri; kaynak bozulması, gzip/özgün bayt eşitliği, bellek sınırı,
iptal, tek aktif çalışma, eski kimlikle yeni taramayı iptal edememe, API'ye
yeniden bağlanma ve kullanıcı kaydı oluşturmamayı kapsar.

İncelemeler: ilk geniş ücretsiz yardımcı araştırma adım sınırında kısmi kaldı;
ham kaynağın yokluğu hakkındaki yanlış çıkarımı doğrudan dosya kontrolüyle
reddedildi. İki dar ücretsiz kod incelemesi tamamlandı. Gözlenen başlangıç/durum,
erişilebilirlik ve rapor kimliği sorunları doğrudan testlerle giderildi.
Yardımcı çıktıları uzman etiketi veya tek başına başarı kanıtı sayılmadı.

## Taşınabilir paket

Yeni arşiv: `output/local-build/releases/Cerno-20261110-full-data-verified.zip`.
`package_build.json` dosya kimliğini; `package_verification.json` **7.862 üyenin**
manifestle birebir doğrulandığını ve yeni klasöre çıkarıldığını kaydeder.
Kullanıcı veritabanı pakete alınmadı. Önceden teslim edilmiş ZIP'ler değiştirilmedi.

Özgün 728.558.522 baytlık XES, kayıpsız gzip ile 16.386.733 bayt olarak pakettedir.
Gzip kabı ayrıca manifestte, açılan XES ise canlı taramada özgün SHA-256 ile
doğrulanır. Kendi Python 3.14 ortamının açılış kontrolü geçti; 0 kullanıcı kaydı var.
Tam araştırma klasörü, Parquet veya PyArrow kopyalanmadı.

Paketin son tarayıcı kabulü `portable_acceptance.json` içinde: yukarıdaki beş
grubun tamamı çıkarılan kopyada da geçti. Kaynak ve paket koşuları aynı motor ve
analiz kimliğini verdi. Her iki koşuda harici istek, tarayıcı hatası ve oluşan
kullanıcı inceleme kaydı sıfır. `portable_environment.json`, paketin kendi
Python 3.14.10'unu ve yalnız gzip kaynağını kullandığını ayrıca kaydeder.

[Tam kaynak ekranı](source-screen.png) · [Sonuçlar ve görünür kontroller](results-screen.png) ·
[Sayısal gerekçe ve dayanak olayları](evidence-screen.png).

## Tekrar üretim

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_dataset_full.py tests/test_dataset_demo.py tests/test_procurement_desktop.py -q
.\.venv\Scripts\python.exe -m research_tools.verify_full_dataset_report output/playwright/dataset-full-accepted/bpi2019-tam-tarama-ve-kanitlar.json --output output/tests/report-verification.json
cd web
npm run build
npm run lint
npm test
# Ayrı sunucunun BASE, TEST_STORAGE_PATH, OUTPUT değerleri tanımlanmalı:
npm run e2e:dataset-full
```

İkinci komut büyük normalize araştırma kaynağını ister. Taşınabilir canlı
analiz yalnız paketteki gzip kaynağını kullanır; indirme veya LLM gerektirmez.

## Ölçüm sınırları

Bu ekran kural tabanlı süreç inceleme adayları üretir. Öğrenilmiş ML veya LLM
çalıştırmaz. İşaretsiz kayıt normal olarak doğrulanmış değildir. Kapsam dışı
kalemler sessizce normal sayılmaz. Bağımsız uzman anomali etiketi, precision/recall,
nedensellik, parasal zarar ve Türk mevzuatı ihlali ölçülmez. İlk olay sırası
kontrolleri tutar eşleştirmesi veya çoklu belge mutabakatının yerine geçmez.
