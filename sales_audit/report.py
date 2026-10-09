import html
import json
from pathlib import Path
import pandas as pd


def write_report(output: Path):
    report = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    packets = json.loads((output / "system2_input.json").read_text(encoding="utf-8"))
    metrics = pd.DataFrame(report["metrics"]).T[["precision", "recall", "f1", "average_precision", "tp", "fp", "fn"]]
    table = metrics.round(3).to_html(classes="metrics", border=0)
    details = []
    for packet in packets:
        codes = ", ".join(item["code"] for item in packet["evidence"]) or "Model alarmı; kayıt incelemesi gerekli"
        details.append(f"<details><summary>{html.escape(packet['case_id'])} · {html.escape(codes)}</summary><pre>{html.escape(json.dumps(packet, ensure_ascii=False, indent=2))}</pre></details>")
    laya = "<p>Laya deneyi henüz çalıştırılmadı.</p>"
    if (output / "laya_metrics.json").exists():
        lr = json.loads((output / "laya_metrics.json").read_text(encoding="utf-8"))
        subset = {**lr["same_subset_baselines"], "laya_multilingual": lr["metrics"]}
        laya = f"<p>Aynı {lr['test_cases']} test kaydında karşılaştırma. Laya: {html.escape(lr['model'])}.</p>" + pd.DataFrame(subset).T[["precision", "recall", "f1", "average_precision"]].round(3).to_html(border=0)
    content = f'''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Satış denetimi · System 1</title><style>
    :root{{--ink:#18324b;--paper:#f4f7fb;--accent:#b5471a;--line:#cdd9e7}}*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 'Segoe UI',sans-serif}}main{{max-width:1160px;margin:40px auto;padding:24px}}h1,h2{{font-family:Georgia,serif;font-weight:500}}h1{{font-size:42px;margin-bottom:0}}.notice{{background:#fff2df;border-left:5px solid var(--accent);padding:16px}}table{{border-collapse:collapse;background:white;width:100%;font-variant-numeric:tabular-nums}}th,td{{text-align:right;padding:12px;border-bottom:1px solid var(--line)}}th:first-child{{text-align:left}}.scroll{{overflow-x:auto}}details{{background:white;margin:10px 0;border:1px solid var(--line);border-radius:8px}}summary{{padding:16px;cursor:pointer}}summary:focus-visible{{outline:3px solid var(--accent)}}pre{{padding:16px;overflow:auto;font-size:13px}}.tag{{text-transform:uppercase;letter-spacing:.12em;font-size:12px}}@media(max-width:600px){{main{{margin:10px auto;padding:16px}}h1{{font-size:30px}}}}
    </style><main><div class="tag">Satış işlem logları / System 1</div><h1>Alarmın arkasındaki kayıt.</h1><p>Sentetik satış verisinde kural kontrolleri ve model karşılaştırması.</p><p class="notice">Bu rapor sentetik demo sonucudur. Gerçek şirket doğruluğu ve hukuki ihlal tespiti ölçülmedi. LLM/RAG katmanı henüz çalışmıyor.</p>
    <h2>Bağımsız test dönemi</h2><p>{report['test_cases']} işlem · {report['test_anomalies']} etiketli anomali · Eşikler doğrulama döneminden seçildi.</p><div class="scroll">{table}</div><p>average_precision: Average Precision (AP); PR eğrisinin trapez alanı ile aynı ölçü değildir. Hibrit: kural alarmı veya XGBoost alarmı.</p>
    <h2>Laya karşılaştırması</h2><div class="scroll">{laya}</div><h2>İnceleme dosyaları</h2><p>{len(packets)} alarm. Kayıtları açarak işlem, olaylar ve kontrol kanıtlarını inceleyin.</p>{''.join(details)}
    <h2>Ölçüm sınırları</h2><ul>{''.join('<li>'+html.escape(x)+'</li>' for x in report['limitations'])}</ul></main></html>'''
    (output / "report.html").write_text(content, encoding="utf-8")
