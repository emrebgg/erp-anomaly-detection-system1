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
