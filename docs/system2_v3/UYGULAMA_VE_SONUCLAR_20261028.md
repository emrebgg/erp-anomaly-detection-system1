# System 2 V3: açıklama desteği, kontroller ve şablona dönüş

28 Ekim 2026. Arkadaşın araştırma önerisindeki açıklama karşılaştırması ve başarısızlıkta şablona dönüş fikirleri, mevcut dört aileli fatura/ödeme kapsamına uyarlandı. [PDF incelemesi](../tubitak2209/ARKADAS_TASLAGI_INCELEMESI_20261028.md). Özgün PDF ve dondurulmuş V2 kodu/benchmarkı değiştirilmedi.

## Yeni davranış

Kullanıcının açık isteğiyle yerel model, ücretsizliği denetlenen API veya yalnız kaynak özeti seçilebilir. Şema ve yapılandırılmış atıflara ek olarak:

- İddia metnindeki F/R/P kodlarının, iddianın atıf listesiyle uyumu aranır.
- Sayısal ifadeler yalnız o iddianın atıf yaptığı olgu ve kayıtlardaki sayılarla karşılaştırılır. Yazılan ondalık basamağa yuvarlama kabul edilir; yeni oran veya aritmetik üretme izni verilmez.
- ISO tarihleri, para birimleri ve maskelenmiş kimlikler atıf kapsamındaki değerlerle karşılaştırılır.
- Özet, iddiaların birleşik kaynak kapsamıyla kontrol edilir.
- Tek düzeltme turu başarısızsa, kodla hazırlanmış kaynak gözlemleri gösterilir. İlk yanıt, düzeltme hatası ve dönen kullanım bilgisi sunucu tarafında korunur.
- Sağlayıcı kesintisi veya ücretsizliğin doğrulanamaması da şablona dönüş sağlar; ücretli yedek kullanılmaz.

Ekranda üç kip ayrıdır: destek kontrollerini geçen LLM, LLM yerine gösterilen kaynak şablonu ve kullanıcı tarafından seçilmiş yalnız kaynak özeti. Şablon LLM başarısı sayılmaz, anomali tespit kararı vermez. Bu açıklama uç noktası temel ML kararını veya V2 benchmark oranlarını değiştirmez.

## Eski çıktılarda yeniden kontrol

V2'nin önceden görülmüş 100 girdisi ve iki sağlayıcının 200 kayıt değerlendirmesi kullanıldı. Yeni model çağrısı yapılmadı; bu yeni test veya yeni tespit başarısı ölçümü değildir.

| Kaynak | Önceki şema/atıf kontrolünü geçen | Ek V3 mekanik kontrollerini geçen | Önceki teknik başarısızlık |
|---|---:|---:|---:|
| Yerel model | 82 | 43 | 18 |
| EVREN | 75 | 30 | 25 |

Ek denetim, önce geçerli sayılan 157 yanıtın 84'ünde en az bir mekanik destek sorunu buldu. Bu, modelin anlamsal hata veya halüsinasyon oranı değildir: daha sıkı, atıf kapsamına bağlı destek denetimidir. İlk V2 sayımları ve P/R sonuçları aynen korunur.

Aynı 100 girdiden kodla üretilen 100 kaynak şablonu, V3 çıktı/atıf/sayısal destek sözleşmesini geçti. Bu da insanın anlamsal doğrulaması değildir. Şablon, mevcut kaynakta hesaplanmış gözlemleri sunar; gözlemin kesin hata nedeni olduğunu ilan etmez.

Kayıt: outputs/payables_system2_v3/v3-replay-20261028-b/report.json.

## Gerçek modelle geliştirme kontrolü

Önceden bilinen üç kayıt kullanıldı: bir SynB2B yakın tekrar adayı, bir FinRCA hesap uyuşmazlığı ve bir FinRCA ödeme bakiyesi vakası. Gerçek sınıflar çağrı girdisine yüklenmedi; kayıtlar hata analizi için önceden biliniyor. Sonuçları genellenebilir P/R hesabı olarak sunmuyoruz.

İlk V3 isteminde yerel model bilinen bakiye vakasını normal saydı. Kaynak olgusunda fatura durumu paid, tam tahsis kapsamı, aynı para birimi ve sıfır olmayan bakiye bulunduğu görüldü. Görev tanımı, bu gözlenen tutarsızlığı sıradan açık/kısmi ödemeden ayıracak biçimde netleştirildi. Bu geliştirme verisinde yapılan bir değişikliktir.

| Son istem, bilinen vaka | Yerel model | EVREN |
|---|---|---|
| Yakın tekrar adayı | Yetersiz kanıt | Fatura tekrarı |
| Hesap uyuşmazlığı | Hesap eşleşmesi | Hesap eşleşmesi |
| Ödendi durumundaki fatura/tahsis bakiyesi | Ödeme bakiyesi | Ödeme bakiyesi |

Son turda altı yanıtın tamamı birinci denemede mekanik kontrolleri geçti. Yerel model tekrar adayında çekimser kaldı; bu bir doğru tespit olarak sayılmadı. Altı yanıtın kontrolü geçmesi, altı kararın anlamsal olarak doğru olduğu veya precision/recall'ın yükseldiği anlamına gelmez.

Önceki istem ve yanıtlar silinmedi. İlk tur: v3-dev-20261028-a; son tur: v3-dev-20261028-b. Her ikisi outputs/payables_system2_v3 altında plan, kaynak kopyası, ham yanıt, model kimliği ve kilitlerle korunur.

## Kontroller

İlgili eski/yeni Python testlerinin 62'si geçti. Bunlar yanlış atıf kapsamındaki sayıları reddetme, tarih/kimlik desteği, ondalık yuvarlama, ücretli modelde üretim isteğini engelleme, düzeltme sırasında servis hatasında ilk yanıtı koruma ve yalnız şablon kipinde hiç LLM çağrısı yapmama senaryolarını içerir. Web derlemesi başarılıdır; denetleyicide yalnız önceki üç bileşen uyarısı bulunur.

## Araştırma sınırları

Bu bir anlamsal doğruluk veya nedensel açıklama doğrulayıcısı değildir. Bir sayının doğru kaynak kapsamında bulunması, cümlenin doğru özneye bağlandığını veya çıkarımının doğru olduğunu göstermez. Doğru olabilecek fakat destek kapsamı dar olan bir cümle de reddedilebilir. Şablon yalnız gözlem verir; gerçek şirket veya mevzuat uygunluğu doğrulaması yoktur.

K0/K1/K2 ortak kayıt karşılaştırması, insan iddia etiketleri ve kör uzman puanlaması destek döneminin araştırması olarak planlandı; tamamlanmış sayılmadı. Mevcut V2 tespit sonuçları kaynak bazında [önceki rapordadır](../system2_v2/SONUCLAR_20261028.md).

## Çalıştırma

Güncel önizleme: http://127.0.0.1:8775/fatura-odeme?v=guard-v3-final

Güncel açıklama: POST /api/payables-system2-v3/review. Sağlayıcı değerleri ollama, evren ve template. Yalnız kullanıcı isteğiyle çağrılır; ölçülmüş raporu değiştirmez.

Tekrar geliştirme kontrolü için depo kökünde .venv/Scripts/python.exe -m payables_system2_v3.development kullanılır. prepare ve run aşamaları yeni, benzersiz bir çalışma adı gerektirir. replay aşaması eski yanıtların mekanik denetimidir, model çağrısı yapmaz. Ham çıktılara göre ek ayar yapılırsa yeni isimle yeni geliştirme turu açılır.
