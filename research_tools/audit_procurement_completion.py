"""Recheck completion evidence without creating cases, labels or model calls."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import socket

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/goal-completion-audit'
PHASE = ROOT/'output/goal-review-acceptance'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def audit():
    OUT.mkdir(parents=True, exist_ok=True)
    indexed = read(PHASE/'evidence-index.json')
    for item in indexed['files']:
        path = ROOT/item['path']
        if path.stat().st_size != item['bytes'] or sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('evidence_changed: '+item['path'])
    seal = read(PHASE/'final-release-seal.json')
    archive = Path(seal['archive'])
    if sha256(archive.read_bytes()).hexdigest() != seal['sha256']:
        raise ValueError('release_archive_changed')
    verified = read(PHASE/'final-release-verification.json')
    if not verified['passed'] or verified['archive_sha256'] != seal['sha256'] or verified['verified_members'] != seal['files']:
        raise ValueError('release_verification_mismatch')
    packet = read(PHASE/'contract-result.json')
    browser = read(PHASE/'final-package-browser/result.json')
    parity = read(PHASE/'package-source-parity.json')
    final_parity = read(PHASE/'final-package-source-parity.json')
    model = read(PHASE/'live-model-summary.json')
    prior = read(PHASE/'active-1.9.0-verification.json')
    if not all(v['passed'] for v in (packet, browser, parity, final_parity, prior)):
        raise ValueError('required_evidence_not_passed')
    if packet['checks'] != 106 or packet['saved_cases'] != 16 or browser['api_mutations'] or browser['page_errors']:
        raise ValueError('review_protocol_evidence_mismatch')
    if model['mode'] != 'llm_selection' or model['generation']['model_findings'] != 2:
        raise ValueError('model_scope_evidence_mismatch')
    backend_log = (PHASE/'backend-regression.log').read_text(encoding='utf-8')
    old_packet_log = (PHASE/'original-v1-contract.log').read_text(encoding='utf-8')
    full_log = (ROOT/'output/goal-budget-cap-audit/full-procurement-tests.log').read_text(encoding='utf-8')
    if '61 passed' not in backend_log or '"passed":true' not in old_packet_log or '835 passed' not in full_log:
        raise ValueError('test_result_evidence_missing')
    with httpx.Client(base_url='http://127.0.0.1:8780', timeout=30, trust_env=False) as client:
        health = client.get('/api/operator/health'); health.raise_for_status(); health = health.json()
        profile = client.get('/api/client-profile'); profile.raise_for_status(); profile = profile.json()
        coverage = client.get('/api/operator/coverage'); coverage.raise_for_status(); coverage = coverage.json()
        if health['version'] != '1.9.0' or health['sources'] != {'ready': True, 'verified_documents': 30, 'total_documents': 30}:
            raise ValueError('active_installation_not_ready')
        if profile['build_id'] != prior['profile']['build_id'] or profile['installation_id'] != prior['profile']['installation_id']:
            raise ValueError('active_installation_changed')
        before = read(PHASE/'pre-1.9.0-user-state.json')
        listing = client.get('/api/operator/cases'); listing.raise_for_status()
        if listing.json() != before['listing']:
            raise ValueError('user_listing_changed_since_checkpoint')
        cases = []
        for old in before['cases']:
            current = client.get('/api/operator/cases/'+old['id']); current.raise_for_status(); current = current.json()
            if {k: v for k, v in current.items() if k != 'current_compatible'} != {k: v for k, v in old.items() if k != 'current_compatible'}:
                raise ValueError('user_record_changed_since_checkpoint')
            cases.append({'id': current['id'], 'snapshot_sha256': current['snapshot_sha256'], 'revision': current['revision'], 'all_saved_fields_preserved': True})
    services = []
    for port in (8780, 8792, 8793, 11434):
        with socket.socket() as sock:
            sock.settimeout(1)
            services.append({'port': port, 'listening': sock.connect_ex(('127.0.0.1', port)) == 0})
    if {s['port']: s['listening'] for s in services} != {8780: True, 8792: False, 8793: False, 11434: True}:
        raise ValueError('service_state_changed')
    requirements = [
        {'id': 'R1', 'requirement': 'Genel Excel/JSON satın alma girdisi', 'status': 'verified_with_limits',
         'evidence': ['final-package-browser/result.json', 'output/goal-budget-cap-audit/v190-regression-browser/result.json'],
         'limit': 'Belirli ERP/HBYS canlı bağlantısı kullanıcı tarafından seçilmedi. Gerçek kurum dışa aktarımının alan/tamlık kabulü yapılmadı.'},
        {'id': 'R2', 'requirement': 'Satın alma anomalilerini tespit etme', 'status': 'partial',
         'evidence': ['835 previous calculation tests', 'unchanged calculation-source parity', '61 related current tests', 'live coverage endpoint'],
         'limit': 'Seçili kayıt kontrolleri çalışıyor. Gerçek kurumda yanlış alarm ve kaçırma oranı bilinmiyor; öğrenilmiş modeller araştırma uygulamasında.'},
        {'id': 'R3', 'requirement': 'LLM ile ilgili hükmü ve koşullu gerekçeyi gösterme', 'status': 'partial',
         'evidence': ['live-model-summary.json', 'live-model-report.html', 'final-package-browser/full-budget.json'],
         'limit': 'İzinli dayanak/belge seçimi ve izlenebilir gerekçe çalışıyor. Bağımsız anlamsal/hukuki yeterlilik değerlendirmesi yok. Banka görevi yalnız belge önceliği.'},
        {'id': 'R4', 'requirement': 'Kaynak, tarih, kapsam ve kanıta izlenebilirlik', 'status': 'verified_with_limits',
         'evidence': ['live sources 30/30', 'final-package-source-parity.json', '106 packet contract checks'],
         'limit': 'Yalnız sürümlenmiş seçili hükümler; bütün mevzuatın veya somut kurum statüsünün doğrulandığı iddiası yok.'},
        {'id': 'R5', 'requirement': 'Kayıt, not, rapor, yedek ve kullanıcı akışı', 'status': 'verified_with_limits',
         'evidence': ['active-1.9.0-verification.json', 'final-package-browser/result.json', 'current read-only verification'],
         'limit': 'Yerel tek bilgisayar ve denenen akışlar. Bağımsız kurum personeliyle kullanım gözlemi yapılmadı.'},
        {'id': 'R6', 'requirement': 'Başlıktaki gerçek kullanım ve mevzuat doğruluğu iddiasını yeterli kanıtla doğrulama', 'status': 'missing_external_evidence',
         'evidence': ['user: Henüz gerçek veri veya uzman yok', 'coverage.real_institution_validation=false', 'coverage.legal_validation=false'],
         'limit': 'Bağımsız değerlendirmeye uygun gerçek kayıtlar/sonuç etiketleri ve gerekçe değerlendirmesi yok. Geliştirici testleri bu kanıt değildir.'},
    ]
    result = {'format': 'procurement_goal_completion_audit_v1', 'recorded_at_utc': datetime.now(timezone.utc).isoformat(),
              'goal_complete': False, 'technical_evidence_consistent': True, 'full_end_state_proven': False,
              'user_access_confirmation': 'Henüz gerçek veri veya uzman yok', 'health': health, 'profile': profile,
              'user_cases': cases, 'services': services, 'indexed_evidence_files_verified': len(indexed['files']),
              'archive_sha256': seal['sha256'], 'requirements': requirements,
              'automatic_scope_limits': coverage['not_automatically_audited'],
              'independent_human_or_real_institution_labels_created': 0, 'new_model_calls': 0,
              'blocking_condition': 'missing_independent_real_use_and_legal_validation_evidence',
              'blocking_condition_observed_in_consecutive_goal_turns': ['1.8.0 annual-budget turn', '1.9.0 local-review turn and explicit user confirmation', 'current completion audit'],
              'blocking_history_is_specific_to_this_audit': True,
              'rerun_does_not_count_as_an_additional_goal_turn': True,
              'user_resume_requires_a_fresh_blocked_audit': True,
              'recommended_goal_status': 'blocked',
              'note': 'A bounded public-source search is not proof that no suitable dataset exists anywhere. No incomplete public narrative was converted into invented ERP records.'}
    (OUT/'completion-audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


if __name__ == '__main__':
    result = audit()
    print(json.dumps({'technical_evidence_consistent': result['technical_evidence_consistent'], 'goal_complete': False,
                      'verified_indexed_files': result['indexed_evidence_files_verified'], 'active_version': result['health']['version'],
                      'requirements': [{'id': r['id'], 'status': r['status']} for r in result['requirements']],
                      'recommended_goal_status': result['recommended_goal_status']}, ensure_ascii=True))
