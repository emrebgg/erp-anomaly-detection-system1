# Çok kaynaklı inceleme girdileri

10 Kasım 2026. Katalog 17 paket / 11 kaynak ailesidir. SAP'nin iki tablosu ve
Türkiye kontrol varyasyonları ayrı bağımsız veri setleri olarak sayılmaz.
BPI tam özgün kaynağı ayrı tarama ekranındadır. Diğer 16 paket geliştirme
kurulumunda hazırdır; taşınabilir pakette lisansı doğrulanmış 14 girdi bulunur.

| Kaynak / atıf | Tür | Lisans / kullanım |
|---|---|---|
| [SynB2B, Zenodo 21668281](https://zenodo.org/records/21668281) | Yayıncı sentetik | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [PratikGhawate, FinRCA-AI-Bench](https://github.com/PratikGhawate/FinRCA-AI-Bench), rev. 76c93ec32536e29826e2ab9e68b58e0351410bc7 | Yayıncı sentetik | MIT; tam bildirim `FinRCA-LICENSE.txt` |
| [JSch25, SAP-ERP-Fraud-Data](https://github.com/JSch25/SAP-ERP-Fraud-Data) | SAP IDES sentetik | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |
| [ERPsim / DeepScan ERP Fraud Data](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) | Oyun/simülasyon | Yeniden dağıtım lisansı doğrulanmadı; girdi ZIP'e alınmaz |
| [Contracts Finder OCDS](https://www.contractsfinder.service.gov.uk/apidocumentation) | Gerçek kamu ihale yayını | [Open Government Licence 3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| [European public procurement cartels](https://zenodo.org/records/17595875) | Gerçek kaynak, bilinen kartel etiketleri | [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/) |
| [Invoice Agent structured invoices](https://github.com/superintelligenceco/invoice-agent/tree/a26a9e8faf88d026ee601208cda48e9062a4de25) | Yayıncı sentetik | Yeniden dağıtım lisansı doğrulanmadı, girdi ZIP'e alınmaz |
| Türkiye satın alma/ihale/sözleşme/banka/bütçe kontrolleri | Geliştirici kontrol girdileri | Bu proje; gerçek kurumdan alınmış veri veya bağımsız başarı testi değildir |
| [OCEL Standard legacy SAP P2P, Zenodo 8433706](https://zenodo.org/records/8433706), `2_p2p.jsonocel.zip` | Simülasyon | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); [kaynak tanımı](https://ocel-standard.org/event-logs/simulations/legacy-logs/) |
| [UK National Audit Office, Payments to suppliers](https://www.nao.org.uk/about-us/governance/transparency/payments-to-suppliers/), Ocak ve Mart 2026 | Gerçek ödeme yayını | [NAO copyright statement](https://www.nao.org.uk/about-us/copyright-statement/): atıflı, ticari olmayan araştırma kullanımı |
| [van Dongen, B.F. (2019), BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) | Gerçek anonim satın alma olayları | CC BY 4.0; bir üst dizindeki atıf ve özgün kaynak kimliği geçerlidir |

CC BY-NC ve NAO girdileri bu akademik, ticari olmayan gösterim için eklenir.
Ticari yeniden dağıtım hakkı varsayılmaz. Kaynak sahipleri uygulamayı veya
çıkarılan inceleme adaylarını onaylamış sayılmaz.

OCEL kaynak yayını: Alessandro Berti, *Collection of Object-Centric Event
Logs (OCEL 2.0 format; JSON specification)*, v1, 2023, DOI
10.5281/zenodo.8433706. Nesne–olay bağlantıları sipariş görünümüne dönüştürülür.

SynB2B kaynak yayını: Abhishek Sharma, *SynB2B-Fraud: A Synthetic Dataset
for Fraud Detection in B2B Payment Networks*, 2026, DOI
10.5281/zenodo.21668281. Avrupa kartelleri: Mihály Fazekas, Johannes Wachs,
Bence Toth ve Aly Abdou, *Public procurement cartels: A large-sample testing
of screens using machine learning – Dataset*, 2025, DOI
10.5281/zenodo.17595875. Bu iki kaynak da katalogda açıklanan alan seçimi ve
kimlik eşlemesiyle normalleştirilmiştir; etiketler ayrıca saklanır.

© National Audit Office. Ödeme satırları *Payments to suppliers*, Ocak ve
Mart 2026 CSV yayınlarından uyarlanmıştır (CSV'de sayfa numarası yoktur).
Özgün alan metinleri korunmuş, yapı normalleştirilmiştir. [Ocak CSV](https://www.nao.org.uk/wp-content/uploads/2026/03/transparency-report-january-2026.csv),
[Mart CSV](https://www.nao.org.uk/wp-content/uploads/2026/06/transparency-report-march-2026.csv).

## Dönüşüm ve izlenebilirlik

`catalog.json`, her kaynak dosyasının SHA-256 değerini, seçim kapsamını,
alanları ve dönüştürülmüş girdi kimliğini içerir. Normalleştirme betiği
`research_tools/prepare_dataset_library.py`; yeni kaynak indirme betiği
`research_tools/acquire_additional_datasets.py` dosyasıdır. Katalog bu
dönüştürme sürümünün kimliğine de bağlıdır. Girdi dosyaları sonucu içermez;
etiketler ayrı sıkıştırılmış dosyalardadır. Kaynak alanları ve kimlikler
kayıt kanıtında korunur. Bunlar ham kaynağın bütün sütunlarının kopyası değildir.

FinRCA'da 14 operasyon tablosundan faturaya açık kimliklerle bağlı kayıtlar
alınır; yayıncının soru/yanıt görevleri bu değerlendirme birimi değildir.
Contracts Finder, bütün Birleşik Krallık harcamaları değil, sabit Ocak 2025
sorgusunun bütün 38 sayfasıdır. Avrupa kartellerinde bilinmeyen 3.842.670
etiket normal sayılmaz; yalnız 18.807 bilinen etiketli kayıt kullanılır.
OCEL'de paylaşılan olaylar aynı grupta tutulur; 1970 nesne nitelik zamanları
süreç olayı yapılmaz. NAO'da kaynak ödeme satırları, negatif alacak kayıtları
ve özgün alan metinleri korunur; dipnotlar veri kaydı yapılmaz.

## Ölçümün sınırı

V2'de beş uygun etiketli kaynakta öğrenme etiketleri hedef/normal referansı,
ayrı doğrulama etiketleri model/eşik seçimi içindir. Değerlendirme etiketi
seçime katılmaz. Etiket, kimlik ve senaryo değeri özellik değildir. Aynı
bölümde etiketsiz taban korunur. Diğer kaynaklar etiketsiz akışı kullanır.
SAP şablon klonları/ortak iş kayıtları, ERPsim aynı işlem özetleri bir arada
tutulur. ERPsim normal indirim/hurda kontrolleri negatif sınıftır.
Kompakt sayı/kayıt dizilerinin sütunları katalogda veya `record_fields`
alanında saklıdır; seçili kayıt ayrıntısı bunları alan adlarıyla açar.
Kaynak grupları öğrenme/doğrulama/değerlendirme arasında ayrıdır. Bu ayrım zamansal tahmin
veya bağımsız dış doğrulama değildir. Her kaynağın kendi değerlendirmesi
gösterilir; farklı kaynak başarıları birleştirilmez. Zayıf precision/recall
değerleri gizlenmez. Aday, doğrulanmış anomali veya ihlal anlamına gelmez.

Türkiye dışı/belirsiz kuruma Türk mevzuatı uygulanmaz. Türkiye kontrollerinde
mevcut tarih/kurum/işlem kapıları kullanılır. Yerel LLM, izinli hesap ve kaynak
kimliklerini seçerek gerekçeyi önceliklendirir; serbest hukuki değerlendirme
üretmez. Gerçek model isteği/yanıtı ve model kimliği ayrı kanıttır; bu akışın
kabulü bağımsız anlam veya hukuk doğruluğu değildir. Ollama modeli ZIP'e dahil
değildir. Servis yoksa hesaplar çalışır, model adımı başarısız görünür.
