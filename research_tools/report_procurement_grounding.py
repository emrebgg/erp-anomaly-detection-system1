"""Derived study figure and reading appendix; no generation or retuning."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from procurement_grounding.core import reference_selection, render
from procurement_grounding.study import verify
from procurement_llm_study.core import ROOT, canonical, file_sha, read, write


def main():
    folder = ROOT / 'docs/benchmarks/procurement_grounding_v1'
    proof = verify(folder)
    r = read(folder / 'report.json')
    p = read(folder / 'plan.json')
    a = r['arms']
    figures = ROOT / 'docs/figures/procurement_grounding_v1'
    figures.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 10, 'svg.fonttype': 'none'})
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.7), layout='constrained')
    bars = axes[0].bar(['Mevcut paket', 'Ölçü ve belge ekli'], [a['schema_base']['contract_pass_unique'], a['schema_typed']['contract_pass_unique']], color=['#738495', '#087E7D'], width=.52)
    axes[0].bar_label(bars, labels=['43/46', '37/46'], padding=4)
    axes[0].set(ylim=(0, 52), ylabel='Sözleşmeden geçen benzersiz yanıt', title='Aynı serbest metin görevi')
    bars = axes[1].bar(['Mevcut', 'Zenginleştirilmiş', 'Sunum seçimi*'], [a[x]['unique_requests'] for x in ('schema_base', 'schema_typed', 'bounded')], color=['#738495', '#087E7D', '#C2A463'], width=.52)
    axes[1].bar_label(bars, padding=4)
    axes[1].axhline(50, color='#4B5E6C', linestyle='--', linewidth=.8)
    axes[1].set(ylim=(0, 57), ylabel='Aynı istekler birleştirildikten sonra çağrı', title='Her kolda 50 aktif vaka')
    for ax in axes:
        ax.spines[['top', 'right']].set_visible(False)
        ax.tick_params(axis='x', labelsize=9)
    fig.suptitle('Yeni 60 sentetik vaka | Ek olgu alanları sözleşme geçişini iyileştirmedi', fontsize=12)
    fig.supxlabel('* Sunum seçimi farklı görevdir. Genel anlam/hukuk doğruluğu ölçülmedi.', fontsize=9)
    for ext in ('png', 'svg'):
        fig.savefig(figures / ('typed_evidence_comparison.'+ext), dpi=300, bbox_inches='tight')
    plt.close(fig)
    text = f'''# Tipli kanıt ve sınırlandırılmış açıklama: sonuçlar

2 Kasım 2026. Sürüm `procurement_grounding_v1`. [Önceden yazılan plan](PROCUREMENT_GROUNDING_PLAN.md). Bütün ham cevaplar puanlamadan önce kilitlendi; sonuçlar görüldükten sonra bu sürümün istemi, verisi ve ölçüleri değiştirilmedi.

## Birincil sonuç: ek alanlar bu denetimi iyileştirmedi

Aynı talimat, aynı çıktı şeması ve aynı doğrulayıcıyla mevcut olgu paketi **43/46**, ölçü türü ve belge durumları eklenen paket **37/46** benzersiz yanıtta metin sözleşmesinden geçti. Eşleşmiş fark **−13,04 yüzde puan**. 35 çiftte ikisi geçti, 1 çiftte ikisi kaldı, yalnız mevcut paketin geçtiği 8, yalnız zenginleştirilmiş paketin geçtiği 2 çift var. Bütün başarısızlıklar paydada kaldı. Bu, daha fazla bilginin anlam doğruluğunu düşürdüğünü göstermez; ölçü yalnız mevcut metin sözleşmesidir.

İki kolda da tam bulgu kapsaması ve kimlik atfı 46/46. Retler mevcut yasak sözcük/atıf filtresinden geldi: 3 ve 9. Sonuç sonrası tanısal okumada, mevcut paketteki retlerin 2'sinde ve zenginleştirilmişte 4'ünde “kesin” kökü görüldü. “Kesin ödenen birikimli miktar” olgu adının tekrarı veya “kesin olarak doğrulanamaz” gibi temkinli ifadeler de filtreyle çakışabiliyor. Bu sözcük sayımı bağımsız anlamsal hata sınıflaması değildir; retleri sonradan başarıya çevirmedik.

## Örnek, istek ve tekrar kullanımı

60 farklı yeni sentetik girdi, 12 koşul, 10 ilişkili temel işlem grubu. Geliştirme denetimleri ayrı altıncı sayısal/tarih ayarındaydı. Etiketler geliştiricinin kurulum beklentisidir; bağımsız dış/uzman etiketi değildir. 50 aktif vaka ve 10 bulgusuz vaka/kol var. Bulgusuz vakalar çağrılmadı ve model başarısı yapılmadı.

150 aktif vaka-kol fırsatı **126 benzersiz gerçek POST** olarak yürütüldü. Aynı kol içinde aynı istek gövdesi 24 kez tekrar kullanıldı; bunlar yeni üretim veya bağımsız gözlem sayılmadı. Kollar arasında cevap paylaşılmadı. Mevcut ve zenginleştirilmiş kolda 46'şar, sunum seçiminde 34 benzersiz istek var. Sunum paketinde ifade seçimi için gerekmeyen tarihli kaynak metinleri ve denetim özetleri modele gönderilmediğinden daha çok vaka aynı isteğe dönüşebildi; bu farklı görevin bilgi gereksinimidir.

| Görev | Benzersiz çağrı | Kendi sözleşmesini geçen | Vaka ağırlıklı geçen | Tekrar kullanım |
|---|---:|---:|---:|---:|
| Mevcut paket / serbest metin | 46 | 43/46 | 47/50 | 4 |
| Zenginleştirilmiş / serbest metin | 46 | 37/46 | 41/50 | 4 |
| Atom ve sunum seçimi / farklı görev | 34 | 34/34 | 50/50 | 16 |

Son satır daha dar bir görevdir. Bu üç oran ortak anlam doğruluğu, hukuki doğruluk veya insan yararlılığı sıralaması değildir. İlişkili sentetik arketipler ve az temel grup nedeniyle genel güven aralığı/p-değeri verilmedi.

![Deney ve istek birleştirme](figures/procurement_grounding_v1/typed_evidence_comparison.png)

## Yeni uygulama neyi koruyor?

Tipli paket karşılaştırmanın iki tarafını, ölçü türünü, aynı birimi, birim fiyat için para/ürün birimi ve vergi temelini, onay/araştırma referanslarının ayrı durumlarını açık taşıyor. Miktar ve tutar birbirine çevrilmiyor. Referansın aktarımda olmaması fiziksel belgenin bulunmadığı şeklinde yazılmıyor. Aynı gündeki onay/araştırma kaydı için gün içi sıra belirlenmiş sayılmıyor. Tarih/kapsam filtresinin izin vermediği kaynak eklenmiyor.

`bounded` kolundaki model yeni cümle üretemiyor. Yalnız hesaplanan atom kimlikleri, iki sunum biçimi ve izinli inceleme sorusu seçiyor; metni uygulama oluşturuyor. Serbest ek metin, başka bulgunun atomu, yinelenen/eksik/bilinmeyen bulgu, izin dışı biçim ve takip sorusu reddediliyor. Bunlar sonlu içerik kısıtlarıdır; doğru hukuk öğrenildiği anlamına gelmez.

**Model olmadan da aynı içerik sınırı korunuyor.** Deterministik referans 75 açıklama üretiyor: 60'ında tanımlı tip/belge ilişkisi var; 15'inde uyuşmayan birim nedeniyle ilk hesaplanan kanıt eksikliği gözlemi aktarılıyor (`typed_supported=false`). Bu 15 açıklama normal kararına çevrilmedi. LLM'nin sunum seçiminin okunabilirliğe ek yararı ölçülmedi.

## Sözcük taraması: hata oranı değil

Tüm ayrıştırılan benzersiz serbest metin iddialarında miktar/para sözcük örüntüsü iki kolda da **12/25** bayrak üretti. Mevcut bir belge referansını eksiklik ifadesi yakınında anma taraması mevcut pakette **7/10**, zenginleştirilmişte **5/10** bayrak üretti. Bu sayılar anlam doğruluğunda iyileşme veya hata yüzdesi değildir; taramanın yanlış alarm ve kapsaması bilinmiyor. Kabul edilen çıktı alt kümesinin paydası değiştiğinden yalnız geçen metinlerdeki sayılarla karşılaştırma yapılmamalı.

Sınırlandırılmış oluşturucu ve model çağrılmayan referans bu iki örüntüyü üretmiyor. Bu özellik izinli ifade kümesinin tasarımından gelir; serbest modelin anlamsal başarısı diye raporlanmaz.

## Maliyet ve sınırlamalar

| Kol | Girdi tokeni | Çıktı tokeni | Ortanca / en uzun süre (sn) |
|---|---:|---:|---:|
| Mevcut | 83.457 | 4.822 | 2,02515 / 24,6958 |
| Zenginleştirilmiş | 93.483 | 4.452 | 1,87775 / 5,1302 |
| Sunum seçimi | 13.569 | 1.505 | 1,1412 / 2,1268 |

Tek cihaz, yükleme/önbellek etkileri ve görevlerin farklılığı nedeniyle genel hız üstünlüğü iddia edilmez. Model dosyası ve seçenekleri önceki deneyle aynı: `{p['model']}`, sıcaklık sıfır, tohum 2209, bağlam 8192, çıktı 1800. Otomatik tekrar veya alternatif model kullanılmadı; bağlantı hatası oluşmadı.

60 kontrol sorusu ve 60 önceden kurulan tip/belge beklentisi eşleşti. Bu geliştirici denetimidir. Gerçek kurum başarısı, bağımsız uzman görüşü, bütün metnin anlam doğruluğu ve insan okunabilirliği **ölçülmedi**. 5018 m.33'ün açık değişiklik zinciri bu deneyle çözülmedi. Önceki model deneyinin olumsuz sonucu ve V2'nin 36 muhafazakâr uyuşmazlığı korunur.

## Kullanım ve kanıt

[Satın alma incelemesinde](http://127.0.0.1:8775/satin-alma-inceleme) sonuçlardan sonra “Kanıta bağlı açıklama” panelini açın. Varsayılan açıklama model çağırmaz. İstenirse yerel model yalnız sunumu seçer. Dosya değişmişse eski incelemeye ait cevap reddedilir. [Proje özeti](http://127.0.0.1:8775/proje-ozeti) doğrulanmış deney sonucunu gösterir; açılışta üretim başlatmaz.

Kilitli veri ve ham cevaplar `docs/benchmarks/procurement_grounding_v1/`, okunabilir ek `output/meeting/grounding-claim-audit.md`. API ayrıca yayın dosyasını sabit içerik özetiyle denetler. Doğrulama yeni model çağrısı yapmaz:

```powershell
.venv/Scripts/python.exe -m procurement_grounding.study verify --folder docs/benchmarks/procurement_grounding_v1
```

Rapor SHA-256: `{proof['report_sha256']}`. Literatür ve yöntemin farkları [ön planda](PROCUREMENT_GROUNDING_PLAN.md) açıklanır. Yeni sonuç, eski 48 vakalık deneyle doğrudan yüzde karşılaştırmasına çevrilmez.
'''
    (ROOT / 'docs/PROCUREMENT_GROUNDING_RESULTS.md').write_text(text, encoding='utf-8', newline='\n')
    packets = {x['id']: x for x in read(folder / 'packets.json')}
    assignments = read(folder / 'assignments.json')
    audit = ['# Tipli açıklama - bütün vakalar için okuma eki', '', 'Uzman veya tam anlam doğruluğu puanı değildir.', '']
    for identity, packet in packets.items():
        audit += [f'## {identity}', '', 'Model çağrılmayan referans:', '']
        audit += [c['statement'] for c in render(reference_selection(packet['typed']), packet['typed'])]
        for arm in ('schema_base', 'schema_typed', 'bounded'):
            rid = assignments[identity].get(arm)
            audit += ['', f'### {arm} / {rid or "bulgu yok, çağrı yok"}', '']
            if rid:
                record = read(folder / 'responses' / (rid+'.json'))
                raw = (record['response'] or {}).get('message', {}).get('content', '')
                audit += ['```json', raw, '```', '']
    target = ROOT / 'output/meeting/grounding-claim-audit.md'
    target.write_text('\n'.join(audit), encoding='utf-8', newline='\n')
    write(ROOT / 'output/tests/procurement-grounding-delivery.json', {**proof,
        'figures': {f.name: file_sha(f) for f in figures.iterdir()}, 'actual_experiment_calls': 126,
        'separate_ui_model_calls': 1, 'expert_validated': False, 'semantic_accuracy': None})
    print(canonical({'report_verified': True, 'figure': str(figures / 'typed_evidence_comparison.png')}))


if __name__ == '__main__': main()
