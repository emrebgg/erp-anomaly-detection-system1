"""Export a verified, self-contained Turkish ERPsim V6 report."""
from __future__ import annotations

import argparse
import html
import math
from pathlib import Path
from typing import Any

from . import pipeline_grouped_v6


TITLE = "Grup ayrımlı doğrulama · ERPsim V6"
DEFAULT_EXPERIMENT = Path("outputs/erpsim_grouped_v6_complete")
DEFAULT_HTML = Path("outputs/erpsim_grouped_v6_report.html")


def _escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _num(value: Any, digits: int = 2) -> str:
    if value is None or isinstance(value, bool):
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return f"{number:,.{digits}f}" if math.isfinite(number) else "—"


def _pct(value: Any) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return f"{100 * number:.1f}%" if math.isfinite(number) else "—"


def _count(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError, OverflowError):
        return "—"


def _model(value: Any) -> str:
    names = {
        "source_cb_sqrt": "Kaynak özellikleri · CatBoost SqrtBalanced",
        "relation_cb_sqrt": "İlişkisel + kaynak · CatBoost SqrtBalanced",
        "relation_cb_balanced": "İlişkisel + kaynak · CatBoost Balanced",
        "relation_lgb_balanced": "İlişkisel + kaynak · LightGBM Balanced",
    }
    return _escape(names.get(str(value), value if value is not None else "—"))


def _metric_card(label: str, value: Any, note: str = "") -> str:
    return (f'<div class="metric"><span class="metric-label">{_escape(label)}</span>'
            f'<strong>{_escape(value)}</strong><span class="metric-note">{_escape(note)}</span></div>')


def _metrics_table(metrics: dict[str, Any] | None, *, include_ap: bool = False) -> str:
    metrics = metrics if isinstance(metrics, dict) else {}
    rows = [
        ("Doğru alarm (TP)", _count(metrics.get("tp"))),
        ("Yanlış alarm (FP)", _count(metrics.get("fp"))),
        ("Kaçırılan pozitif (FN)", _count(metrics.get("fn"))),
        ("Korunan negatif (TN)", _count(metrics.get("tn"))),
        ("Precision", _pct(metrics.get("precision"))),
        ("Recall", _pct(metrics.get("recall"))),
        ("Pozitif grup yakalama", _pct(metrics.get("positive_group_recall"))),
        ("Negatif alarm oranı", _pct(metrics.get("negative_alert_rate"))),
    ]
    if include_ap:
        rows.append(("Average precision (AP)", _num(metrics.get("average_precision"), 4)))
    body = "".join(f"<tr><th scope=\"row\">{_escape(label)}</th><td>{_escape(value)}</td></tr>"
                   for label, value in rows)
    return f'<table class="metrics"><tbody>{body}</tbody></table>'


