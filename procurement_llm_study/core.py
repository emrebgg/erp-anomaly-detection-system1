"""Fixed sample and file identities, declared before any new generation."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from procurement_legal.schemas import ReviewRequest
from research_tools.procurement_study_data import FAMILIES, scenario

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'procurement_llm_v1'
MODEL_DIGEST = '441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77'
ARMS = ('template', 'json', 'schema')
SELECTION = (
    ('invoice_identity', 'duplicate'), ('invoice_identity', 'missing_number'),
    ('payment_reconciliation', 'overpaid'), ('payment_reconciliation', 'missing_bank'),
    ('acceptance_timing', 'absent_complete'), ('acceptance_timing', 'absent_partial'),
    ('direct_documents', 'absent_complete'), ('direct_documents', 'present'),
    ('line_price', 'above'), ('line_quantity', 'above'),
    ('approval_sequence', 'before'), ('dated_limit', 'exempt'),
)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8', newline='\n')
    tmp.replace(path)


def now():
    return datetime.now(timezone.utc).isoformat()


def code_files(root=ROOT):
    paths = sorted((root / 'procurement_llm_study').glob('*.py'))
    paths += [root / p for p in ('research_tools/procurement_study_data.py', 'payables_system2/client.py',
                               'payables_system2/protocol.py', 'docs/PROCUREMENT_LLM_PLAN.md')]
    return {p.relative_to(root).as_posix(): file_sha(p) for p in paths}


def generate():
    """Reuses declared stress archetypes: developer-visible, NOT a new holdout."""
    items, answers = [], []
    for replica in range(4):
        for n, (family, variant) in enumerate(SELECTION):
            body, expected, sources = scenario(family, variant, replica)
            # Explicit defaults and stable table order make content duplicates visible.
            body = ReviewRequest.model_validate(body).model_dump(mode='json', exclude_none=True)
            body['provider'] = 'template'
            identity = f'L{replica:02}-{n:02}'
            items.append({'id': identity, 'family': family, 'variant': variant,
                          'group_id': f'{family}-{replica:02}', 'input': body,
                          'input_sha256': digest(body)})
            answers.append({'id': identity, 'control': FAMILIES[family][1],
                            'expected': expected, 'permitted_sources': sorted(sources),
                            'probe_context': {'family': family, 'variant': variant},
                            'label_origin': 'developer_declared_by_construction'})
    return items, answers


def schedule(items):
    """Both LLM arms see each payload; order alternates, no warm-up generation."""
    return [(item['id'], arm) for n, item in enumerate(items)
            for arm in (('template', 'json', 'schema') if n % 2 == 0 else ('template', 'schema', 'json'))]
