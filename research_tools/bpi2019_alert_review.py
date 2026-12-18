"""Written review rubric applied to the 100-alert BPI 2019 sample (reviewer: Claude reading each case trace; not a
human auditor). Categories: gercek_anomali, belge_eksikligi, mesru_surec, belirsiz.

    python -m research_tools.bpi2019_alert_review
"""
from collections import Counter
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / 'docs/benchmarks/erp_audit_v1'
GR = ('Record Goods Receipt', 'Record Service Entry Sheet')


def review(a):
    acts = [t[1] for t in a['trace']]
    c = Counter(acts)
    inv, clear = c['Record Invoice Receipt'], c['Clear Invoice']
    cancel, memo = c['Cancel Invoice Receipt'], c['Vendor creates debit memo']
    subseq = c['Record Subsequent Invoice'] + c['Cancel Subsequent Invoice']
    if a['type'] == 'overpayment':
        if cancel and clear <= inv + memo + subseq:
            return 'mesru_surec', ('Fatura iptali var; SAP iptal belgesini asıl faturayla denkleştirir ("Clear Invoice"). '
                                   'Kaynakta ödeme tutarı olmadığı için eşleme bunu ikinci ödeme sayıyor.')
        if (memo or subseq) and clear <= inv + memo + subseq:
            return 'mesru_surec', ('Borç dekontu veya sonradan gelen fatura var; ek denkleştirme bu belgelere ait '
                                   'olabilir. Eşleme yalnız asıl faturayı tanıdığı için fazla ödeme görünüyor.')
        return 'belirsiz', ('Fatura sayısından fazla denkleştirme var ve iptal/dekont açıklaması yok. Gerçek çift ödeme '
                            'olabilir; kaynakta ödeme tutarı ve belge numarası olmadığından karar verilemez.')
    if a['type'] == 'payment_before_acceptance':
        first_clear = acts.index('Clear Invoice') if 'Clear Invoice' in acts else None
        grs = [i for i, x in enumerate(acts) if x in GR]
        if not grs:
            return 'belge_eksikligi', '3 yollu eşleme kalemi ödenmiş, logda hiç mal/hizmet girişi yok.'
        if 'Cancel Goods Receipt' in acts and first_clear is not None:
            return 'gercek_anomali', 'Mal girişi iptal edildikten sonra fatura ödenmiş (3 yollu eşleme sapması).'
        if first_clear is not None and first_clear < grs[0]:
            return 'gercek_anomali', 'Ödeme mal girişinden önce (3 yollu eşleme kontrol sapması; hile kanıtı değil).'
        return 'belirsiz', 'Sıra açık değil.'
    return 'belirsiz', 'Kural yok.'


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--sample', default=str(DOCS / 'bpi2019_alert_sample.json'))
    ap.add_argument('--out', default=str(DOCS / 'bpi2019_alert_review.json'))
    args = ap.parse_args(argv)
    d = json.loads(Path(args.sample).read_text(encoding='utf-8'))
    rows = [{'id': a['id'], 'ledger': a['ledger'], 'type': a['type'], 'case_id': a['case_id'],
             **dict(zip(('category', 'reason'), review(a)))} for a in d['sample']]
    by = Counter(r['category'] for r in rows)
    by_type = {t: dict(Counter(r['category'] for r in rows if r['type'] == t)) for t in sorted({r['type'] for r in rows})}
    out = {'reviewer': 'Claude (olay izini okuyarak, yazılı ölçüte göre); insan denetçi değil',
           'population_alerts': d['population_alerts'], 'sample_seed': d['seed'], 'n': len(rows),
           'categories': dict(by), 'by_type': by_type, 'rows': rows}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: out[k] for k in ('n', 'categories', 'by_type')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