def render_html(report: dict[str, Any], experiment_path: str = "outputs/erpsim_grouped_v6") -> str:
    """Render verified report data; all dynamic text is HTML-escaped."""
    nested = report.get("nested") if isinstance(report.get("nested"), dict) else {}
    primary = nested.get("metrics") if isinstance(nested.get("metrics"), dict) else {}
    folds = nested.get("folds") if isinstance(nested.get("folds"), list) else []
    deployment = report.get("deployment_selection") if isinstance(report.get("deployment_selection"), dict) else {}
    deployment_model = deployment.get("selected_model")
    deployment_metrics = (deployment.get("model_metrics", {}).get(deployment_model)
                          if isinstance(deployment.get("model_metrics"), dict) else None)
    thresholds = deployment.get("thresholds") if isinstance(deployment.get("thresholds"), dict) else {}
    grouping = report.get("grouping") if isinstance(report.get("grouping"), dict) else {}
    limitations = report.get("limitations") if isinstance(report.get("limitations"), list) else []
    goal_met = primary.get("both_90_targets_met") is True
    status = "Karşılandı" if goal_met else "Karşılanmadı"
    status_class = "met" if goal_met else "unmet"

    cards = "".join([
        _metric_card("Belgeler", _count(primary.get("records")), "Dış kat kararları, her belge için bir kez"),
        _metric_card("Doğru alarm", _count(primary.get("tp")), "TP"),
        _metric_card("Yanlış alarm", _count(primary.get("fp")), "FP"),
        _metric_card("Kaçırılan pozitif", _count(primary.get("fn")), "FN"),
        _metric_card("Precision", _pct(primary.get("precision"))),
        _metric_card("Recall", _pct(primary.get("recall"))),
        _metric_card("Pozitif grup yakalama", _pct(primary.get("positive_group_recall"))),
    ])

    fold_cards = []
    for fold in folds:
        if not isinstance(fold, dict):
            continue
        outer = fold.get("outer_metrics") if isinstance(fold.get("outer_metrics"), dict) else {}
        selected = fold.get("selected_model")
        threshold = (fold.get("thresholds", {}).get(selected)
                     if isinstance(fold.get("thresholds"), dict) else None)
        split = fold.get("inner_split") if isinstance(fold.get("inner_split"), dict) else {}
        fold_cards.append(
            '<article class="fold-card">'
            f'<div class="fold-head"><span>Kat { _escape(_count(fold.get("fold"))) }</span>'
            f'<span>{_count(outer.get("records"))} dış kat belgesi</span></div>'
            f'<h3>{_model(selected)}</h3>'
            f'<p class="fold-threshold">Eşik <strong>{_escape(_num(threshold, 6))}</strong>'
            f'<span>· İç kat seçimi</span></p>'
            f'{_metrics_table(outer, include_ap=True)}'
            f'<p class="fold-foot">İç eğitim bölümünde {_count(split.get("groups"))} grup vardı; '
            f'dış değerlendirme kararları bu kat için dondurulan model ve eşikle üretildi.</p>'
            '</article>')
    fold_section = "".join(fold_cards) or '<p class="empty">Kat ayrıntısı raporda bulunmuyor.</p>'

    deployment_section = (
        '<div class="deployment-callout"><div><span class="eyebrow">Ayrı seçim aşaması</span>'
        f'<h3>{_model(deployment_model)}</h3>'
        f'<p>Bu model ve eşik, tüm geliştirme OOF skorları arasından seçildi. '
        'Bu ölçüm seçimde kullanıldığı için iyimser olabilir; nested dış kat sonucunun yerine geçmez. '
        'Tüm geliştirme verisiyle yeniden eğitilen son modelin bağımsız ölçümü değildir.</p></div>'
        f'<div class="deploy-threshold"><span>Seçim eşiği</span><strong>{_escape(_num(thresholds.get(deployment_model), 6))}</strong></div></div>'
        f'<div class="deployment-metrics">{_metrics_table(deployment_metrics, include_ap=True)}</div>'
    )

    fold_summary = grouping.get("folds") if isinstance(grouping.get("folds"), dict) else {}
    fold_counts = []
    for fold_id, detail in sorted(fold_summary.items(), key=lambda item: str(item[0])):
        if not isinstance(detail, dict):
            continue
        fold_counts.append(
            f'<tr><th scope="row">Kat {_escape(fold_id)}</th>'
            f'<td>{_count(detail.get("documents"))}</td><td>{_count(detail.get("groups"))}</td>'
            f'<td>{_count(detail.get("positive_documents"))}</td>'
            f'<td>{_count(detail.get("negative_documents"))}</td></tr>')
    group_fold_table = (f'<table class="fold-counts"><thead><tr><th>Grup</th><th>Belge</th><th>İmza grubu</th>'
                        f'<th>Pozitif belge</th><th>Negatif belge</th></tr></thead><tbody>{"".join(fold_counts)}</tbody></table>')
    group_cards = "".join([
        _metric_card("Geliştirme belgesi", _count(grouping.get("documents"))),
        _metric_card("Ham imza grubu", _count(grouping.get("groups"))),
        _metric_card("Pozitif imza grubu", _count(grouping.get("positive_groups"))),
        _metric_card("Katlar arasında bölünen grup", _count(grouping.get("groups_spanning_folds"))),
        _metric_card("Bu gruplardaki belge", _count(grouping.get("documents_in_spanning_groups"))),
        _metric_card("Karışık etiketli grup", _count(grouping.get("mixed_label_groups"))),
    ])
    limitations_html = "".join(f"<li>{_escape(item)}</li>" for item in limitations)
    identity = _escape(report.get("analysis_id", "—"))
    code_count = _count(len(report.get("code_sha256", {})) if isinstance(report.get("code_sha256"), dict) else None)
    source_count = _count(len(report.get("source_sha256", {})) if isinstance(report.get("source_sha256"), dict) else None)
    model_count = _count(len(report.get("model_sha256", {})) if isinstance(report.get("model_sha256"), dict) else None)
    data_count = _count(len(report.get("development_sha256", {})) if isinstance(report.get("development_sha256"), dict) else None)

    return f'''<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{TITLE}</title>
<style>
:root {{ color-scheme: light; --ink:#1d2b32; --muted:#596a70; --paper:#f3f6f3; --surface:#fff; --line:#d6dfda; --green:#156b54; --green-dark:#0d4338; --pale:#e2f0e9; --amber:#8a4d12; --amber-bg:#fff0d8; --slate:#25363d; --radius:14px; }}
* {{ box-sizing:border-box; }}
html {{ background:var(--paper); }}
body {{ margin:0; color:var(--ink); background:var(--paper); font:16px/1.55 "Segoe UI", "Aptos", Arial, sans-serif; }}
a {{ color:var(--green); }}
.wrap {{ width:min(1120px, calc(100% - 40px)); margin:0 auto; }}
.hero {{ position:relative; overflow:hidden; color:#f5faf7; background:var(--slate); border-bottom:5px solid var(--green); }}
.hero::after {{ content:""; position:absolute; right:-52px; top:-116px; width:330px; height:330px; border:1px solid rgba(195,230,213,.24); border-radius:50%; box-shadow:0 0 0 34px rgba(195,230,213,.04), 0 0 0 68px rgba(195,230,213,.035); pointer-events:none; }}
.hero-inner {{ position:relative; z-index:1; padding:46px 0 42px; }}
.eyebrow {{ display:block; color:#a7d8bf; font-size:.76rem; font-weight:750; letter-spacing:.13em; text-transform:uppercase; }}
h1,h2,h3,p {{ margin-top:0; }}
h1 {{ max-width:780px; margin:10px 0 14px; font:600 clamp(2rem,5vw,3.7rem)/1.05 Georgia, "Times New Roman", serif; letter-spacing:-.035em; }}
.hero-copy {{ max-width:760px; margin:0; color:#d4e0dc; font-size:1.05rem; }}
.hero-tags {{ display:flex; flex-wrap:wrap; gap:9px; margin-top:25px; }}
.tag {{ border:1px solid #52666a; border-radius:100px; padding:6px 11px; color:#e6f2ed; font-size:.82rem; }}
main {{ padding:28px 0 50px; }}
.section {{ margin:22px 0; padding:26px; border:1px solid var(--line); border-radius:var(--radius); background:var(--surface); box-shadow:0 8px 25px rgba(23,50,41,.035); }}
.section-heading {{ display:flex; align-items:flex-end; justify-content:space-between; gap:18px; margin-bottom:19px; }}
.section-heading h2 {{ margin:0; font:600 clamp(1.35rem,3vw,1.9rem)/1.15 Georgia, "Times New Roman", serif; letter-spacing:-.02em; }}
.section-heading p {{ max-width:560px; margin:0; color:var(--muted); font-size:.91rem; }}
.thesis {{ border-left:4px solid var(--green); padding:13px 16px; background:#f1f7f3; color:#304a40; }}
.thesis strong {{ color:var(--green-dark); }}
.metrics-grid {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; }}
.metric {{ min-width:0; display:flex; flex-direction:column; gap:5px; padding:15px 16px; border:1px solid var(--line); border-radius:11px; background:#fbfcfb; }}
.metric-label {{ color:var(--muted); font-size:.81rem; }}
.metric strong {{ font:650 1.65rem/1.1 "Segoe UI", Arial, sans-serif; font-variant-numeric:tabular-nums; letter-spacing:-.04em; }}
.metric-note {{ color:#6e7e80; font-size:.75rem; }}
.target {{ display:flex; align-items:center; gap:12px; margin-top:16px; padding:13px 15px; border-radius:10px; background:var(--amber-bg); color:var(--amber); }}
.target.met {{ background:var(--pale); color:var(--green-dark); }}
.target strong {{ white-space:nowrap; }}
.target span {{ font-size:.9rem; }}
.fold-grid {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:13px; }}
.fold-card {{ min-width:0; padding:17px; border:1px solid var(--line); border-top:3px solid var(--green); border-radius:11px; background:#fcfdfc; }}
.fold-head {{ display:flex; justify-content:space-between; gap:8px; color:var(--muted); font-size:.78rem; font-weight:700; }}
.fold-card h3 {{ min-height:3em; margin:14px 0 8px; font:600 1.1rem/1.28 Georgia, "Times New Roman", serif; }}
.fold-threshold {{ margin:0 0 13px; color:var(--muted); font-size:.84rem; }}
.fold-threshold strong {{ color:var(--green-dark); font-family:Consolas, "Courier New", monospace; font-size:.93rem; }}
.fold-threshold span {{ margin-left:5px; }}
.metrics {{ width:100%; border-collapse:collapse; font-size:.85rem; }}
.metrics tr+tr {{ border-top:1px solid #e7ece9; }}
.metrics th,.metrics td {{ padding:6px 2px; text-align:left; vertical-align:top; }}
.metrics th {{ color:var(--muted); font-weight:500; }}
.metrics td {{ text-align:right; font-weight:650; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.fold-foot {{ margin:13px 0 0; color:var(--muted); font-size:.79rem; }}
.deployment-callout {{ display:flex; justify-content:space-between; gap:24px; align-items:center; padding:20px; border:1px solid #b8d6c7; border-radius:12px; background:#f0f7f3; }}
.deployment-callout .eyebrow {{ color:var(--green); }}
.deployment-callout h3 {{ margin:5px 0; font:600 1.28rem/1.3 Georgia, "Times New Roman", serif; }}
.deployment-callout p {{ max-width:720px; margin:0; color:#455b53; font-size:.9rem; }}
.deploy-threshold {{ flex:0 0 auto; display:flex; flex-direction:column; gap:4px; padding:12px 16px; border-left:1px solid #bdd5c9; color:var(--muted); font-size:.78rem; }}
.deploy-threshold strong {{ color:var(--green-dark); font:650 1.15rem Consolas, "Courier New", monospace; }}
.deployment-metrics {{ max-width:560px; margin-top:14px; padding:13px 16px; border:1px dashed var(--line); border-radius:10px; }}
.fold-counts {{ width:100%; margin-top:15px; border-collapse:collapse; font-size:.88rem; }}
.fold-counts th,.fold-counts td {{ padding:9px 8px; border-bottom:1px solid var(--line); text-align:right; font-variant-numeric:tabular-nums; }}
.fold-counts th:first-child,.fold-counts td:first-child {{ text-align:left; }}
.fold-counts thead th {{ color:var(--muted); font-size:.78rem; font-weight:650; }}
.limitations {{ display:grid; grid-template-columns:1fr 1fr; gap:10px 28px; margin:0; padding-left:20px; color:#45575c; font-size:.9rem; }}
.limitations li::marker {{ color:var(--green); }}
.identity {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin-top:14px; }}
.identity div {{ padding:12px; border-radius:9px; background:#f4f7f5; color:var(--muted); font-size:.77rem; }}
.identity strong {{ display:block; color:var(--ink); font-size:1.12rem; font-variant-numeric:tabular-nums; }}
.hash {{ margin-top:16px; overflow-wrap:anywhere; color:#47585d; font: .76rem/1.5 Consolas, "Courier New", monospace; }}
.empty {{ color:var(--muted); }}
footer {{ padding:0 0 34px; color:var(--muted); font-size:.8rem; }}
@media (max-width:850px) {{ .metrics-grid {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .fold-grid {{ grid-template-columns:1fr; }} .fold-card h3 {{ min-height:0; }} .limitations {{ grid-template-columns:1fr; }} }}
@media (max-width:560px) {{ .wrap {{ width:min(100% - 24px,1120px); }} .hero-inner {{ padding:34px 0 30px; }} .section {{ padding:18px 15px; }} .section-heading {{ display:block; }} .section-heading p {{ margin-top:8px; }} .metrics-grid {{ gap:7px; }} .metric {{ padding:12px; }} .metric strong {{ font-size:1.35rem; }} .deployment-callout {{ align-items:flex-start; flex-direction:column; gap:12px; }} .deploy-threshold {{ padding:9px 0 0; border-left:0; border-top:1px solid #bdd5c9; }} .identity {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .fold-counts th,.fold-counts td {{ padding:8px 4px; font-size:.77rem; }} }}
@media print {{ html,body {{ background:white; }} .section {{ box-shadow:none; break-inside:avoid; }} .fold-card {{ break-inside:avoid; }} .hero {{ print-color-adjust:exact; -webkit-print-color-adjust:exact; }} }}
</style>
</head>
<body>
<header class="hero"><div class="wrap hero-inner">
<span class="eyebrow">ERPsim · geliştirme verisi · V6</span>
<h1>{TITLE}</h1>
<p class="hero-copy">Bu rapor, aynı ham belge imzasına sahip kayıtları tek grupta tutan iç içe doğrulamayı gösterir. Kaynak SAP ERPsim oyun simülasyonudur; veri önceki çalışmalarda kullanılmıştır ve yeni bir kör test değildir.</p>
<div class="hero-tags"><span class="tag">3 dış grup katı</span><span class="tag">2 iç seçim katı</span><span class="tag">4 sabit aday</span><span class="tag">Harici kaynak yok</span></div>
</div></header>
<main class="wrap">
<section class="section" aria-labelledby="primary-title">
<div class="section-heading"><h2 id="primary-title">Birincil sonuç · dış kat kararları</h2><p>Her katın modeli ve eşiği yalnız o katın dışındaki geliştirme belgeleriyle seçildi. Her belge dış değerlendirmede bir kez yer alır.</p></div>
<div class="thesis"><strong>Nasıl okunur?</strong> Dış katlarda modeller ve eşikler değişebilir. Aşağıdaki precision ve recall, her kat için iç seçimle dondurulan kararların birleşik sayımından gelir; bağımsız şirket doğrulaması değildir.</div>
<div class="metrics-grid" style="margin-top:14px">{cards}</div>
<div class="target {status_class}"><strong>%90 precision + %90 recall hedefi: {status}</strong><span>Deneyde önceden belirlenen koşul ayrıca en az 3 doğru alarm gerektirir. Bu işaret yalnız yukarıdaki iç içe dış kat karar özetine aittir.</span></div>
</section>
<section class="section" aria-labelledby="fold-title">
<div class="section-heading"><h2 id="fold-title">Dış katların ayrıntısı</h2><p>AP, her kat için seçilen modelin kendi dış kat skorlarından hesaplanır. Farklı modellerin skorlarını bir araya getirerek tek AP üretilmez.</p></div>
<div class="fold-grid">{fold_section}</div>
</section>
<section class="section" aria-labelledby="selection-title">
<div class="section-heading"><h2 id="selection-title">Geliştirme modeli ve eşiği</h2><p>Bu bölüm nihai aday seçimini gösterir; birincil iç içe değerlendirmeden ayrı tutulur.</p></div>
{deployment_section}
</section>
<section class="section" aria-labelledby="groups-title">
<div class="section-heading"><h2 id="groups-title">Gruplar ve kat kapsamı</h2><p>Gruplar, etiket kullanılmadan oluşturulan ham belge imzasına dayanır. Aynı imzalı belgeler aynı tarafta tutulur.</p></div>
<div class="metrics-grid">{group_cards}</div>
{group_fold_table}
</section>
<section class="section" aria-labelledby="limits-title">
<div class="section-heading"><h2 id="limits-title">Kapsam ve sınırlar</h2></div>
<ul class="limitations">{limitations_html}</ul>
</section>
<section class="section" aria-labelledby="identity-title">
<div class="section-heading"><h2 id="identity-title">Doğrulanmış dosya kimliği</h2><p>HTML dışa aktarılmadan önce V6 paketi bütünlük denetiminden geçirildi. Ham belge kimlikleri ve özellik değerleri bu rapora alınmadı.</p></div>
<div class="identity"><div>Sürüm<strong>{_escape(report.get("version", "—"))}</strong></div><div>Kod girdisi<strong>{code_count}</strong></div><div>Kaynak dosya<strong>{source_count}</strong></div><div>Dondurulmuş model<strong>{model_count}</strong></div></div>
<div class="identity"><div>Geliştirme dosyası<strong>{data_count}</strong></div><div>Doğrulama<strong>Başarılı</strong></div><div>Seçilen aday<strong>{_model(report.get("selected_model"))}</strong></div><div>Çıktı<strong>{_escape(experiment_path)}</strong></div></div>
<p class="hash"><strong>Analiz SHA-256</strong><br>{identity}</p>
</section>
</main>
<footer class="wrap">Otomatik olarak üretilen, tek dosyalı rapor. Sonuçlar geliştirme verisinin kapsamı içinde yorumlanmalıdır.</footer>
</body></html>'''


def export_report(root: Path, experiment: Path = DEFAULT_EXPERIMENT,
                  destination: Path = DEFAULT_HTML) -> Path:
    """Verify the frozen experiment, then write the standalone report HTML."""
    root = Path(root).resolve()
    experiment = Path(experiment)
    if not experiment.is_absolute():
        experiment = root / experiment
    experiment = experiment.resolve()
    destination = Path(destination)
    if not destination.is_absolute():
        destination = root / destination
    destination = destination.resolve()

    report = pipeline_grouped_v6.verify(root, experiment)
    markup = render_html(report, str(experiment.relative_to(root))
                         if experiment.is_relative_to(root) else str(experiment))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(markup, encoding="utf-8", newline="\n")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--experiment", type=Path, default=DEFAULT_EXPERIMENT)
    parser.add_argument("--output", type=Path, default=DEFAULT_HTML)
    args = parser.parse_args()
    output = export_report(args.root, args.experiment, args.output)
    print(f"Verified ERPsim V6 report written: {output}")


if __name__ == "__main__":
    main()
