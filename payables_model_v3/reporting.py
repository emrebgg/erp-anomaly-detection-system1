"""Readable results, fixed descriptive strata and standalone scientific figures."""
from pathlib import Path
import numpy as np
import pandas as pd

from finrca_benchmark.core import read, sha, write_once
from payables_model import metrics as decisions
from . import core, pipeline

NAMES = {'base_catboost': 'Temel kaynak CatBoost', 'base_hgb': 'Temel kaynak HGB',
    'rhythm_catboost': 'Geçmiş ritmi eklenen CatBoost', 'rhythm_hgb': 'Geçmiş ritmi eklenen HGB',
    'v1_hgb_fixed': 'Güçlü V1 HGB · orijinal eşik', 'v2_catboost_fixed': 'V2 CatBoost · orijinal eşik',
    'retained_v2': 'Korunan V2 finans modeli'}


def pct(v):
    return 'Ölçülmedi' if v is None else f'%{v * 100:.2f}'.replace('.', ',')


def points(v):
    return f'{100 * v:+.2f}'.replace('.', ',')


def diagnostics(root, report):
    out = root / 'outputs' / core.VERSION
    lock = read(out / 'prediction_lock.json')
    pipeline.v1.check_files(out, lock['artifacts'])
    frozen = read(out / 'freeze.json')
    frames = []
    profiles = [report['selected_profile'], 'v2_catboost_fixed', 'v1_hgb_fixed']
    for kind, seed in core.cohorts('test'):
        if kind != 'synb2b':
            continue
        folder = out / 'worlds' / f'{kind}_{seed}'
        p = pd.read_parquet(folder / 'predictions.parquet')
        x = pd.read_parquet(out / 'matrices' / f'{kind}_{seed}' / 'features.parquet')
        y, _ = pipeline.v1.target_labels(folder, p.index, kind)
        data = {'actual': y, 'known': x.context__pair_same_context_7d_known.to_numpy() > 0,
                'age': x.context__pair_same_context_7d_age_days.to_numpy()}
        for profile in profiles:
            name = profile + '_11'
            d = decisions.decode(p[[name + '__' + c for c in pipeline.CLASSES]].to_numpy(float), np.repeat(kind, len(p)), frozen['fits'][name]['threshold'])
            data[profile] = d['decision']
        frames.append(pd.DataFrame(data))
    f = pd.concat(frames, ignore_index=True)
    groups = [('Aday gözlenmiyor', ~f.known), ('0–1 gün', f.known & f.age.le(1)),
              ('1–3 gün', f.known & f.age.gt(1) & f.age.le(3)), ('3–7 gün', f.known & f.age.gt(3))]
    covered = np.zeros(len(f), int)
    rows = []
    for label, mask in groups:
        covered += mask.to_numpy(int)
        part = f.loc[mask]
        repeat = part.actual.eq(1)
        row = {'group': label, 'records': len(part), 'repeat_positives': int(repeat.sum()), 'methods': {}}
        for profile in profiles:
            d = part[profile]
            exact = int((repeat & d.eq(1)).sum())
            other = int((repeat & d.between(2, 4)).sum())
            missed = int((repeat & ~d.between(1, 4)).sum())
            if exact + other + missed != int(repeat.sum()):
                raise ValueError('Error strata positive counts differ')
            row['methods'][profile] = {'correct_repeat': exact, 'wrong_target_type': other, 'missed': missed,
                'normal_repeat_alarms': int((part.actual.eq(0) & d.eq(1)).sum()),
                'outside_repeat_alarms': int((part.actual.eq(5) & d.eq(1)).sum())}
        rows.append(row)
    if not np.all(covered == 1):
        raise ValueError('Fixed age strata must partition every row')
    result = {'version': core.VERSION, 'display_seed': 11, 'records': len(f),
        'prediction_lock_sha256': report['prediction_lock_sha256'], 'analysis': 'descriptive_post_evaluation_fixed_age_bins', 'rows': rows}
    path = root / 'docs/benchmarks/payables_model_v3/diagnostics.json'
    write_once(path, result)
    return result


