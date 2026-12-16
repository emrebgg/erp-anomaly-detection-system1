"""Expert validation study tooling for LLM/RAG explanations (no model calls).

Usage::

    python research_tools/expert_validation_v1.py build      # sample, booklets, form, key
    python research_tools/expert_validation_v1.py screen     # semantic screen + planted-error benchmark
    python research_tools/expert_validation_v1.py score FORM1.xlsx FORM2.xlsx [...]

``build`` and ``screen`` are deterministic and only read evidence already in
``docs/benchmarks``. ``score`` needs the experts' returned forms.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from explanation_validation import VERSION  # noqa: E402
from explanation_validation.harvest import harvest  # noqa: E402
from explanation_validation.mutations import ERROR_CLASSES, EXPECTED_FLAG, VARIANTS, mutate  # noqa: E402
from explanation_validation.screen import (LOW_GROUNDING_THRESHOLD, SCREEN_VERSION,  # noqa: E402
                                           SENTENCE_UNSUPPORTED_THRESHOLD, WEAK_SUPPORT_THRESHOLD, screen)

OUT = ROOT / 'docs/benchmarks/expert_validation_v1'


def _dump(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def cmd_build(_args) -> None:
    from explanation_validation.sample_set import booklet, build, write_form

    OUT.mkdir(parents=True, exist_ok=True)
    sample, key = build()
    _dump(OUT / 'sample_set.json', sample)
    _dump(OUT / 'answer_key.json', key)
    (OUT / 'rater_booklet_phase_A.md').write_text(booklet(sample, 'A'), encoding='utf-8')
    (OUT / 'rater_booklet_phase_B.md').write_text(booklet(sample, 'B'), encoding='utf-8')
    write_form(sample, OUT / 'rater_form.xlsx')
    print(json.dumps({'items': sample['item_count'], 'strata': key['strata_counts'],
                      'sample_sha256': sample['sample_sha256']}, ensure_ascii=False))


def run_screen() -> dict:
    drafts = harvest()
    real = []
    for d in drafts:
        r = screen(d['packet'], d['output'])
        real.append({'draft_id': d['draft_id'], 'policy_version': d['policy_version'], 'control': d['control'],
                     'model': d['model'], 'status': r['status'], 'flag_codes': r['flag_codes'], 'flags': r['flags'],
                     'metrics': r['metrics'], 'evidence_files': d['evidence_files']})
    planted = defaultdict(lambda: {'applicable': 0, 'expected_flag_hit': 0, 'any_new_flag': 0})
    for d in drafts:
        base = set(screen(d['packet'], d['output'])['flag_codes'])
        for ec in ERROR_CLASSES:
            for v in range(len(VARIANTS.get(ec, (None,)))):
                m = mutate(d['packet'], d['output'], ec, v)
                if m is None:
                    continue
                codes = set(screen(d['packet'], m)['flag_codes'])
                row = planted[f'{ec}#{v}']
                row['applicable'] += 1
                row['expected_flag_hit'] += EXPECTED_FLAG[ec] in codes
                row['any_new_flag'] += bool(codes - base)
    planted_rows = []
    for k, v in sorted(planted.items()):
        ec, var = k.split('#')
        planted_rows.append({'error_class': ec, 'variant': int(var), 'role': 'development' if var == '0' else 'held_out',
                             'expected_flag': EXPECTED_FLAG[ec], **v,
                             'expected_flag_recall': round(v['expected_flag_hit'] / v['applicable'], 4),
                             'any_new_flag_recall': round(v['any_new_flag'] / v['applicable'], 4)})
    flag_counts = defaultdict(int)
    for r in real:
        for c in r['flag_codes']:
            flag_counts[c] += 1
    by_version = defaultdict(lambda: {'drafts': 0, 'flagged': 0})
    for r in real:
        by_version[r['policy_version']]['drafts'] += 1
        by_version[r['policy_version']]['flagged'] += r['status'] == 'needs_attention'
    return {
        'version': VERSION,
        'screen_version': SCREEN_VERSION,
        'executed_at': datetime.now(timezone.utc).isoformat(),
        'thresholds': {'low_grounding': LOW_GROUNDING_THRESHOLD, 'weak_source_support': WEAK_SUPPORT_THRESHOLD,
                       'unsupported_sentence': SENTENCE_UNSUPPORTED_THRESHOLD},
        'new_model_calls': 0,
        'real_drafts': len(real),
        'real_drafts_flagged': sum(r['status'] == 'needs_attention' for r in real),
        'flag_counts': dict(sorted(flag_counts.items())),
        'by_policy_version': dict(sorted(by_version.items())),
        'planted_benchmark': planted_rows,
        'drafts': real,
        'semantic_validation': False,
        'legal_validation': False,
        'expert_evaluation_performed': False,
    }


def cmd_screen(_args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    result = run_screen()
    _dump(OUT / 'semantic_screen_results.json', result)
    print(json.dumps({k: result[k] for k in ('real_drafts', 'real_drafts_flagged', 'flag_counts')}, ensure_ascii=False))
    for row in result['planted_benchmark']:
        print(f"{row['error_class']:<17} v{row['variant']} ({row['role']:<11}) "
              f"{row['expected_flag_hit']}/{row['applicable']} beklenen bayrak, "
              f"{row['any_new_flag']}/{row['applicable']} herhangi yeni bayrak")


def cmd_score(args) -> None:
    from explanation_validation.scoring import load_forms, score

    key = json.loads((OUT / 'answer_key.json').read_text(encoding='utf-8'))
    report = score(load_forms(args.forms), key)
    target = Path(args.out) if args.out else OUT / 'expert_scores.json'
    _dump(target, report)
    print('WROTE', target)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('build').set_defaults(func=cmd_build)
    sub.add_parser('screen').set_defaults(func=cmd_screen)
    s = sub.add_parser('score')
    s.add_argument('forms', nargs='+')
    s.add_argument('--out')
    s.set_defaults(func=cmd_score)
    args = p.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
