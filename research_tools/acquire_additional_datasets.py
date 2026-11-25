"""Download newly researched public sources; pin exact bytes, never upstream code."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
SOURCES={
    'ocel_p2p.zip':{'url':'https://zenodo.org/records/8433706/files/2_p2p.jsonocel.zip?download=1',
        'sha256':'519c85cd0c28218fdef706ae1db0e4c324ac6f7612b366a339fc62c3715bb8e5',
        'description':'https://ocel-standard.org/event-logs/simulations/legacy-logs/','license':'CC BY 4.0'},
    'nao_jan.csv':{'url':'https://www.nao.org.uk/wp-content/uploads/2026/03/transparency-report-january-2026.csv',
        'sha256':'0a4b4eca9c27e84803744550641ac5c342315abaf1cea7dbc20c44965a72a737',
        'description':'https://www.nao.org.uk/about-us/governance/transparency/payments-to-suppliers/',
        'license':'NAO copyright; non-commercial research reuse with acknowledgement'},
    'nao_mar.csv':{'url':'https://www.nao.org.uk/wp-content/uploads/2026/06/transparency-report-march-2026.csv',
        'sha256':'5f1338758f836a4c0dbfc3e735f9db58f816454b244062eb0a6b26de2055d61d',
        'description':'https://www.nao.org.uk/about-us/governance/transparency/payments-to-suppliers/',
        'license':'NAO copyright; non-commercial research reuse with acknowledgement'},
}


def obtain():
    folder=ROOT/'data/dataset_library_sources'; folder.mkdir(parents=True,exist_ok=True)
    for filename,source in SOURCES.items():
        path=folder/filename
        if not path.exists():
            response=requests.get(source['url'],timeout=45)
            response.raise_for_status()
            if len(response.content)>32*1024*1024 or sha256(response.content).hexdigest()!=source['sha256']:
                raise ValueError('New source changed: '+filename)
            path.write_bytes(response.content)
        if sha256(path.read_bytes()).hexdigest()!=source['sha256']: raise ValueError('Pinned source changed: '+filename)
    receipt={'checked_at':datetime.now(timezone.utc).isoformat(),'sources':SOURCES,
             'copyright_url':'https://www.nao.org.uk/about-us/copyright-statement/',
             'ocel_metadata_url':'https://zenodo.org/api/records/8433706',
             'limitations':['Download integrity is not an anomaly or legal accuracy label.',
                'NAO rows are published payments above its disclosure threshold, not all spending.']}
    (folder/'acquisition.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    return folder


if __name__=='__main__': print(obtain())