def figures(root, r):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False,
                         'axes.spines.right': False, 'axes.grid': True, 'axes.axisbelow': True, 'grid.alpha': .18, 'svg.fonttype': 'none'})
    destination = root / 'docs/figures' / core.VERSION
    destination.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.7), sharey=True)
    for ax, learner in zip(axes, ['catboost', 'hgb']):
        for j, (view, label, color) in enumerate([('base', 'Mevcut 248 girdi', '#a8afb9'), ('rhythm', 'Ek geçmiş grubu · 264 girdi', '#156078')]):
            profile = view + '_' + learner
            means, low, high = [], [], []
            for field in ['target_precision', 'target_recall', 'repeat_recall', 'repeat_ap']:
                values = [float(np.mean([pipeline.field(w['methods'][f'{profile}_{s}'], field) for s in core.SEEDS])) for w in r['worlds'] if w['kind'] == 'synb2b']
                middle = float(np.mean(values))
                means.append(100 * middle)
                low.append(100 * (middle - min(values)))
                high.append(100 * (max(values) - middle))
            positions = np.arange(4) + (j - .5) * .34
            bars = ax.bar(positions, means, .34, color=color, label=label, yerr=[low, high], capsize=3, zorder=3)
            for bar, value in zip(bars, means):
                ax.text(bar.get_x() + bar.get_width() / 2, value + 2.2, f'{value:.1f}', ha='center', fontsize=9)
        ax.set_title(learner.upper() if learner == 'hgb' else 'CatBoost', loc='left', fontweight='bold')
        ax.set_xticks(range(4), ['Hedef\nprecision', 'Hedef\nrecall', 'Tekrar\ntür recall', 'Tekrar\nAP'])
        ax.set_ylim(0, 111)
    axes[0].set_ylabel('Yüzde')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper left', bbox_to_anchor=(.065, .89), ncol=2, frameon=False)
    fig.suptitle('System 1 V3 · aynı ayarlı modellerde geçmiş özelliklerinin katkısı', x=.07, ha='left', fontweight='bold', fontsize=14)
    fig.text(.07, .025, 'SynB2B: 5 yeni test ağı × 3 eğitim tohumu. Hata çizgileri: 5 ağ ortalamasının gözlenen aralığı; güven aralığı değildir.\nEşikler ayrı kalibrasyonda aynı %92 precision kuralıyla seçildi. Sonuçlar sentetik üreticiye koşulludur.', fontsize=9, color='#455260')
    fig.tight_layout(rect=[0, .14, 1, .80])
    for suffix in ['png', 'svg']:
        fig.savefig(destination / f'feature_ablation.{suffix}', dpi=220)
    plt.close(fig)
    return [destination / f'feature_ablation.{s}' for s in ['png', 'svg']]


