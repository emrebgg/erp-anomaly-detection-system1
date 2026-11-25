"""Add selected-excerpt checks to existing official-download observations.

Neither equal bytes nor matching excerpts authorize a legal date extension.
"""
import argparse
import base64
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from procurement_legal.corpus import Corpus
from research_tools.observe_procurement_sources import download, run, unique, verify

CURRENT_DOCUMENTS = ('kik-4734', 'kik-dt', 'kik-goods', 'gib-230', 'uyap-5018-2026', 'kik-limit-2026')


def excerpt_check(folder, row, corpus):
    identity = row['id']
    result = {'document_id': identity, 'observation_status': row['status'],
        'status': 'not_checked', 'matched_excerpt_ids': [], 'unmatched_excerpt_ids': [],
        'temporal_extension_authorized': False, 'legal_validation': False}
    if row['status'] not in ('unchanged_bytes', 'changed_bytes'):
        return result
    try:
        doc = deepcopy(corpus.data['documents'][identity])
        raw = (folder / (identity + '.response')).read_bytes()
        if sha256(raw).hexdigest() != row['response_sha256']: raise ValueError('observation_response_changed')
        if doc.get('transport'):
            response = json.loads(raw, object_pairs_hook=unique)
            raw = base64.b64decode(response['data']['content'], validate=True)
        if sha256(raw).hexdigest() != row['document_sha256']: raise ValueError('observation_document_changed')
        # Document parsing uses the bounded original selectors and supplied bytes.
        # Temporary decoded files never enter or overwrite the runtime corpus.
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(prefix='source-excerpts-') as temporary:
            root = Path(temporary); (root / 'document').write_bytes(raw)
            probe = object.__new__(Corpus); probe.root = root
            runtime = probe._document(doc | {'file': 'document', 'compression': None,
                'sha256': row['document_sha256'], 'bytes': len(raw)})
            if not runtime['verified']: raise ValueError('official_document_parse_failed: ' + str(runtime['error']))
            probe.documents = {identity: runtime}
            checked = [probe._excerpt(x) for x in corpus.data['excerpts'].values() if x['document_id'] == identity]
        result.update(status='checked', document_sha256=row['document_sha256'],
            matched_excerpt_ids=[x['id'] for x in checked if x['verified']],
            unmatched_excerpt_ids=[x['id'] for x in checked if not x['verified']])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result.update(status='failed', error=str(exc)[:300])
    return result


def checks(folder, corpus):
    report_file = folder / 'report.json'
    report = json.loads(report_file.read_bytes())
    sources = [dict(corpus.data['documents'][row['id']], id=row['id']) for row in report['sources']]
    verify(folder, sources)
    return {'format': 'procurement_source_excerpt_observation_v1',
        'baseline_registry_sha256': corpus.registry_sha256, 'observation_report_sha256': sha256(report_file.read_bytes()).hexdigest(),
        'checks': [excerpt_check(folder, row, corpus) for row in report['sources']],
        'runtime_corpus_modified': False, 'change_history_complete': False,
        'temporal_extension_authorized': False, 'legal_validation': False}


def observe(destination, identities=CURRENT_DOCUMENTS, fetcher=download):
    destination = destination.resolve(); root = Path(__file__).resolve().parents[1]
    if not destination.is_relative_to((root / 'output').resolve()): raise ValueError('observation_destination_must_be_in_output')
    if len(set(identities)) != len(identities) or not identities or any(x not in CURRENT_DOCUMENTS for x in identities):
        raise ValueError('unsupported_document_selection')
    corpus = Corpus()
    sources = [dict(corpus.data['documents'][identity], id=identity) for identity in identities]
    run(destination, sources, fetcher)
    result = checks(destination, corpus)
    (destination / 'excerpt-checks.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('destination', type=Path)
    parser.add_argument('--document', action='append', choices=CURRENT_DOCUMENTS)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        result = checks(args.destination.resolve(), Corpus())
        if json.loads((args.destination / 'excerpt-checks.json').read_bytes()) != result:
            raise ValueError('excerpt_checks_changed')
    else: result = observe(args.destination, args.document or CURRENT_DOCUMENTS)
    print(json.dumps({'checks': result['checks'], 'temporal_extension_authorized': False}, ensure_ascii=False))
