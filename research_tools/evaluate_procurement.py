"""Run with python -m research_tools.evaluate_procurement [--expert-pack]."""
import argparse
import json
from pathlib import Path
from procurement_legal.evaluation import REPORT, expert_packet, run_evaluation, read_set, fingerprint
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_legal.explanation import explain


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--expert-pack', action='store_true'); parser.add_argument('--llm-sample', action='store_true')
    args = parser.parse_args()
    report = run_evaluation(); REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    samples = []
    if args.llm_sample:
        cases, _ = read_set()
        for item in cases['items']:
            if item['id'] not in ('overprice', 'short-delivery', 'vuk-current'):
                continue
            analysis = analyze(ReviewRequest.model_validate(item['input']))
            samples.append({'case_id': item['id'], 'analysis_sha256': analysis['analysis_sha256'], 'explanation': explain(analysis, 'ollama')})
        path = Path('output/procurement-legal/llm-review-sample.json'); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'code_sha256': fingerprint(), 'semantic_validation': False, 'items': samples}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
        print('llm_sample', [s['explanation']['mode'] for s in samples], flush=True)
    if args.expert_pack:
        path = Path('output/procurement-legal/expert-review-pack.json'); path.parent.mkdir(parents=True, exist_ok=True)
        packet = expert_packet()
        for item in packet['items']:
            item['llm_draft'] = next((s['explanation'] for s in samples if s['case_id'] == item['case_id']), None)
        path.write_text(json.dumps(packet, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: report[k] for k in ('kind', 'cases', 'llm_reasoning')}, ensure_ascii=False))
    for key in ('operational_controls', 'legal_reference_policy'):
        print(key, report[key]['passed'], '/', report[key]['checks'])
    return 0 if all(report[k]['passed'] == report[k]['checks'] for k in ('operational_controls', 'legal_reference_policy')) else 1


if __name__ == '__main__':
    raise SystemExit(main())
