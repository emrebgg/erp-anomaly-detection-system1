# ERP anomali ve mevzuat açıklaması: mimari değerlendirme

13 Kasım 2026. Bu belge çalışan kodu ve denetimdeki doğrudan kanıtları
özetler. İş odağı satın alma, ihale, sözleşme, ödeme ve yıllık alım
kontrolleridir. Diğer ERP modüllerinin tamamının kapsandığı ileri sürülmez.

```mermaid
flowchart TD
    ERP[ERP kayıtları: Excel / JSON] --> Intake[Alan, durum, kimlik, para ve tarih doğrulaması]
    Intake --> Rules[Kural ve belge bağlantısı kontrolleri]
    Intake --> Process[Süreç sırası, tekrar ve bekleme]
    History[Ayrı geçmiş: öğrenme ve kalibrasyon] --> ML[ML inceleme adayı]
    Process --> ML
    Rules --> Evidence[Bulgu, hesaplanan olgu ve kaynak kayıt kimlikleri]
    Process --> Evidence
    ML --> Evidence
    Evidence --> Retrieval[Bulgu sorgusu ve kaynak getirme]
    Corpus[Baytları sabitlenmiş resmî hüküm parçaları] --> Scope[Kurum, işlem türü, tarih ve bulgu bağlantısı]
    Scope --> Retrieval
    Retrieval --> Grounded[Uygun hükümle koşullu LLM taslağı]
    Retrieval --> Limited[Kaynak eksikliğinde olgusal açıklama veya çekimserlik]
    Grounded --> Checks[Kimlik, atıf, sayı ve metin sınırı kontrolleri]
    Limited --> Checks
    Evidence --> Store[Kayıt, sürüm, rapor ve yedek]
    Checks --> Store
    Store --> Review[Belge ve insan incelemesi]
```

## Katmanların görevi ve sınırı

| Katman | Kod | Sağlanan davranış |
|---|---|---|
| Girdi | `procurement_legal/schemas.py`, `imports.py`, `procurement_desktop/intake.py` | Eksik durumları varsaymaz; para/tarih/kimlik hatalarını ve tutarsız bağlantıları açıkça ele alır |
| Kural tespiti | `procurement_legal/engine.py` ve ödeme/ihale/sözleşme/bütçe modülleri | Sayısal ve ilişkisel kontrolleri, belge eksikliği ve kapsam dışı durumlarından ayırır |
| Süreç ve ML | `procurement_process/core.py`, `learning.py` | Aynı süreci bir arada tutar; gün hassasiyetinde sıra belirsizliğini korur; ayrı geçmişle model ve kalibrasyon oluşturur |
| Mevzuat | `procurement_legal/corpus.py` ve modül kaynak kayıtları | Özgün dosya/alıntı kimliği, seçili hüküm sürümü ve tarih aralığını doğrular |
| RAG | `procurement_rag/retrieval_v2.py`, `rationales_v3.py` | Türkçe sözcük normalleştirmeli BM25 kullanır; uygun tarihteki her kaynak, her bulgunun dayanağı sayılmaz |
| LLM | Kayıt, süreç ve veri kütüphanesi açıklama yolları | Gerçek model isteğini/yanıtını saklar; kaynaklı taslak ile yalnız olgusal açıklamayı ayrı işler |
| Saklama | `procurement_desktop/store.py`, `validation.py`, `history.py` | Hesapları ve bağları yeniden doğrular; eski sonucu kendi hesaplayıcısıyla açar; yeni incelemeyi ayrı kimlikle oluşturur |

Model skoru, kaynak sıralama skoru ve hukuki uygulanabilirlik ayrı
değerlerdir. Bir sayı eşleşmesi o sayının anlamını veya birimini doğrulamaz.
Kurum ve veri tamlığı beyanlarının doğruluğu asıl belge incelemesi gerektirir.

## Gereksinimlerle doğrudan kanıtların eşleşmesi

| Gereksinim | 13 Kasım kanıtı | Sınır |
|---|---|---|
| Kayıt hazırlama | Gerçek Excel dosyasının arayüzden aktarılıp incelenmesi; yapılandırılmış kapsam uyarısı | Bütün ERP şemaları için genel bağlayıcı yok |
| Kural ve ML | Ters ödeme karşı örnekleri; 30 öğrenme/20 kalibrasyon süreciyle gerçek Isolation Forest ve iki hedef skoru | Sentetik işlev kontrolü; gerçek kurum başarı oranı değildir |
| Süreç madenciliği | Aynı akışta ayrı kural, bekleme ve ML bulguları; olağan hedef eşik altında, uzun/tekrarlı hedef üstünde | Gün hassasiyetinde aynı gün sırası ve kısmi belge eşleştirmesi sınırlıdır |
| Kanıt saklama | Kaydet/yeniden aç/rapor; not, yedek ve bozuk yedeğin reddi; eski gerçek RAG/ML kayıtlarının ayrı okuyucuyla tekrarı | Kaynak belgenin fiziksel gerçekliği otomatik kanıtlanmaz |
| RAG | Geçmiş uygun tarihte kaynak; yabancı/bilinmeyen kurum ve tarih dışında çekimserlik; bulguya özel kaynak kapısı | Seçili hüküm korpusu; bütün mevzuat için getirim başarısı ölçülmedi |
| Gerçek LLM | İlk üç kayıt/kütüphane çağrısı; ayrı dalda kaynaklı süreç ve kaynaksız ML için iki ek gerçek yanıt | Mekanik kabul, genel anlam/hukuk doğruluğu değildir |
| Sonuç sınırı | ML bulgusunda boş hukuki bağlantı; kesin hüküm ve görünmez karakter karşı örneklerinin reddi | Metin kalıpları bütün anlamsal hataları kapsamaz |

Kaynaklar ve tam yanıtlar
[`benchmarks/erp_comprehensive_audit_v1/`](benchmarks/erp_comprehensive_audit_v1/README.md)
altındadır. Ana dalın genel koşusunda 3.575 test geçti, biri seçili model
CatBoost içermediği için atlandı. Süreç düzeltmesi bu sırada ayrı dalda
hazırlanıp ayrıca 56 testle doğrulandı ve genel koşunun ardından birleştirildi.
Birleştirilmiş kodda 16 modüldeki 148 testin tamamı geçti; Excel/not/yedek
ve 12 ekranın dört genişlikte kabulü de yeniden geçti. Genel koşu ile son
yamanın doğrulama kapsamları karıştırılmaz.

## Bulguların önceliği

Önce para/ters kayıtların yanlış yorumlanması ve yanlış hüküm bağlantısı
düzeltildi. Sonra model metninin kesin hüküm vermesi ve geçmiş kayıtların
yeni hesaplayıcıya sessizce taşınması engellendi. Tarih gösterimi ve kanıt
dosyalarının Git dışa aktarımındaki bayt bütünlüğü de düzeltildi.
[Ayrıntılı kusur ve test kaydı](ERP_COMPREHENSIVE_AUDIT_2026-11-13.md)
her değişikliği kendi kanıtıyla eşler.

Tamamlanan teknik kontroller; bağımsız kurum etiketi, uzman hukuk
değerlendirmesi veya bütün hüküm koşullarına sadakat ölçümü yerine
geçmez. Gerçek süreç yanıtında kişi/komisyon alternatifinin daraltıldığı
ifade ayrıca inceleme konusu olarak saklandı. 2–13 Kasım resmî yayın
zinciri erişim boşluğu yüzünden kaynak tarih aralığı genişletilmedi.
