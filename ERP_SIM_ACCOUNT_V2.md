# ERPsim hesap ve satır modeli — v2

Bu çalışma System 1 anomali tespit prototipidir. SAP ERPsim yayıncısının etiketlediği simülasyon kayıtlarında, belgenin birkaç satırına yayılan hataları belge özeti içinde kaybetmeden incelemeyi amaçlar. Gerçek şirket hilesi, Türk mevzuatı ihlali veya yeni kör test başarısı ölçmez. [Yayıncı](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) ve [makale](https://arxiv.org/abs/2206.04460) veri kökenini açıklar.

## Kapsam ve veri

Pilot, SAP ERPsim muhasebe belgelerindeki ekonomik tutarlılık ve belge/satır bağlamıyla sınırlıdır. Geliştirme koşuları `normal_2`, `fraud_1`, `fraud_2`: **108.545 satır / 32.558 belge / 74 pozitif satır / 18 pozitif belge**. Önceden incelenmiş `fraud_3`: **37.407 satır / 10.207 belge / 86 pozitif satır / 14 pozitif belge**. Negatif stres `normal_1`: **54.677 satır / 17.087 belge**; pozitif etiket yoktur.

Beş koşunun tamamındaki 200.629 kaynak satırı korunur. Belge kimliği koşu adıyla birlikte oluşturulur. Belge, en az bir satırı yayıncı tarafından pozitif etiketlenmişse pozitif kabul edilir; bir belge alarmı bütün satırların hileli olduğu anlamına gelmez.

## Yeni girdiler

Önceki 119 satır / 238 belge özelliği korunur. Hesap bağlamı eklenince **187 satır / 453 belge girdisi** oluşur.

- Beş hesap alanı sayısal büyüklük olarak değil, şirketin hesap planına ait nominal kategoriler olarak kullanılır.
- Hesap ve işlem/hesap türü/borç-alacak/kayıt anahtarı birlikteliklerinin desteği yalnız normal eğitim belgelerinden öğrenilir. Destek kaynak satırı sayısı değil, farklı belge sayısıdır.
- İşlem birim fiyatı `abs(yerel tutar) / abs(miktar)` ve stok birim değeri `stok değeri / stok miktarı` karşılaştırılır. Oran ve log oran, para ve miktar ölçeğinin ortak etkisini azaltır. Miktar sıfır, stok sıfır/negatif veya ölçü birimi belirsizse karşılaştırma eksik olarak işaretlenir.
- İşlem, hesap türü, hesap ve ölçü birimi; ayrıca malzeme bağlamında normal medyan/MAD referansları öğrenilir. Sekiz farklı belgeden az destekli grupta küresel referansa dönülür ve bu dönüş modele bildirilir.
- Belge özetinde minimum, maksimum ve medyan; ayrıca farklı hesap türlerinin fiyat oranları ayrı tutulur.

İşlem fiyatının stok değerinden farklı olması tek başına hile kanıtı değildir. İskonto, farklı değerleme veya normal ticari koşullar fark yaratabilir. Bu alanlar istatistiksel girdilerdir. Ham satır etiketi, belge numarası, satır kimliği, satıcı ve malzeme kimliği model girdisi değildir; malzeme yalnız normal referans grubunu bulmakta kullanılır.

Belge özetleyici, önceki özeti aynı değerlerle üretir. Geliştirme verisindeki ayrı eşitlik kontrolünde özetleme süresi 67,7 saniyeden 19,9 saniyeye indi; yaklaşık 3,4 kat hızlanma tüm eğitim süresinin ölçümü değildir.

## Modeller ve seçim

Altı öğrenici, eğitim başlamadan belirlenen dokuz aday üretir:

| Öğrenici | Girdi | Belge skoru |
|---|---|---|
| `doc_context_cb` | Önceki belge özellikleri | CatBoost belge skoru |
| `doc_account_cb` | Hesap özellikli belge | CatBoost belge skoru |
| `doc_account_lgb` | Hesap özellikli belge | LightGBM belge skoru |
| `row_context_cb` | Önceki satır özellikleri | En yüksek satır / en yüksek iki satır ortalaması |
| `row_account_cb` | Hesap özellikli satır | En yüksek satır / en yüksek iki satır ortalaması |
| `row_account_xgb` | Hesap özellikli satır | En yüksek satır / en yüksek iki satır ortalaması |

CatBoost kategorileri doğal biçimde kullanır. LightGBM eğitimde öğrenilen tamsayı kategori kodlarını açıkça kategorik özellik olarak alır; bilinmeyen kategori eksik kodla temsil edilir. Önceki v1 LightGBM kodları sayısal özellik gibi kullanıyordu. XGBoost eğitimde öğrenilen one-hot kodlamayı kullanır; seyrek matriste sayısal sıfırlar açıkça korunur, miktar sıfırı eksik değerle karışmaz. Yeni öğreniciler CPU'da çalışır; bu deney TabICL/Torch/GPU gerektirmez. Önceki GPU deneyi kendi sürümünde korunur.

Bu giriş tercihleri [CatBoost kategorik özellik belgeleri](https://catboost.ai/docs/en/features/categorical-features), [LightGBM kategori/eksik değer belgeleri](https://lightgbm.readthedocs.io/en/latest/Advanced-Topics.html) ve [XGBoost seyrek–yoğun veri farkı açıklaması](https://xgboost.readthedocs.io/en/stable/faq.html) ile uyumludur. Başarı artışı bu belgelerden çıkarılmaz; aşağıdaki deneyde ayrıca ölçülür.

Üç katlı ayrım bütün belgeyi aynı katta tutar; rastgelelik tohumu 42'dir. Katlar aynı simülasyon koşularındaki belgeleri ayırır. Satır modelleri gerçek yayıncı satır hedefiyle öğrenir; belge hedefi her satıra kopyalanmaz. Normal referanslar her katın yalnız tamamen negatif eğitim belgelerinden öğrenilir. Eğitim veya değerlendirmede negatif kayıtlar atılmaz.

Her aday için eşik OOF geliştirme skorlarından seçilir: birlikte precision ve recall ≥%90 ve en az üç TP sağlanırsa bu noktalar arasından; sağlanmazsa en yüksek OOF F1. Bağlarda precision ve eşik kullanılır. Aday seçimi hedefin sağlanması, F1, AP, precision ve ad sırasına göre yapılır. Satır birleştirme kuralları sabittir; öğrenilmiş karışım ağırlığı yoktur.

Son model/eşik seçimi, nihai eğitimler ve dosya özetleri `freeze.json` içine kaydedilmeden stres koşuları yüklenmez. Tahminler etiket dosyalarından ayrı kaydedilir. Önceki gelişmiş modelle karşılaştırma kapısı da yalnız OOF değerlerine dayanır: yeni adayın F1, AP ve TP'si önceki adaydan düşük olmamalıdır. Bu kapı üretim sertifikası veya bağımsız doğrulama değildir.

## Tekrar üretim ve inceleme

Çalışma çıktısı `outputs/erpsim_account_v2`; giriş noktası:

```powershell
.\.venv\Scripts\python.exe -X utf8 prepare_erpsim_account.py
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v2
.\run_web.ps1 -Rebuild
# http://127.0.0.1:8000/etiketli-erpsim?version=v2
```

Hazırlama aracı yayıncının arşivini indirip sabit SHA-256 ve arşiv içeriğiyle doğrular; üç eski karşılaştırma metadata dosyasını Git'teki özetleriyle kontrol ederek hazırlar. Mevcut ve farklı dosyayı üzerine yazmaz. Bu işlem eski v1 modellerini kurmaz; temiz kurulumda v1 ekranının hazır olmaması beklenir. v2 eğitimini çalıştırıp ekranda v2 seçin. Kaynak/model/tahmin/etiket dosyaları Git'e alınmaz. Tamamlanmış çıktıya tekrar giriş bütünlüğü doğrular; yeniden eğitmez. Yarım kalmış deneyi koruyun ve yeni çıktı yolu kullanın. Protokol veya özellik değişikliği ayrı kod ve deney sürümü gerektirir.

API `version=v1|v2|v3` ile rapor, örnek ve kaynak kanıtını aynı sürümden sunar. v3 ayrı [geniş kaynak karşılaştırmasıdır](ERP_SIM_SOURCE_V3.md). Bilinmeyen model reddedilir; eksik veya bozuk paketten başka sürüme sessiz dönüş yapılmaz. İnceleme modeli filtresi deneyin seçilen modelini/eşiğini değiştirmez. Satır modelinde kaynak satırlar skor sırasıyla görünür; odak kaydın gerçek model girdileri ve belge skoruna katkı veren en yüksek bir/iki kayıt gösterilir. Bunlar nedensel açıklama veya hukuki gerekçe değildir.

## Ölçüm sınırı

Yalnız 18 pozitif geliştirme belgesi bulunduğu için tek belge sonuçları belirgin değiştirir. OOF hem model hem eşik seçimi içindir. `fraud_3` daha önce görülmüştür; `normal_1` geliştirmedeki bir koşuyla aynı katılımcı grubundandır. Aynı şirketten bağımsız zaman bölümü veya yeni şirket doğrulaması yoktur. Hesap planının başka şirkete aktarımı, yeni anomali türleri, mevzuat kontrolleri ve tamamlanmamış belge üzerinde anlık tespit henüz doğrulanmamıştır.

Sonuçlarda TP/FP/FN/TN, AP, senaryo bazlı kaçırmalar, negatif koşudaki alarm yükü ve betimleyici Wilson aralıkları birlikte değerlendirilmelidir. Gerçek şirket precision/recall alanları boş kalır; System 2 kullanılmaz.

## Tamamlanan v2 sonuçları

Analiz kimliği: `dd93d2dcae939c10940b7807266328a5775f832900b94919d1cc8322ea3010ee`. Geliştirme seçimi `doc_account_cb`; karşılaştırma kapısı **geçmedi**. Önceki güçlü modelin OOF F1/AP/TP değerleri 0,5405 / 0,4173 / 10; bu sürümün seçimi 0,5143 / 0,4413 / 9. AP artsa da F1 ve doğru tespit sayısı azaldığı için başarılı bir yükseltme olarak sunulmaz.


### OOF geliştirme · 32.558 belge / 18 pozitif

| Aday | Precision | Recall | F1 | AP | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---:|
| `doc_context_cb` | 0.4000 | 0.4444 | 0.4211 | 0.3890 | 8 / 12 / 10 / 32528 |
| `doc_account_cb` | 0.5294 | 0.5000 | 0.5143 | 0.4413 | 9 / 8 / 9 / 32532 |
| `doc_account_lgb` | 0.5714 | 0.2222 | 0.3200 | 0.3456 | 4 / 3 / 14 / 32537 |
| `row_context_cb_max` | 0.3438 | 0.6111 | 0.4400 | 0.3959 | 11 / 21 / 7 / 32519 |
| `row_context_cb_top2` | 0.4091 | 0.5000 | 0.4500 | 0.3512 | 9 / 13 / 9 / 32527 |
| `row_account_cb_max` | 0.4074 | 0.6111 | 0.4889 | 0.4049 | 11 / 16 / 7 / 32524 |
| `row_account_cb_top2` | 0.4231 | 0.6111 | 0.5000 | 0.4109 | 11 / 15 / 7 / 32525 |
| `row_account_xgb_max` | 0.3846 | 0.5556 | 0.4545 | 0.3984 | 10 / 16 / 8 / 32524 |
| `row_account_xgb_top2` | 0.4000 | 0.5556 | 0.4651 | 0.4040 | 10 / 15 / 8 / 32525 |

### Önceden görülmüş fraud_3 · 10.207 belge / 14 pozitif

| Aday | Precision | Recall | F1 | AP | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---:|
| `doc_context_cb` | 0.7778 | 0.5000 | 0.6087 | 0.7631 | 7 / 2 / 7 / 10191 |
| `doc_account_cb` | 0.8000 | 0.2857 | 0.4211 | 0.6665 | 4 / 1 / 10 / 10192 |
| `doc_account_lgb` | 1.0000 | 0.2143 | 0.3529 | 0.7141 | 3 / 0 / 11 / 10193 |
| `row_context_cb_max` | 0.7273 | 0.5714 | 0.6400 | 0.7734 | 8 / 3 / 6 / 10190 |
| `row_context_cb_top2` | 0.8750 | 0.5000 | 0.6364 | 0.7698 | 7 / 1 / 7 / 10192 |
| `row_account_cb_max` | 0.8889 | 0.5714 | 0.6957 | 0.7621 | 8 / 1 / 6 / 10192 |
| `row_account_cb_top2` | 0.8889 | 0.5714 | 0.6957 | 0.7466 | 8 / 1 / 6 / 10192 |
| `row_account_xgb_max` | 0.8333 | 0.3571 | 0.5000 | 0.7624 | 5 / 1 / 9 / 10192 |
| `row_account_xgb_top2` | 0.8333 | 0.3571 | 0.5000 | 0.7850 | 5 / 1 / 9 / 10192 |

Bu stres tablosu yeni kör test değildir. Deneyde seçilen model ve eşik yalnız yukarıdaki OOF geliştirme sonuçlarından gelir.

### Seçilen modelin senaryo sonuçları

| Senaryo | Bulunan / pozitif belge |
|---|---:|
| `Corporate_Injury_I` | 0 / 2 |
| `Invoice_Kickback_I` | 1 / 2 |
| `Invoice_Kickback_II` | 0 / 2 |
| `Larceny_I` | 0 / 2 |
| `Larceny_II` | 1 / 1 |
| `Larceny_III` | 0 / 3 |
| `Larceny_IV` | 2 / 2 |

### Negatif stres · 17.087 belge

| Aday | Yanlış alarm |
|---|---:|
| `doc_context_cb` | 0 |
| `doc_account_cb` | 0 |
| `doc_account_lgb` | 0 |
| `row_context_cb_max` | 13 |
| `row_context_cb_top2` | 6 |
| `row_account_cb_max` | 10 |
| `row_account_cb_top2` | 10 |
| `row_account_xgb_max` | 9 |
| `row_account_xgb_top2` | 9 |

Rapor/plan/dondurma özeti `docs/benchmarks/erpsim_account_v2/` altında; veri, tahmin ve model dosyaları yerel pakette tutulur. Yeniden yüklenen altı modelin iki stres koşusundaki bütün skorları ve satır birleştirmeleri ayrıca doğrulandı.
