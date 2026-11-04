"""Read public source metadata and small artifacts; never execute publisher code."""
import concurrent.futures
import csv
import hashlib
import io
import json
import re
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'data' / 'research_2026_10_19'
OUT.mkdir(parents=True, exist_ok=True)
SOURCES = {
    'cartels_metadata': 'https://zenodo.org/api/records/17595875',
    'cartels_readme': 'https://zenodo.org/api/records/17595875/files/README.md/content',
    'korea_metadata': 'https://api.github.com/repos/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection',
    'korea_tree': 'https://api.github.com/repos/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection/git/trees/main?recursive=1',
    'korea_csv': 'https://raw.githubusercontent.com/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection/main/data_bid_level.csv',
    'finrca_metadata': 'https://api.github.com/repos/PratikGhawate/FinRCA-AI-Bench',
    'finrca_tree': 'https://api.github.com/repos/PratikGhawate/FinRCA-AI-Bench/git/trees/main?recursive=1',
    'finrca_readme': 'https://raw.githubusercontent.com/PratikGhawate/FinRCA-AI-Bench/main/README.md',
    'finmaster_metadata': 'https://api.github.com/repos/JiangInsight/Finmaster',
    'finmaster_tree': 'https://api.github.com/repos/JiangInsight/Finmaster/git/trees/main?recursive=1',
    'fatura_metadata': 'https://zenodo.org/api/records/10371464',
    'bps_page': 'https://dadosabertos.saude.gov.br/dataset/bps',
    'bps_annual': 'https://www.gov.br/saude/pt-br/acesso-a-informacao/banco-de-precos/bases-anuais-compiladas',
    'uci_audit_zip': 'https://archive.ics.uci.edu/static/public/475/audit+data.zip',
    'mendeley_invoices': 'https://data.mendeley.com/public-api/datasets/tnj49gpmtz/versions/2',
}


def fetch(item):
    key, url = item
    entry = {'key': key, 'url': url, 'captured_at_utc': datetime.now(timezone.utc).isoformat()}
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'ThesisDatasetResearch/1.0'})
        with urllib.request.urlopen(req, timeout=40) as response:
            body = response.read(8_000_001)
            if len(body) > 8_000_000:
                raise ValueError('Artifact exceeds 8 MB research limit')
            entry.update(status=response.status, final_url=response.url,
                         content_type=response.headers.get('Content-Type'), bytes=len(body),
                         sha256=hashlib.sha256(body).hexdigest(), md5=hashlib.md5(body).hexdigest())
        suffix = '.zip' if body[:2] == b'PK' else '.json' if body[:1] in (b'{', b'[') else '.txt'
        dest = OUT / (key + suffix)
        dest.write_bytes(body)
        entry['local_path'] = str(dest.relative_to(ROOT))
        if key.endswith('_metadata'):
            data = json.loads(body)
            if 'metadata' in data:
                entry['summary'] = {k: data['metadata'].get(k) for k in ('title','doi','publication_date','license','access_right')}
                entry['files'] = [{'name':f['key'],'bytes':f['size'],'checksum':f['checksum'],'url':f['links']['self']} for f in data.get('files',[])]
            else:
                entry['summary'] = {k:data.get(k) for k in ('full_name','default_branch','license','created_at','pushed_at')}
        elif key.endswith('_tree'):
            data = json.loads(body)
            entry['commit_sha'] = data.get('sha')
            entry['files'] = [{'path':f['path'],'bytes':f.get('size'),'sha':f['sha']} for f in data.get('tree',[]) if f['type']=='blob']
        elif key == 'korea_csv':
            decoded = body.decode('utf-8-sig')
            rows = list(csv.DictReader(io.StringIO(decoded)))
            entry['rows'] = len(rows)
            entry['columns'] = list(rows[0]) if rows else []
            entry['low_cardinality_values'] = {}
            for col in entry['columns']:
                values = {}
                for row in rows:
                    value = row[col]
                    values[value] = values.get(value,0)+1
                if len(values) <= 10:
                    entry['low_cardinality_values'][col] = values
        elif key == 'uci_audit_zip':
            with zipfile.ZipFile(io.BytesIO(body)) as archive:
                entry['files'] = []
                for name in archive.namelist():
                    if not name.endswith('.csv'):
                        continue
                    rows = list(csv.DictReader(io.StringIO(archive.read(name).decode('utf-8-sig'))))
                    columns = list(rows[0]) if rows else []
                    summary = {'name':name,'rows':len(rows),'columns':columns}
                    if columns and 'Risk' in columns and 'Audit_Risk' in columns:
                        summary['risk_equals_audit_risk_gt_1'] = all(int(r['Risk']) == int(float(r['Audit_Risk']) > 1) for r in rows)
                    entry['files'].append(summary)
        elif key.startswith('bps_'):
            decoded=body.decode('utf-8','replace')
            match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', decoded, re.S)
            if match:
                nextdata=json.loads(match.group(1))
                (OUT/(key+'_next.json')).write_text(json.dumps(nextdata,ensure_ascii=False,indent=2),encoding='utf-8')
                entry['next_data_file'] = key+'_next.json'
            entry['download_links'] = [x for x in re.findall(r'href=[\"\x27]([^\"\x27]+)',decoded) if any(t in x.lower() for t in ('csv','zip','xlsx','resource','bps','download'))]
        return entry
    except Exception as exc:
        entry['error'] = str(exc)
        return entry


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results=list(pool.map(fetch,SOURCES.items()))
    report={'research_date_local':'2026-10-19','no_training':True,'publisher_code_executed':False,'sources':results}
    (OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in results:
        compact={k:v for k,v in r.items() if k not in ('files','download_links','low_cardinality_values')}
        if 'files' in r:
            fs=r['files']
            compact['file_count']=len(fs)
            compact['files']=fs if len(fs)<15 else [f for f in fs if any(t in f.get('path','').lower() for t in ('readme','license','statistics','quality_report','config.yaml','ground_truth','audit','schema'))][:35]
        if 'download_links' in r:
            compact['download_links']=r['download_links'][:20]
        if 'low_cardinality_values' in r:
            compact['low_cardinality_values']=r['low_cardinality_values']
        print(json.dumps(compact,ensure_ascii=False))
