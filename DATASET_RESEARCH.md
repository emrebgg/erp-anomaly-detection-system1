# Veri seti araştırması — 9 Ekim 2026

**13 Ekim yeni etiketli kaynak:** [SAP-ERP-Fraud-Data](https://github.com/JSch25/SAP-ERP-Fraud-Data), Schnepf ve arkadaşları, [DOI](https://doi.org/10.1109/BigData59044.2023.10386379), CC BY-NC 4.0. SAP IDES ortamında yürütülüp çoğaltılmış senaryolar; gerçek şirketin teyit edilmiş hile kayıtları değil. `Fraud (2. Label)` yayıncının satır etiketi olarak kullanıldı. Sabit commit `918444c65eeb220ccb512b0cf80615b6cb9e81b1`, 48.160 muhasebe ve 50.320 değişiklik satırı; 1–22 satın alma şablonları ayrı eğitim/doğrulama/test gruplarında. Üç model çalıştırıldı; yüksek precision/recall sağlanmadı. Ayrıntılı sonuç ve kaynak sayaçlarıyla yayıncı açıklaması arasındaki fark: [LABELED_SAP_VALIDATION.md](LABELED_SAP_VALIDATION.md). Bu kaynağın etiketleri BPI/SALT gerçek kayıtlarına aktarılmaz. Bu taramada indirilebilir, kamuya açık ve bağımsız uzmanlarca doğrulanmış gerçek şirket ERP hile etiketi kaynağı teyit edilemedi; bu ifade böyle bir kaynağın dünyada hiç olmadığı iddiası değildir.

**10 Ekim kapsam kararı:** İlk prototip muhasebe bölümündeki fiş kayıtlarıyla sınırlandırıldı. Ana veri DIB General Ledger 2026'dır. Aşağıdaki geniş kaynak taraması araştırma geçmişidir; BPI, ERPsim ve diğer süreç adayları ana muhasebe sonucu ile birleştirilmez. Güncel kapsam [KAPSAM.md](KAPSAM.md) içindedir.

Amaç: System 1'i gerçek süreç logları ve bizim kontrol tanımlarımızdan bağımsız etiketli bir ERP verisiyle değerlendirmek. Modeller farklı şemalar arasında eğitimsiz aktarılmaz; sonuçlar ayrı raporlanır.

| Kaynak | Veri / etiket kökeni | Prototipte karar |
|---|---|---|
| [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) | Gerçek anonim satın alma logu; uzman anomali etiketi yok. CC BY 4.0. | Tam veri üzerinde süreç kanıtı ve inceleme kuyruğu; gerçek recall ölçümü yok. |
| [ERPsim occupational fraud](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) | SAP ERPsim simülasyonu; yayıncı senaryo etiketleri, beş bağımsız koşu. | Arşiv indirildi. normal_2 / fraud_1 eğitim, fraud_2 doğrulama, fraud_3 son test. Etiketler bize ait kurallardan türetilmedi. |
| [BPI Challenge 2020](https://www.tf-pm.org/competitions-awards/bpi-challenge/2020) | Gerçek masraf/ödeme ve onay süreçleri; kapsam sayfası etiketli hile benchmark'ı sunmuyor. | Onay/ödeme sürecini genişletmek için uygun aday; bu sürümde indirilmedi veya modellenmedi. |
| [BINet](https://github.com/tnolle/binet) / [BPAD](https://github.com/guanwei49/BPAD) | Sentetik süreçler ve gerçek izlere eklenen yapay anomaliler. Yayıncı yöntemiyle enjeksiyon. | Süreç sırası modeli için literatür ve karşılaştırma adayı; gerçek hile etiketi yerine geçmez. Bu sürümde bu araştırmaların modelleri çalıştırılmadı. |
| [JIRA workflow anomalileri](https://data.mendeley.com/datasets/5yb2xv93w3/1) | 280 yapay olay izi; beklenmeyen aktivite/geçişler. CC BY 4.0. | ERP/finans kapsamı dışında; ana benchmark olarak seçilmedi. |
| [Synthetic CFO sample](https://huggingface.co/datasets/syntheticcfo/synthetic-cfo-sample) | Sentetik ERP/muhasebe örneği; özel sample lisans şartları. | Akademik ERPsim kaynağı önceliklendirildi. Bu örnek indirilmedi, lisansı açık lisans kabul edilmedi. |

## Neden ERPsim?

[Tritscher ve arkadaşlarının makalesi](https://arxiv.org/abs/2206.04460), katılımcıların SAP arayüzünden gerçekleştirdiği normal ve hileli işlemleri açıklar. Birleşik RBKP, RSEG, BKPF ve BSEG tablolarından elde edilen veride satın alma ve muhasebe hileleri etiketlidir. Satış fiyatı/adres gibi alanlara dayanan bazı O2C senaryoları birleşik tabloda kapsam dışıdır; bu benchmark'a satış hilesi tespit iddiası taşımayız.

Yayıncı sayfasındaki 190 MB arşivin tamamı indirildi; yalnız birleşik CSV verileri ve açıklamalar çıkarıldı. Dış kaynak kodu çalıştırılmadı. normal_1: 54.677 / 0; normal_2: 32.337 / 0; fraud_1: 39.430 / 24; fraud_2: 36.778 / 50; fraud_3: 37.407 / 86 (toplam satır / hileli satır). Sayımlar makaleyle karşılaştırılır. Etiketler satır bazındadır; bir hileli belge birden çok satır üretebilir.

## Kullanım ve kapsam

ERPsim için indirilen README'de açık bir veri lisansı bulunamadı. Araştırmacılar veriyi kamuya açık araştırma için sunuyor; bu, CC BY veya ticari yeniden dağıtım lisansı varsaymak için yeterli değil. Ham dosyalar yerelde tutulur ve Git'ten hariçtir; veri lisansı belirtilmemiş olarak raporlanır.

BPI 2019, ERPsim ve Türk mevzuatı sentetik demosunun veri/etiket kökenleri ayrıdır. Türk mevzuatı ihlali etiketleri bu yabancı veri setlerine atanmaz. Kendi enjeksiyon testlerimiz, bağımsız ERPsim etiketleriyle ölçülen sonuçlardan ayrı gösterilir.

Önceki yazışmadaki “ERP-MTDD” adı için bu taramada doğrulanabilir özgün yayıncı/veri kaydı bulunamadı; kaynak kabul edilmedi. Kaynağı doğrulanmayan Kaggle şemaları, etiketli ERP verisi gibi raporlanmadı.

## Yeni aday: DIB General Ledger Data (2026)

[Gronewald ve arkadaşlarının makalesi](https://doi.org/10.1016/j.dib.2026.113257) ile ilişkili [Zenodo v2 kaydı](https://doi.org/10.5281/zenodo.22014653) açık erişimli ve CC BY 4.0 lisanslıdır. Kayıt metaverisi iki dosya listeliyor: 31.1 MB `journal_entries_4203.csv` ve 145 KB Python not defteri. Yazarların sonraki [benchmark çalışması](https://arxiv.org/abs/2610.06133) veriyi 102.429 muhasebe kaydı / 256.232 kayıt satırı, iki mali yıl ve 850 etiketli kayıt (%0,83) olarak tanımlıyor; etiketler sekiz üretilmiş işaretlemeye ayrılıyor: yüksek tutar, yüksek nakit çıkışı, gecikmiş giriş, çok gecikmiş giriş, çalışma dışı saat, hafta sonu, gölge banka hesabı ve çapraz bağlı mahsuplaşma. Alanlar GL hesabı, tutar, giriş gecikmesi, borç/alacak yönü, vergi oranı, kullanıcı ve işlem zamanı gibi muhasebe özelliklerini kapsıyor; satır özelliklerinin bazıları belge bazında türetiliyor.

Bu, ölçek ve etiket çeşitliliği bakımından ERPsim'in (24/50/86 pozitif satırlı küçük fraud koşuları) ötesinde yararlı bir **ayrı genel muhasebe benchmark'ı** olabilir; ancak sentetik, tek kurgusal şirketin verisi ve hatalarla fraud'u birlikte kapsayan denetim anomalileridir. Sekiz etiket hile kanıtı olarak yorumlanmamalı; üretici mekanizmalarıyla tanımlanan anomali etiketleridir. İki mali yıl kronolojik dış test kurmaya imkân verebilir, fakat sınıf/yıl dağılımı ve etiketlerin yıllara göre ayrılabilirliği dosyalar incelenmeden bilinmiyor. Aynı yazar grubu veri ve sonraki değerlendirmeyi yayımladığından, bağımsız kurum/etiket kökeni testi sayılmaz. Şema ERPsim SAP P2P verisiyle aynı değil; ayrı bir adaptör, belge seviyesinde değerlendirme ve yıl bazlı sızıntı kontrolü gerekir. CSV, Zenodo resmî API uç noktasından alındı ve yayımlayıcı MD5 değeri `d7659d06a9bde1c4133ba7caeffe2a4c` ile doğrulandı (31.127.872 bayt); kayıt CC BY 4.0. Ham dosya 256.232 satır, 102.429 farklı `posting_id` belge anahtarı ve 850 pozitif belge (2.008 pozitif satır) içeriyor; `posting_id` aynı belgedeki birden fazla kayıt satırını gruplayan kimliktir. Maksimum `entered_date` ile tarihsel bölme: eğitim 50.728/405 pozitif, doğrulama 23.762/216, test 27.939/229. Test zaman penceresi önceki prototipte bir kez incelendiğinden son ölçüm kör/pristine test değildir. Kaynak CSV için alanlar listelenmiştir; Data in Brief tam metnindeki ayrıntılı sözlük ayrıca doğrulanmadı.

### Synthetic CFO örnek lisansı — açıklama

[Yayıncı veri kartı](https://huggingface.co/datasets/syntheticcfo/synthetic-cfo-sample) lisansı özel `synthetic-cfo-sample-terms` olarak gösteriyor: ücretsiz indirme yalnız değerlendirme ve ticari olmayan kullanım için; yeniden dağıtım, yeniden satış ve rakip bir ürünü eğitme/değerlendirme yasak. Bu nedenle açık veri lisansı olarak sınıflandırılmamalı ve dağıtılan demo/veri paketine eklenmemeli. Kart ayrıca tüm kayıtların sentetik ve planted fraud etiketlerinin üretim sırasında kaydedilmiş olduğunu belirtiyor; bu etiketler gerçek şirket olaylarından bağımsız ground truth değil.
