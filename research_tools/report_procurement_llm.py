"""Derived tables, figure and reading appendix; never regenerates completions."""
from pathlib import Path
import shutil

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from procurement_llm_study.core import ROOT, canonical, file_sha, read, write
from procurement_llm_study.pipeline import DEFAULT, verify


def pct(value):
    return f'{value*100:.2f}'.replace('.', ',')


def main():
    proof = verify()
    report = read(DEFAULT / 'report.json')
    plan = read(DEFAULT / 'plan.json')
    packets = {p['id']: p for p in read(DEFAULT / 'payloads.json')}
    items = {p['id']: p for p in read(DEFAULT / 'inputs.json')}
    figures = ROOT / 'docs/figures/procurement_llm_v1'
    figures.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Arial', 'font.size': 10, 'svg.fonttype': 'none'})
    fig, ax = plt.subplots(figsize=(9, 4.8), layout='constrained')
    metrics = ('parse_ok', 'coverage_ok', 'citations_ok', 'contract_ok')
    names = ('Katı ayrıştırma', 'Tam bulgu kapsamı', 'Tam kimlik atfı', 'Metin sözleşmesi')
    for offset, arm, title, color in [(-.18, 'json', 'JSON biçimi', '#738495'), (.18, 'schema', 'Kesin kimlik şeması', '#087E7D')]:
        values = [report['arms'][arm][m] for m in metrics]
        bars = ax.bar([i+offset for i in range(4)], values, width=.34, color=color, label=title)
        ax.bar_label(bars, labels=[f'{v}/36' for v in values], padding=4)
    ax.set(xticks=range(4), xticklabels=names, ylim=(0, 41), ylabel='Geçen vaka sayısı',
           title='Aynı kanıt paketinde çıktı kısıtlaması | Yerel Qwen | 36 çağrı/kol')
    ax.set_title(ax.get_title(), pad=36)
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.005), ncol=2, frameon=False, fontsize=9)
    ax.spines[['top', 'right']].set_visible(False)
    ax.text(0, -.19, '48 sentetik vaka; bulgusuz 12 vaka/kol paydadan ayrı. Hukuki/anlamsal doğruluk ölçülmedi.',
            transform=ax.transAxes, fontsize=9)
    for ext in ('png', 'svg'):
        fig.savefig(figures / f'contract_comparison.{ext}', dpi=300, bbox_inches='tight')
    plt.close(fig)
    table = ['| Kol | Aktif vaka | Katı ayrıştırma | Tam kapsam / atıf | Sözleşme geçişi | Geri dönüş |',
             '|---|---:|---:|---:|---:|---:|']
    for arm, title in [('template', 'Şablon referansı'), ('json', 'JSON biçimli LLM'), ('schema', 'Şema kısıtlı LLM')]:
        a = report['arms'][arm]
        contract = 'Uygulanmaz¹' if arm == 'template' else f"{a['contract_ok']}/36 (%{pct(a['contract_pass_proportion'])})"
        table.append(f"| {title} | 36 | {a['parse_ok']}/36 | {a['citations_ok']}/36 | {contract} | {a['fallback_cases']} |")
    difference = report['primary_paired']
    lo, hi = difference['cluster_interval_95']
    text = f'''# Eşleşmiş LLM açıklama deneyi: sonuçlar

2 Kasım 2026. `procurement_llm_v1`. Bütün ham cevaplar puanlama başlamadan kilitlendi. Sonraki tablolar kayıtlı cevaplardan üretildi; yeniden çağrı veya çıktı onarımı yapılmadı. [Önceden yazılan plan](PROCUREMENT_LLM_PLAN.md), [uzman erişimi olmadan tez kapsamı](THESIS_NO_EXPERT_ROUTE.md).

## Ana bulgu

Aynı talimat ve olgu paketinde şema kullanılması mevcut mekanik sözleşme geçişini **28/36'dan 34/36'ya** çıkardı. Tam kimlik atfı **29/36'dan 36/36'ya** çıktı. Bununla birlikte geçen çıktılarda miktar/tutar ve eksik belge anlatımı sorunları görüldü. Bu deneyin sonucu **hukuki doğruluk veya tam anlam desteği yüzdesi değildir**.

## Örnek ve paydalar

48 farklı sentetik girdi, 32 aile/ayar grubu ve **34 farklı olgu paketi** var. Bunlar önceki geliştirmede görülen arketiplerden seçildi; bağımsız kör test değil. Her kolda 36 aktif ve 12 bulgusuz vaka var. Bulgusuz vakalar modele gönderilmedi ve model başarısı sayılmadı. Toplam **72 gerçek yerel POST**, 144 kol/vaka kaydı var; şablon için model çağrılmadı. Bağlantı/üretim zaman aşımı yoktu. Gruplar içinde de benzer ve bazı gruplar arasında aynı olgu paketleri bulunuyor; örnek sayısı bağımsız durum sayısı diye yorumlanmıyor.

{chr(10).join(table)}

¹ Şablon gözlemleri hesaplanan rakamları içerebilir. Bu referansa LLM'nin rakamsız metin kuralı uygulanmaz. Tablo ortak yapı/kapsama/atıf ölçülerini gösterir; üç kol için ortak anlamsal doğruluk skoru oluşturmaz.

**Eşleşmiş fark:** +{pct(difference['difference'])} yüzde puan. Şemanın tek başına geçtiği {difference['schema_only_pass']}, JSON'un tek başına geçtiği {difference['json_only_pass']}, ikisinin geçtiği {difference['both_pass']}, ikisinin reddedildiği {difference['both_fail']} vaka var. Önceden tanımlı aile/ayar grubu yeniden örneklemesinin betimsel aralığı +{pct(lo)} ile +{pct(hi)} puan; 36 vaka / {difference['groups']} aktif gruba koşulludur. Aynı arketipler, tekrarlanan olgu paketleri, tek model ve tek üretim tohumu nedeniyle nüfus üstünlüğü veya genel istatistiksel doğrulama iddiası kurulmaz.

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

Rapor SHA-256: `{proof['report_sha256']}`. Model: `{plan['model']}`, dosya özeti `{plan['model_digest']}`. Ollama: `{plan['provider_version']}`.

Bağımsız uzman, gerçek kurum başarısı, bütün metnin anlam doğruluğu ve okunabilirlik puanı **ölçülmedi**. 5018 m.33'ün açık güncelleme zinciri bu deneyle çözülmedi. Kaynak ve atıf ölçümleri, [ALCE'nin ayrı doğruluk/atıf boyutları](https://aclanthology.org/2023.emnlp-main.398/) yaklaşımıyla kavramsal olarak ilişkilidir; ALCE metriklerini uyguladığımız iddia edilmez. Üretim mekanizması [Ollama resmî şema belgeleri](https://docs.ollama.com/capabilities/structured-outputs) ile kontrol edildi.
'''
    (ROOT / 'docs/PROCUREMENT_LLM_RESULTS.md').write_text(text, encoding='utf-8', newline='\n')
    audit = ['# Ham LLM metinlerini okuma eki', '', 'Bütün aktif ve bulgusuz vakalar korunur. Aşağıdaki notlar uzman puanı değildir.', '']
    for row in report['rows']:
        if row['arm'] == 'template':
            continue
        audit += [f"## {row['id']} / {row['arm']}", '',
                  f"Aile: {items[row['id']]['family']}; çağrısız: {row['no_call']}; sözleşme geçişi: {row['contract_ok']}; ret: {row['error']}", '']
        for f in packets[row['id']]['payload']['findings']:
            audit += [f"Motor gözlemi ({f['id']}): {f['observation']}", '']
        record = read(DEFAULT / 'responses' / f"{row['id']}-{row['arm']}.json")
        raw = (record.get('response') or {}).get('message', {}).get('content')
        audit += ['```json', raw or canonical(record.get('reference', {})), '```', '']
    audit_path = ROOT / 'output/meeting/llm-v1-claim-audit.md'
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text('\n'.join(audit), encoding='utf-8', newline='\n')
    publication = ROOT / 'docs/benchmarks/procurement_llm_v1'
    if not publication.exists():
        shutil.copytree(DEFAULT, publication)
    verify(publication)
    write(ROOT / 'output/tests/procurement-llm-delivery.json', {**proof, 'publication_verified': True,
          'figure_files': {p.name: file_sha(p) for p in figures.iterdir()}})
    print(canonical({'report_verified': True, 'published_files': len(list(publication.rglob('*'))),
                     'figure': str(figures / 'contract_comparison.png')}))


if __name__ == '__main__':
    main()
