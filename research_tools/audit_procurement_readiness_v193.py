"""Current-state completion audit; never updates the goal or invents labels."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import socket
from zipfile import ZipFile
import argparse
import httpx
from research_tools.procurement_evidence import verify_index

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/goal-json-boundary-audit'
PHASES = ['goal-review-acceptance', 'goal-representation-scope',
          'goal-explicit-state-audit', 'goal-linkage-audit']


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def audit(destination=None):
    destination = Path(destination) if destination is not None else OUT/'runs'/(
        datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
    destination = destination.resolve()
    if not destination.is_relative_to((ROOT/'output').resolve()):
        raise ValueError('audit_output_outside_workspace_output')
    if destination.exists():
        raise FileExistsError('audit_output_already_exists')
    indexed = [verify_index(ROOT, ROOT/'output'/phase) for phase in PHASES]
    accepted = read(ROOT/'output/goal-linkage-audit/acceptance.json')
    release = accepted['release']
    archive = Path(release['archive'])
    if sha256(archive.read_bytes()).hexdigest() != release['sha256']:
        raise ValueError('release_archive_changed')
    prefix = 'satinalma-inceleme-windows-x64-1.9.3/'
    with ZipFile(archive) as zipped:
        manifest = json.loads(zipped.read(prefix+'manifest.json'))['files']
        if len(zipped.namelist()) != len(manifest)+1:
            raise ValueError('release_member_count')
        for path, expected in manifest.items():
            if sha256(zipped.read(prefix+path)).hexdigest() != expected:
                raise ValueError('release_member_changed: '+path)
    installed = Path(release['app_root'])
    for path, expected in manifest.items():
        if sha256((installed/path).read_bytes()).hexdigest() != expected:
            raise ValueError('installed_member_changed: '+path)
    if any(path.endswith(('.db', '.sqlite', '.sqlite3')) for path in manifest):
        raise ValueError('user_database_in_release')
    with httpx.Client(base_url='http://127.0.0.1:8780', timeout=30, trust_env=False) as client:
        def get(path):
            response = client.get(path)
            response.raise_for_status()
            return response.json()
        health = get('/api/operator/health')
        profile = get('/api/client-profile')
        coverage = get('/api/operator/coverage')
        if (health['version'] != '1.9.3' or profile['build_id'] != release['build_id']
                or health['sources'] != {'ready': True, 'verified_documents': 30, 'total_documents': 30}):
            raise ValueError('active_installation_mismatch')
        cases = []
        current_records = []
        offset = 0
        while True:
            page = get('/api/operator/cases?offset='+str(offset))
            for item in page['items']:
                current = get('/api/operator/cases/'+item['id'])
                current_records.append(current)
                cases.append({'id': current['id'], 'snapshot_sha256': current['snapshot_sha256'],
                              'revision': current['revision'], 'snapshot_validated_by_current_service': True})
            offset += len(page['items'])
            if offset >= page['total']:
                break
            if not page['items']:
                raise ValueError('case_listing_incomplete')
    reference_records = read(ROOT/'output/goal-linkage-audit/user-cases-after.json')
    user_records_equal = ({r['id']: r for r in current_records}
                          == {r['id']: r for r in reference_records})
    invalid = read(OUT/'deployed-runtime-invalid-files.json')
    if len(invalid['results']) != 24 or any(r['status'] != 422 for r in invalid['results']):
        raise ValueError('invalid_file_checks_incomplete')
    if '20 passed' not in (OUT/'snapshot-tests.log').read_text(encoding='utf-8'):
        raise ValueError('snapshot_tests_missing')
    source = read(OUT/'external-source-admissibility.json')
    if source['included_in_evaluation'] or source['derived_records_created'] or source['accuracy_measured']:
        raise ValueError('unverified_source_promoted')
    services = []
    for port in (8780, 8792, 8793, 11434):
        with socket.socket() as sock:
            sock.settimeout(1)
            services.append({'port': port, 'listening': sock.connect_ex(('127.0.0.1', port)) == 0})
    if any(r['listening'] for r in services if r['port'] in (8792, 8793)):
        raise ValueError('test_server_left_running')
    requirements = [
        {'id': 'R1', 'requirement': 'Genel Excel/JSON satın alma girdisi', 'status': 'verified_with_limits',
         'evidence': ['released UI/API evidence', '24 deployed-runtime invalid-file checks'],
         'limit': 'Belirli ERP/HBYS ürünü seçilmedi; gerçek kurum dışa aktarımının alan/tamlık kabulü yapılmadı.'},
        {'id': 'R2', 'requirement': 'Satın alma anomalilerini tespit etme', 'status': 'partial',
         'evidence': ['live coverage endpoint', '214 related 1.9.3 tests', 'versioned earlier tests'],
         'limit': 'Seçili deterministik kontroller var; bütün satın alma aşamaları ve gerçek yanlış alarm/kaçırma oranı doğrulanmadı.'},
        {'id': 'R3', 'requirement': 'LLM ile ilgili hüküm ve gerekçelendirme', 'status': 'partial',
         'evidence': ['previous genuine model selections', 'unchanged bounded model policies', 'current result/report/review packet'],
         'limit': 'Dayanak/belge seçimi ve koşullu gerekçe izlenebilir. Bağımsız hukuk/anlam yeterliliği ölçülmedi; banka görevi yalnız belge önceliği.'},
        {'id': 'R4', 'requirement': 'Kaynak, tarih, kapsam ve kanıta izlenebilirlik', 'status': 'verified_with_limits',
         'evidence': ['30/30 source documents ready', 'release and installed member hashes'],
         'limit': 'Seçili fıkra/dönemler ve kurum beyanları; bütün mevzuat veya asıl belgelerin gerçekliği doğrulanmış değildir.'},
        {'id': 'R5', 'requirement': 'Kayıt, yedek ve sürüm tutarlılığı', 'status': 'verified_with_limits',
         'evidence': ['seven historical engines, 20 saved cases', 'archived user upgrade equality', 'current saved snapshots validated'],
         'limit': 'Yalnız desteklenen sabit motor/korpus çiftleri ve sınırlandırılmış dosya biçimleri.'},
        {'id': 'R6', 'requirement': 'Tekrarlanabilir kanıtlar', 'status': 'verified_with_limits',
         'evidence': ['248 indexed files', '20 exact source snapshots', '20 snapshot regression tests'],
         'limit': 'Özgün indeksler korunur. Yerel özet eşleşmesi kaynak kimliği veya hukuki doğruluk imzası değildir.'},
        {'id': 'R7', 'requirement': 'Son kullanıcı akışı ve çalışma güvenilirliği', 'status': 'verified_with_limits',
         'evidence': ['packaged browser, mobile, report and explicit reanalysis evidence', 'current live health'],
         'limit': 'Bağımsız kurum personeliyle görev gözlemi ve her kaynak yükünde kesintisiz model çalışması ölçülmedi.'},
        {'id': 'R8', 'requirement': 'Gerçek kurumda bağımsız tespit ve mevzuat doğruluğu', 'status': 'missing',
         'evidence': ['user confirmed no institution data or expert access', 'new primary-source lead not admitted'],
         'limit': 'Eksiksiz uygun gerçek kayıtlar, bağımsız sonuç dayanakları ve sistem gerekçesinin bağımsız değerlendirmesi yok.'},
    ]
    value = {'audited_at': datetime.now(timezone.utc).isoformat(), 'active_version': health['version'],
             'technical_evidence_verified': True, 'objective_complete': False, 'requirements': requirements,
             'health': health, 'profile': profile, 'coverage': coverage, 'current_cases': cases,
             'current_user_records_equal_to_v193_upgrade_reference': user_records_equal,
             'release_archive_sha256': release['sha256'], 'release_members_checked': len(manifest)+1,
             'indexed_files_checked': sum(v['indexed_files'] for v in indexed),
             'source_snapshots_checked': sum(v['source_snapshots'] for v in indexed),
             'snapshot_verification': indexed, 'invalid_file_cases': 24, 'snapshot_tests_passed': 20,
             'external_source_admitted': False, 'real_institution_precision': None,
             'real_institution_recall': None, 'independent_legal_accuracy': None,
             'application_model_calls': 0, 'user_case_writes': 0, 'services': services,
             'goal_status_not_changed_by_this_script': True}
    value['audit_path'] = destination.relative_to(ROOT).as_posix()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
    return value


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = audit(args.output)
    print(json.dumps({k: result[k] for k in ('active_version', 'technical_evidence_verified', 'objective_complete',
        'release_members_checked', 'indexed_files_checked', 'source_snapshots_checked',
        'invalid_file_cases', 'snapshot_tests_passed', 'audit_path')}, ensure_ascii=False))
