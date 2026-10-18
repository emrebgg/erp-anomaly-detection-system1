# Eşleşmiş eğitim bütçesi: yakın tekrar özellikleri

Deney kimliği: `matched_repeat_v1`. Önceki 50.000 kayıt / 400 ağaç denemesi,
360.000 kayıt / 1.000 ağaçla eğitilen V3 ile eğitim bütçesi açısından eşleşmiyordu.
Bu deneyde tek fark 16 yeni geçmiş özelliğidir.

- Her iki yöntem: aynı 360.000 eğitim kaydı, CatBoost GPU, 1.000 ağaç,
  derinlik 6, öğrenme oranı 0,04; tohumlar 11, 22, 33.
- Kontrol: mevcut 74 özellik. Önceden ilan edilen ana aday: 90 özellik.
- Her biri aynı iki bağımsız doğrulama ağındaki 200.000 kayıttan kendi eşiğini
  seçer. Amaç her doğrulama ağında en az %90 precision ve 10 TP koşuluyla
  toplam recall'ı yükseltmektir. V3'ün eşik algoritması aynen kullanılır.
- Aile seçimi, sınıf ağırlığı, uzman model veya doğrulamada yeniden eğitim yoktur.
- Altı model ve bütün eşikler dondurulduktan sonra 2026101841/42/43 tohumlarıyla
  üç yeni ağ üretilecek; her biri 100.000 kayıt, 1.500 pozitif, 300 T2 içerir.
- Ana hipotez: her ağda üç model tohumu ortalama precision ≥%90, genel recall
  ≥%90, T2 recall kazancı ≥3 puan ve eşli koşullu %95 aralık alt ucu >0,
  AP kaybı ≤1 puan; ayrıca bütün ana aday doğrulama eşikleri precision kapısını
  geçmeli. Bütün koşullar gerekir. Testte başka aday seçilmez.

Makro ortalamalar ağ ve model tohumlarını eşit ağırlıklandırır. Aynı işlemleri
gören üç modelin hata sayıları toplanmaz. Eşli bootstrap satıcı gruplarını
her sabit ağ içinde birlikte örnekler; gerçek şirketler evrenini temsil etmez.
GPU yeniden eğitimi birebir deterministik değildir; kaydedilen ağırlıklar ve
hesaplanan skorlar SHA-256 ile bağlanır.

Bu ağlar yayıncının aynı sentetik üreticisinden gelir. Gerçek şirket doğruluğu,
farklı üretim mekanizmasına genelleme veya literatür rekoru iddiası kurulamaz.
Eski V3, önceki tekrar deneyi ve sonuçları değiştirilmez. Yeni profil araştırma
içindir; başarı kapısı geçilse bile kendiliğinden üretime alınmaz.

Çalıştırma sırası:

```powershell
.venv/Scripts/python.exe -X utf8 -m matched_repeat.pipeline --phase prepare
# plan.json ve hesaplama kodunu commit et
.venv/Scripts/python.exe -X utf8 -m matched_repeat.pipeline --phase fit
# freeze.json ve altı fit.json dosyasını commit et
.venv/Scripts/python.exe -X utf8 -m matched_repeat.pipeline --phase evaluate
```

Plan ve toplulaştırılmış kanıtlar `docs/benchmarks/matched_repeat_v1/`, tam yerel
veri/ağırlık/skorlar Git dışındaki `outputs/matched_repeat_v1/` altındadır.

## Sonuç: 18 Ekim 2026

Plan/kod commit'i **2deedc1**, altı model/eşik dondurma commit'i **e4e670a**.
Üç test ağı bu dondurmadan sonra üretildi. Her biri 100.000 işlem / 1.500 pozitif
ve her hile senaryosunda 300 pozitif içerir. Tek bir yöntem önceden ana aday
ilan edildi; test sonucuna göre kazanan aile seçilmedi.

