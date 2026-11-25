# Tam kapsam denetimi: kanıtlar

[Düzeltmeler ve sınırlar](../../FULL_SCOPE_AUDIT_2026-11-10.md).

- `contracts/`: beş modülde 19 kaynak örneğinin arayüzden yeniden kurulması aynı inceleme girdisini üretir.
- `readiness/`: gerçek Excel aktarımı, inceleme/kayıt/not/yedek/bozuk yedek, eskimiş yanıt, taslak, 12 ekran × dört genişlik.
- `notes-final/`: eski kayıt yanıtı beklerken yeni metin yazıldı; ekran/veritabanı/yeniden açma aynı. Reddedilen durum değişimi başarı bildirimi üretmedi.
- `records-final/`: altı biçimde gerçek indirme; otomatik açıklama ve notlar dışarıda. PDF/Word/Excel/CSV/Markdown içerikleri ayrıca okundu; PDF görsel olarak incelendi.
- `changed-python.xml`: değişen Python alanlarının 64 testi geçti. Ayrıca 65 arayüz testi, derleme ve lint geçti.
- `model-flow.json` ve `*-model.json`: üç pakette dört gerçek yerel model POST'u. Rapor sayıları/sınıfları korunur. Bunlar yalnız seçili aday taslaklarıdır.
- `rejected-tender-before-citation-minimum.json`: ilk gerçek ihale taslağı boş atıf nedeniyle reddedildi. Kaynak bağı denetimi gevşetilmedi; ham başarısız yanıt korunur.

Son ana uygulama ve temiz paket kabulü bu dizinin ek dosyalarındadır.
104 modüllük geniş testin sonucu yalnız biten süreçten alınır. Paket içi
bu kopya üretim anındaki kabulü belgeler; paket üretiminden sonraki dış
kanıt kendisini ZIP'e eklemez. Kullanıcı veritabanı, önbellek anahtarı ve
model ağırlıkları bu arşive veya ZIP'e alınmaz.

Model kabulü biçim ve izinli kanıt/kaynak bağlarının denetimidir. Anlam,
uzman görüşü ve hukuki yeterlilik ölçümü değildir. Eski gerçek model
yanıtları sürüm geçmişiyle korunur; güncel yazıma dönüştürülmez.

## Sonuçlanan dış kabul

- `broad-python.xml`, `test-files.txt`: başlangıç regresyonunda 104 modül / **1.672 test geçti**. Son değişikliklerin **64 testi** ayrıca `changed-python.xml` içindedir; kümeler örtüşür.
- **65 arayüz testi**, derleme ve lint geçti; `checks.json` gerçek çıktıları kaydeder.
- `writer-main/`, `main-reopen/`: önceki yazım uyarısı, gerçek güncel AB taslağı, 16 paket/306.884 girdinin yeniden açılması ve yeni üretim olmaması.
- `bpi-main/`, `bpi-numerical-invariance.json`: tam BPI taraması, güncel model yazısı; bütün olay/bulgu/olgu/sayılar V5 ile aynı.
- `portable-notes/`, `portable-records/`: temiz ZIP'te kayıt yarışı ve altı gerçek dosya indirmesi; dosya içerikleri ayrıca okundu.
- `portable-models/`, `portable-bpi/`: üç paket / 18.831 girdi, tam BPI ve toplam **beş gerçek model POST'u**.
- `portable-reopen/`: dört kütüphane ve bir BPI makbuzu yeniden açıldığında bütünüyle aynı; yeni üretim yok.
- `portable-source-comparison.json`, `package-source-match.json`: paket/kaynak bütün sayısal rapor içerikleri ve uygulama/derlenmiş arayüz dosyaları eşleşir.
- `user-state-preserved.json`: mevcut **üç dosya / yedi olayın bütün satırları** aynı.

V6 SHA-256: `cb42739feb9e72dc92621b2ceca15047547220f75bbc40be9538273afc27f76b`.
8.187 dosya; 478.015.239 bayt. Paket kullanıcı veritabanı/özel anahtar/model
ağırlığı içermez. Testler yazılım davranışını doğrular; anomali tespit veya
hukuki doğruluk oranı değildir.
