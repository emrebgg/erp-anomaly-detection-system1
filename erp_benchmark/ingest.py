import hashlib
import html
import json
import re
import zipfile
from pathlib import Path

import requests

PUBLISHER = 'https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/'
PAPER = 'https://arxiv.org/abs/2206.04460'
FILE_ID = '1TZ7KMjCKk4HKRvKw4bE_CXo4eh4S0ENW'
ARCHIVE_SHA256 = '63541679ce87dc6240a73f8e91e8c8cab0111c015e8e6545e912d2d672e0f53b'


def sha256(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def obtain(root: Path):
    raw = root / 'data' / 'erpsim' / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / 'erp_fraud_data.zip'
    if not archive.exists():
        session = requests.Session()
        response = session.get('https://drive.google.com/uc', params={'export': 'download', 'id': FILE_ID}, stream=True, timeout=90)
        response.raise_for_status()
        if 'text/html' in response.headers.get('Content-Type', ''):
            page = response.text
            inputs = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', page))
            action = re.search(r'<form[^>]*action="([^"]+)"', page)
            if action is None or inputs.get('id') != FILE_ID:
                raise ValueError('Yayıncı arşivi için beklenmeyen indirme yanıtı.')
            response = session.get(html.unescape(action.group(1)), params=inputs, stream=True, timeout=90)
            response.raise_for_status()
        if 'text/html' in response.headers.get('Content-Type', ''):
            raise ValueError('CSV arşivi yerine HTML yanıtı alındı.')
        partial = archive.with_suffix('.part')
        count = 0
        with partial.open('wb') as handle:
            for chunk in response.iter_content(1024 * 1024):
                handle.write(chunk)
                count += len(chunk)
                if count % (20 * 1024 * 1024) < len(chunk):
                    print(f'ERPsim arşivi: {count / 1024**2:.0f} MiB', flush=True)
        if not zipfile.is_zipfile(partial):
            raise ValueError('Yayıncı indirmesi geçerli ZIP değil.')
        partial.replace(archive)
    archive_hash = sha256(archive)
    if archive_hash != ARCHIVE_SHA256:
        raise ValueError('Arşiv 9 Ekim 2026 tarihinde alınan sürümden farklı; veri sürümü ayrıca incelenmeli.')
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.namelist()
        (raw / 'archive_members.json').write_text(json.dumps(members, indent=2), encoding='utf-8')
        # Read data files only; never execute publisher code or extract arbitrary paths.
        wanted = [m for m in members if ('joint' in m.lower() or 'aggregat' in m.lower() or 'readme' in m.lower() or 'licen' in m.lower()) and not m.endswith('/')]
        for member in wanted:
            if member.lower().endswith(('.csv', '.txt', '.md')):
                basename = Path(member).name
                if basename.lower() == 'readme.txt':
                    basename = ('joint_' if 'joint_datasets/' in member else 'raw_') + basename
                target = raw / basename
                content = bundle.read(member)
                if not target.exists():
                    target.write_bytes(content)
                elif sha256(target) != hashlib.sha256(content).hexdigest():
                    raise ValueError(f'{target.name}: çıkarılmış dosya kaynak ZIP ile uyuşmuyor.')
    manifest = {'dataset': 'ERPsim occupational fraud dataset', 'paper': PAPER, 'publisher': PUBLISHER,
                'download_file_id': FILE_ID, 'origin': 'SAP ERPsim simulation, publisher fraud annotations; not real-company expert labels',
                'archive_sha256': archive_hash, 'hash_verification': 'Locally pinned 2026-10-09 archive version; not a publisher-provided hash',
                'archive_bytes': archive.stat().st_size,
                'license': 'Check publisher README; no license assumed from the paper or GitHub mirror.'}
    (raw / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return raw


if __name__ == '__main__':
    obtain(Path(__file__).resolve().parents[1])