| Yöntem | Precision | Recall | F1 | AP | T2 recall |
|---|---:|---:|---:|---:|---:|
| Kontrol74 | %90,3751 | %93,3556 | %91,8381 | %98,0847 | %79,0000 |
| Ana aday90 | %89,9869 | %93,1778 | %91,5529 | %97,9977 | %78,4074 |

Değerler üç ağ ve üç model tohumunun eşit ortalamasıdır. Ana adayın recall farkı
**−0,1778 puan**, T2 recall farkı **−0,5926 puan**. Satıcı gruplarıyla 1.000 eşli
bootstrap tekrarında koşullu %95 aralıklar sırasıyla **−0,5144…+0,1412** ve
**−2,0709…+0,8218** puandır. İkisi de sıfırı içerir: üstünlük kanıtı yoktur.
Bu aralıklar sabit üç ağ/model setine koşulludur.

| Yeni ağ | Kontrol P / R | Aday P / R | T2 kontrol / aday |
|---|---:|---:|---:|
| 2026101841 | %91,19 / %93,18 | %90,55 / %93,07 | %81,11 / %81,00 |
| 2026101842 | %88,95 / %93,22 | %88,61 / %92,80 | %77,22 / %75,33 |
| 2026101843 | %90,98 / %93,67 | %90,80 / %93,67 | %78,67 / %78,89 |

Bütün ana aday doğrulama eşikleri precision kapısını geçti. Testte genel recall
ve AP kaybı koşulları sağlandı; her ağda precision, en az +3 puan T2 kazancı ve
pozitif aralık koşulları sağlanmadı. **Hipotez başarısızdır.** Önceki küçük
eğitim bütçeli deneyin zayıflığı, bu özelliklerin yararını tek başına
açıklamıyormuş; eşit ve daha büyük bütçede de kazanç gözlenmedi.

Yalnız **model tohumu11** için 300.000 farklı işlemde kontrol: **4.193 TP /
435 FP / 307 FN**; aday: **4.196 TP / 450 FP / 304 FN**. Bu tek koşuda adayın
3 ek tespiti, üç tohum ortalamasının daha kötü oluşuyla çelişmez; iyi görünen
tohum seçilmemelidir. Bu hata sayıları üç modelin toplamı değildir.

Kontrolün bu koşudaki 307 kaçırmasının 194'ü T2, 65'i satıcı enjeksiyonu,
48'i kabuk satıcı halkasıdır. T3/T5'te bu koşuda kaçırma yoktur; bütün
koşullarda kusursuzluk anlamına gelmez. En büyük açık hâlâ yakın tekrarlardır.

## Ekran ve açıklama

`/karsilastirmalar` sayfasının ilk kartında aynı bütçeli tablo, başarı koşulları,
ağ sonuçları ve yeni bulunan/kaybedilen/ek yanlış alarm/azalan yanlış alarm
filtreleri bulunur. İnceleme kuyruğu yalnız **model tohumu11** içindir; iki
model de kendi doğrulamada dondurulmuş eşiğini kullanır. **Karşılaştır** düğmesi
aynı faturada iki modelin skorlarını ve ayrı native TreeSHAP açıklamalarını açar.
Kontrolün 74, adayın 90 katkısı ham log-odds toplamını yeniden kurar; sigmoid
dönüşümü kayıtlı skorla doğrulanır. Etiket/senaryo yalnız ölçüm/gösterim içindir,
model veya açıklama girdisi değildir. LLM kullanılmaz; nedensel/hukuki gerekçe
ve gerçek hile olasılığı iddiası kurulmaz.

## Karar ve sonraki deney

Çalışan V3 korunur. Bu negatif sonucu silip aynı testte eşik/özellik aramak
yerine, sonraki geliştirme eğitim/doğrulamada farklı öğrenici veya kayıp
işlevinin etkisini ayrı bir kayıtlı karşılaştırmada sınamalıdır. Yeni bir ana
aday ilan edilirse başka görülmemiş test ağları gerekir. Gerçek şirket
başarısını ölçmek için ayrıca uygun etiketli gerçek fatura verisi gerekir;
aynı üreticiden yeni tohumlar bu eksikliği gidermez.
