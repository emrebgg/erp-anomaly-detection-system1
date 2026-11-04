# Eşleşmiş LLM açıklama deneyi: sonuçlar

2 Kasım 2026. `procurement_llm_v1`. Bütün ham cevaplar puanlama başlamadan kilitlendi. Sonraki tablolar kayıtlı cevaplardan üretildi; yeniden çağrı veya çıktı onarımı yapılmadı. [Önceden yazılan plan](PROCUREMENT_LLM_PLAN.md), [uzman erişimi olmadan tez kapsamı](THESIS_NO_EXPERT_ROUTE.md).

## Ana bulgu

Aynı talimat ve olgu paketinde şema kullanılması mevcut mekanik sözleşme geçişini **28/36'dan 34/36'ya** çıkardı. Tam kimlik atfı **29/36'dan 36/36'ya** çıktı. Bununla birlikte geçen çıktılarda miktar/tutar ve eksik belge anlatımı sorunları görüldü. Bu deneyin sonucu **hukuki doğruluk veya tam anlam desteği yüzdesi değildir**.

## Örnek ve paydalar

48 farklı sentetik girdi, 32 aile/ayar grubu ve **34 farklı olgu paketi** var. Bunlar önceki geliştirmede görülen arketiplerden seçildi; bağımsız kör test değil. Her kolda 36 aktif ve 12 bulgusuz vaka var. Bulgusuz vakalar modele gönderilmedi ve model başarısı sayılmadı. Toplam **72 gerçek yerel POST**, 144 kol/vaka kaydı var; şablon için model çağrılmadı. Bağlantı/üretim zaman aşımı yoktu. Gruplar içinde de benzer ve bazı gruplar arasında aynı olgu paketleri bulunuyor; örnek sayısı bağımsız durum sayısı diye yorumlanmıyor.

| Kol | Aktif vaka | Katı ayrıştırma | Tam kapsam / atıf | Sözleşme geçişi | Geri dönüş |
|---|---:|---:|---:|---:|---:|
| Şablon referansı | 36 | 36/36 | 36/36 | Uygulanmaz¹ | 0 |
| JSON biçimli LLM | 36 | 33/36 | 29/36 | 28/36 (%77,78) | 8 |
| Şema kısıtlı LLM | 36 | 36/36 | 36/36 | 34/36 (%94,44) | 2 |

¹ Şablon gözlemleri hesaplanan rakamları içerebilir. Bu referansa LLM'nin rakamsız metin kuralı uygulanmaz. Tablo ortak yapı/kapsama/atıf ölçülerini gösterir; üç kol için ortak anlamsal doğruluk skoru oluşturmaz.

**Eşleşmiş fark:** +16,67 yüzde puan. Şemanın tek başına geçtiği 6, JSON'un tek başına geçtiği 0, ikisinin geçtiği 28, ikisinin reddedildiği 2 vaka var. Önceden tanımlı aile/ayar grubu yeniden örneklemesinin betimsel aralığı +5,26 ile +30,56 puan; 36 vaka / 28 aktif gruba koşulludur. Aynı arketipler, tekrarlanan olgu paketleri, tek model ve tek üretim tohumu nedeniyle nüfus üstünlüğü veya genel istatistiksel doğrulama iddiası kurulmaz.

![Sözleşme karşılaştırması](figures/procurement_llm_v1/contract_comparison.png)

## Reddedilen ham cevaplar

JSON kolunda üç katı şema hatası, dört bulgu kapsam hatası ve bir yasak sözcük/atıf reddi var. Şema kolunda iki yasak sözcük/atıf reddi var. Bunlar 8 ve 2 şablona geri dönüş oluşturdu. Geri dönüşler başarılı LLM üretimine eklenmedi. Aynı maddeyi iki bulgu gibi anlatma veya boş olgu listeli ek bir iddia üretme JSON kolunda görüldü; tam kimlik şeması bu yapı hatalarını bu örneklerde önledi.

Yasak sözcük denetimi ihtiyatlı bir metin filtresidir. Örneğin “kesinleşmiş ödemeler” ifadesindeki “kesin” de reddedilebilir; ret kodu tek başına hukuki hüküm veya yanlış anlam etiketi değildir. Bu sürümün denetimleri sonuçlar görüldükten sonra değiştirilmedi.

## Sözleşme geçişinin sınırı

`L00-09` miktar vakasında iki kolun kabul edilen metni “net miktar”ı “sipariş tutarı” ile karşılaştırıyor. İkinci iddia da kabul miktarını “tutar” olarak anlatıyor. Olgu ve kaynak kimliklerinin doğru kopyalanması, ölçü biriminin doğru anlatıldığını göstermiyor.