def generate(root):
    root = Path(root).resolve()
    r = pipeline.verify(root)
    selected = r['selected_profile']
    d = diagnostics(root, r)
    paths = figures(root, r)
    lines = ['# System 1 V3 · geçmiş işlem ritmi deneyi', '',
        f"24 Ekim 2026. Geliştirmede seçilen profil: **{NAMES[selected]}**. Aynı 360.000 SynB2B eğitim kaydıyla altı yeni model eğitildi; 12 farklı eski model yeniden kullanıldı. Üç ayrı yeni kalibrasyon ağı ve iki kaynakta **511.250 benzersiz yeni test kaydı** kullanıldı. Üç eğitim tohumu kayıt sayısını üçe katlamaz.", '',
        '**Önceden tanımlanan toplam kabul koşulları ' + ('karşılandı.' if r['acceptance_met'] else 'birlikte karşılanmadı.') + '** Otomatik üretim terfisi yapılmadı. System 2/LLM ve mevzuat gerekçelendirmesi sonraki aşamadır. Mobil çalışma yapılmadı.', '',
        '## Kontrollü özellik karşılaştırması', '',
        'Aynı kayıtlar, sıra, kohort ağırlıkları, model ayarları ve eğitim tohumları korundu. Temel modeller V2 kaynak CatBoost/HGB ağırlıklarından aynen kullanıldı. Ek 16 sayısal alan; geçmiş aralıkların düzenliliği, tutar adımları, ikinci adayla fark ve en yakın adayın daha önce gözlenmiş bağlamını temsil eder. Tek grubun toplam katkısı ölçülür; hangi tek sütunun nedensel katkı sağladığı çıkarılamaz.', '',
        'Yeni SynB2B özellikleri yalnız kesin önceki zamanları görür; aynı zaman kayıtları birbirini görmez. Ham kimlikler, yayıncı cevapları ve üretici günlükleri özellik değildir. Eski tarihli sonradan gelen kayıtlar için yeniden hesaplama gerekir. Gerçek zamanlı sisteme uygulama veya geliş sırası doğrulaması yapılmadı.', '',
        'Dört profil arasında seçim, artık bilinen üç V2 kalibrasyon ağında tekrar AP üzerinden yapıldı. Ardından üç ayrı yeni kalibrasyon ağı üretildi. Temel ve ek gruplu kollar her ağda precision≥%92 ve en az10TP koşuluyla aynı eşik kuralına tabi tutuldu. Bu olasılık kalibrasyonu değildir. Orijinal eşiği korunmuş V2 ve güçlü V1 HGB ayrıca verilir; bu eski modellerin çalışma noktaları farklıdır.', '',
        '[Önceden yazılan plan](PAYABLES_MODEL_V3_PLAN.md) · [makine planı](benchmarks/payables_model_v3/plan.json) · [seçim](benchmarks/payables_model_v3/selection.json) · [model/eşik dondurma](benchmarks/payables_model_v3/freeze.json) · [bütün tahminleri kilitleme](benchmarks/payables_model_v3/prediction_lock.json) · [tam sonuçlar](benchmarks/payables_model_v3/report.json).', '',
        '## Yeni testlerde SynB2B', '',
        'Beş test ağı × üç eğitim tohumu ortalamalarıdır. Hedef precision normal ve kapsam dışı hedef alarmlarını birlikte sayar. Doğru türle tekrar recall yalnız alarm değil, doğru hata ailesi tahmini gerektirir.', '',
        '| Yöntem | Hedef precision | Hedef recall | Hedef AP | Tekrar tür recall | Tekrar AP | 1.000 normalde yanlış alarm |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for profile in [*core.PROFILES, 'v2_catboost_fixed', 'v1_hgb_fixed']:
        m = r['profiles'][profile]
        vals = [m['target_precision'], m['target_recall'], m['average_precision'], m['families'][0]['typed_recall'], m['families'][0]['average_precision']]
        lines.append('| ' + NAMES[profile] + (' **(seçilen)**' if profile == selected else '') + ' | ' + ' | '.join(pct(v) for v in vals) + f" | {m['normal_alarms_per_1000']:.3f} |")
    lines += ['', '## Ek özellik grubunun eşleşmiş farkları', '',
        'Fark ek özellikli model eksi aynı ayarlı temel modeldir. Önce üç eğitim tohumu her ağda ortalanır, ardından beş ağ 10.000 kez eşleşmiş bootstrap ile örneklenir. %95 aralıklar sabit sentetik üreticiye koşulludur; gerçek şirket belirsizliği değildir. Çoklu karşılaştırma düzeltmesi uygulanmadı; bunlar önceden belirlenen iki öğreniciye ait tahmini farklardır, bağımsız doğrulama sayılmaz.', '',
        '| Öğrenici | Ölçüm | Fark (puan) | %95 aralık (puan) |', '|---|---|---:|---|']
    for learner, values in r['feature_ablations'].items():
        for name, label in [('repeat_ap', 'Tekrar AP'), ('repeat_recall', 'Tekrar tür recall'), ('target_recall', 'Hedef recall'), ('average_precision', 'Hedef AP')]:
            v = values[name]
            lines.append(f"| {learner} | {label} | {points(v['mean'])} | [{points(v['low'])}; {points(v['high'])}] |")
    for learner, supported in r['feature_block_supported'].items():
        lines += ['', f"**{learner}:** Tekrar AP için önceden belirlenen pozitif alt sınır koşulu " + ('sağlandı.' if supported else 'sağlanmadı.')]
    v = r['paired_vs_strong_v1_hgb']['repeat_recall']
    lines += ['', f"Seçilen profil − güçlü sabit V1 HGB doğru türle tekrar recall farkı **{points(v['mean'])} puan**, %95 aralık **[{points(v['low'])}; {points(v['high'])}]**. Eski HGB ortak kaynak eğitimi ve farklı kapasite/özellik sayısıyla güçlü bir referanstır; saf özellik katkısı bu farktan çıkarılamaz.", '',
        '## Korunan FinRCA modeli', '',
        'FinRCA modeli, ağırlıkları ve eşiği V2 ile bire bir aynıdır. Bu kaynakta yeni özellik veya eğitim yoktur. Yeni beş test dünyasında yeniden ölçülür; V2 raporundaki sayısal farklar yeni test örneklerinden kaynaklanabilir. Başlangıç kaydı verilmiş geriye dönük vaka görevidir, bütün şirket defterinde keşif değildir.', '',
        '| Hedef precision | Hedef recall | Hedef AP | 1.000 normalde yanlış alarm |', '|---:|---:|---:|---:|']
    fin = r['profiles']['retained_v2']
    lines += [f"| {pct(fin['target_precision'])} | {pct(fin['target_recall'])} | {pct(fin['average_precision'])} | {fin['normal_alarms_per_1000']:.3f} |", '',
        '## Önceden belirlenen hata katmanları', '',
        'Yalnız gösterim eğitim tohumu11, beş SynB2B test ağı, 500.000 işlem ve 1.500 tekrar hedefidir. Üç tohum ortalaması değildir. Aday aynı alıcı/satıcı/banka/vadede geçmiş yedi günde tutarca en yakın kayıttır. Katmanlar test öncesinde planlandı; sonuçlar modele/eşiğe geri beslenmedi. Bu tablo nedensel bir açıklama değildir.', '',
        '| Aday yaşı | Tekrar hedefi | Seçilen doğru tür | V2 doğru tür | Güçlü V1 HGB doğru tür | Seçilen kaçırılan | Normalde tekrar alarmı |', '|---|---:|---:|---:|---:|---:|---:|']
    for row in d['rows']:
        current = row['methods'][selected]
        lines.append(f"| {row['group']} | {row['repeat_positives']} | {current['correct_repeat']} | {row['methods']['v2_catboost_fixed']['correct_repeat']} | {row['methods']['v1_hgb_fixed']['correct_repeat']} | {current['missed']} | {current['normal_repeat_alarms']} |")
    lines += ['', '[Hata katmanları ve bütün sayımlar](benchmarks/payables_model_v3/diagnostics.json). Normal tekrar alarmı yalnız tekrar tahminidir; yukarıdaki toplam yanlış alarm bütün hedef ailelerini kapsar.', '',
        '## Kapsam ve tezde kullanılabilecek sonuç', '',
        'Kabul için ek gruplu model seçilmesi, iki kaynakta hedef P/R≥%90, SynB2B doğru türle tekrar recall≥%80, aynı ayarlı temel modele göre tekrar AP alt sınırının pozitif ve hedef AP farkının negatif olmaması, güçlü eski HGB karşısında tekrar tür recall farkının alt sınırının pozitif olması birlikte aranır. Hiçbir koşul testten sonra değiştirilmedi.', '',
        'Katkı, belirli bir muhasebe/finans sürecinde geçmiş bağlamı, kaynak farkları, hata ailesi ve yanlış alarm yükünü birlikte değerlendiren tekrar üretilebilir deneydir. Hazır öğreniciler kullanılır. Gerçek veri/uzman erişimi bu sentetik araştırmanın önkoşulu değildir; sonuçlar gerçek hile, gerçek işletme genellemesi, uzman veya hukuki doğrulama olarak sunulmaz. Gerçek şirkete ilişkin iddialar ileride ayrı doğrulama gerektirir.', '',
        'System 2 paketi model hipotezi, operasyonel kayıtlar ve sayısal katkılardan oluşur; yayıncı cevapları/gizli nedenler aktarılmaz. CatBoost için TreeSHAP, HGB için medyan referanslı ve özellik sırasına bağlı yol katkıları kullanılır. Yol katkıları SHAP değildir; iki yöntem de ham sınıf skorları farkını açıklar, neden veya hukuki doğruluk sağlamaz. Sınırlı kaynak kaydı getirme, 90 günlük bütün girdileri tamamlamayabilir; kanıtın eksiksizliği doğrulanmadı.', '',
        '![Aynı ayarlı özellik karşılaştırması](figures/payables_model_v3/feature_ablation.png)', '',
        '[Şekil SVG](figures/payables_model_v3/feature_ablation.svg) · [Deney omurgası](TEZ_DENEY_OMURGASI.md) · [System 1–2 sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md).', '',
        'Yeniden doğrulama: `.venv/Scripts/python.exe -m payables_model_v3.pipeline verify`. Kayıtlı sonuçların üzerine yazılmaz. Yeni deney sırası: `prepare → training → train (üç worker-seed) → select → calibration → materialize calibration → calibrate → test → materialize test → predict → evaluate → reporting`.']
    doc = root / 'docs/PAYABLES_MODEL_V3.md'
    doc.write_text('\n'.join(lines) + '\n', encoding='utf8')
    paths += [doc, root / 'docs/benchmarks/payables_model_v3/diagnostics.json']
    write_once(root / 'docs/benchmarks/payables_model_v3/supplementary.json', {
        'report_sha256': sha(root / 'docs/benchmarks/payables_model_v3/report.json'),
        'analysis_code_sha256': sha(root / 'payables_model_v3/reporting.py'),
        'files_sha256': {p.relative_to(root).as_posix(): sha(p) for p in paths},
        'no_model_or_threshold_change': True})
    print('Published readable V3 results, fixed strata and figure', flush=True)


if __name__ == '__main__':
    generate(Path.cwd())