`L00-06` girdisinde onay referansı boş, piyasa araştırma referansı mevcut. İki kolun kabul edilen metni ikisini de eksikmiş gibi anlatıyor; ayrıca “hükümle çelişmektedir” ifadesi mevcut yasak sözcük filtresinden geçiyor. Bu, geliştiricinin örnek incelemesidir; bağımsız hukuk uzmanı puanı veya bütün veri için anlamsal hata oranı değildir. Model paketinde mevcut araştırma referansının ayrı alanı bulunmadığı için bilgi aktarımının yetersizliği de etkili olabilir.

Sabit miktar/para sözcük taraması her LLM kolunda **8 uygun ayrıştırılmış iddianın 4'ünü** bayrakladı; bunlar sözleşmeden geçen iddialardı. İlk cümleyle sınırlı bu tarama ikinci cümledeki para sözcüğünü kaçırabilir. Araştırma-eksiklik taraması her LLM kolunda 4/4, şablonda da 4/4 bayrak üretti: şablonun “onay veya araştırma” anlatımı da eşleştiği için bayrak doğrudan hata etiketi yapılamaz. Diğer iki tanımlı örüntünün sıfır bayrağı doğruluk kanıtı değildir. Bayrakların kapsam ve yanlış alarm oranı ölçülmedi.

## Süre ve girdi eşitliği

İki kola aynı toplam **45.722 girdi tokeni** raporlandı. JSON: ortanca 1,7649 sn, en uzun 22,6357 sn, 3.458 çıktı tokeni. Şema: ortanca 1,5914 sn, en uzun 3,4423 sn, 3.043 çıktı tokeni. İlk yükleme/önbellek ve tek bilgisayarın etkileri nedeniyle hız üstünlüğü iddia edilmez. Sıra vakalar arasında dönüşümlüydü; her gerçek çağrının süre ve sağlayıcı cevabı korundu.

## Diğer kanıtlarla ilişki ve izleme kararı

Bu örneklerde önceden ayrı yazılan 48 odak kontrol beklentisi ve 48 kaynak politikası beklentisi motorla eşleşti. Bu, önceki V2'deki 36 muhafazakâr uyuşmazlığı ortadan kaldırmaz ve uzman doğrulaması sayılmaz. Önceki 250.000 satırlık tespit deneyi değişmedi; onun olumsuz birincil sonucu korunur.

Mevcut şablon ve kaynak/olgu tablosu ana kanıt olarak kalır. LLM metni denetlenmemiş taslaktır. Sonraki araştırma hipotezi, eksik/mevcut belge ve ölçü türünü açık taşımanın etkisi olabilir; yeni sürüm, yeni plan ve ayrı değerlendirme koşulları gerektirir. Bu görülmüş vakalar yeniden ayarlanarak yeni başarı yüzdesi elde edilmez.

## Tekrar üretim ve erişim sınırları

Tam kayıt: `docs/benchmarks/procurement_llm_v1/`. `plan.json`, `inputs.json`, `answers.json`, `payloads.json`, istek niyetleri, 144 ham kayıt, `raw_lock.json`, `report.json`, `cases.csv` ve `publication.json` korunur. Okuma eki: `output/meeting/llm-v1-claim-audit.md`. Doğrulama mevcut kod/kaynak/ham cevap bütünlüğünü ve raporun yeniden hesabını kontrol eder; yeni model üretmez:

```powershell
.venv/Scripts/python.exe -m procurement_llm_study.pipeline verify --folder docs/benchmarks/procurement_llm_v1
```

Rapor SHA-256: `50fdf44fd9229f1c46a4861a6d17d86eab9fd517e05b4c7c4423d24f6a81e665`. Model: `qwen3.5:9b-q8_0`, dosya özeti `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`. Ollama: `0.31.2`.

Bağımsız uzman, gerçek kurum başarısı, bütün metnin anlam doğruluğu ve okunabilirlik puanı **ölçülmedi**. 5018 m.33'ün açık güncelleme zinciri bu deneyle çözülmedi. Kaynak ve atıf ölçümleri, [ALCE'nin ayrı doğruluk/atıf boyutları](https://aclanthology.org/2023.emnlp-main.398/) yaklaşımıyla kavramsal olarak ilişkilidir; ALCE metriklerini uyguladığımız iddia edilmez. Üretim mekanizması [Ollama resmî şema belgeleri](https://docs.ollama.com/capabilities/structured-outputs) ile kontrol edildi.
