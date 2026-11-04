"""Read-only verified research reports; never trains or downloads from an API request."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from .hospital import INITIAL_URL, normalized_awards, score_awards
from .pipeline import verify
from .source import digest


def general_report(root):
    root = Path(root)
    return verify(root, root / 'outputs/general_unsupervised_v1')


def bidcorpus_report(root):
    from .bidcorpus import verify as verify_text
    root = Path(root)
    return verify_text(root, root / 'outputs/bidcorpus_text_v1')


def literature_report(root):
    from literature_benchmark.pipeline import verify as verify_literature
    root = Path(root)
    return verify_literature(root, root / 'outputs/adbench_supervised_literature_v1')


def controls_report(root):
    from benchmark_controls.pipeline import verify as verify_controls
    root = Path(root)
    return verify_controls(root, root / 'outputs/adbench_controls_v1')


def prospective_report(root):
    from prospective_benchmark.pipeline import verify as verify_prospective
    root = Path(root)
    return verify_prospective(root, root / 'outputs/adbench_prospective_v1')


def sales_report(root):
    from sales_audit.service import sales_report as read
    return read(root)


def sales_cases(root, outcome, page, limit):
    from sales_audit.service import sales_cases as read
    return read(root, outcome, page, limit)


def sales_v2_report(root):
    from sales_audit_v2.service import sales_report as read
    return read(root)


def sales_v2_cases(root, outcome, page, limit, change):
    from sales_audit_v2.service import sales_cases as read
    return read(root, outcome, page, limit, change)


def sales_v2_explanation(root, source_row):
    from sales_audit_v2.explain import read_explanation
    from sales_audit_v2.narrative import read_evidence
    result = read_explanation(root, source_row)
    evidence = read_evidence(root, source_row)
    if abs(evidence['decision']['score'] - result['reconstructed_score']) > 1e-12:
        raise ValueError('Sales explanation and facts scores differ')
    return {**result, 'evidence': evidence}


def domain_report(root):
    from domain_benchmark.pipeline import verify as read
    return read(root)


def repeat_report(root):
    from repeat_benchmark.pipeline import verify as read
    return read(root)


def repeat_production_report(root):
    from repeat_benchmark.production import verify as read
    return read(root)


def matched_report(root):
    from matched_repeat.pipeline import verify as read
    return read(root)


def learner_report(root):
    from learner_benchmark.pipeline import verify as read
    return read(root)


def repeat_cases(root, cohort, outcome, page, limit):
    from repeat_benchmark.service import cases
    return cases(root, cohort, outcome, page, limit)


def repeat_explanation(root, cohort, identity):
    from repeat_benchmark.service import explanation
    return explanation(root, cohort, identity)


def hospital_report(root):
    root = Path(root)
    output = root / 'outputs/hospital_procurement_v1'
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    for name, checksum in report['code_sha256'].items():
        if digest(root / name) != checksum:
            raise ValueError('Hospital pilot code differs')
    source = report['source']
    if source['initial_url'] != INITIAL_URL:
        raise ValueError('Hospital source window differs')
    folder = root / 'data/hospital_procurement/nhs_2025_01'
    if json.loads((folder / 'snapshot.json').read_text(encoding='utf8')) != source:
        raise ValueError('Hospital snapshot metadata differs')
    releases = []
    for name, checksum in source['pages_sha256'].items():
        path = folder / name
        if path.parent != folder or digest(path) != checksum:
            raise ValueError('Hospital source hash differs')
        releases.extend(json.loads(path.read_text(encoding='utf8'))['releases'])
    rows, selected = normalized_awards(releases)
    scored, candidates = score_awards(rows)
    for name, expected in [('awards.json', rows), ('scored.json', scored), ('candidates.json', candidates)]:
        if json.loads((output / name).read_text(encoding='utf8')) != expected:
            raise ValueError('Hospital source evidence differs: ' + name)
    for key, expected in [('total_api_releases', len(releases)), ('nhs_hospital_releases', selected),
                          ('valid_unique_active_awards', len(rows)), ('scorable_awards', len(scored)), ('candidate_count', len(candidates))]:
        if report[key] != expected:
            raise ValueError('Hospital report count differs: ' + key)
    if report['labels_available'] or any(report[key] is not None for key in ('precision', 'recall', 'confirmed_frauds')):
        raise ValueError('Unlabelled procurement cannot claim fraud metrics')
    return {'report': report, 'candidates': candidates[:10]}


def router(root):
    from fastapi import APIRouter, HTTPException, Query, Path as PathParameter
    api = APIRouter(prefix='/api/research')
    from portable_invoices.service import router as portable_router
    api.include_router(portable_router(root))
    from joint_finance.service import router as joint_router
    api.include_router(joint_router(root))
    from joint_finance_v2.service import router as joint_v2_router
    api.include_router(joint_v2_router(root))
    from research_upgrades import router as upgrade_router
    api.include_router(upgrade_router(root))

    def serve(reader):
        try:
            return reader(root)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(503, 'Karşılaştırma paketi eksik veya doğrulanamadı: ' + str(exc)) from exc

    @api.get('/general-benchmark')
    def general():
        return serve(general_report)

    @api.get('/hospital-procurement')
    def hospital():
        return serve(hospital_report)

    @api.get('/bidcorpus')
    def bidcorpus():
        return serve(bidcorpus_report)

    @api.get('/literature-benchmark')
    def literature():
        return serve(literature_report)

    @api.get('/benchmark-controls')
    def controls():
        return serve(controls_report)

    @api.get('/prospective-benchmark')
    def prospective():
        return serve(prospective_report)

    @api.get('/domain-benchmark')
    def domain():
        return serve(domain_report)

    @api.get('/repeat-benchmark')
    def repeats():
        return serve(repeat_report)

    @api.get('/repeat-production-reference')
    def repeat_production():
        return serve(repeat_production_report)

    @api.get('/matched-repeat')
    def matched():
        return serve(matched_report)

    @api.get('/learner-benchmark')
    def learners():
        return serve(learner_report)

    @api.get('/finrca')
    def finrca():
        from finrca_benchmark.pipeline import verify as read
        return serve(read)

    @api.get('/dataset-readiness')
    def dataset_readiness():
        from research_sources.readiness import report as read
        return serve(read)

    @api.get('/finrca/cases')
    def finrca_cases(split: Literal['test', 'challenge_test'] = 'test',
                     outcome: Literal['all', 'flagged', 'fp', 'fn', 'wrong_type'] = 'flagged',
                     page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100)):
        from finrca_benchmark.service import cases as read
        return serve(lambda base: read(base, split, outcome, page, limit))

    @api.get('/finrca/explanation/{split}/{identity}')
    def finrca_reason(split: Literal['test', 'challenge_test'], identity: str = PathParameter(..., max_length=100)):
        from finrca_benchmark.service import explanation as read
        try:
            return serve(lambda base: read(base, split, identity))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/learner-benchmark/cases')
    def learner_rows(cohort: int = Query(2026101853, ge=1), point: Literal['precision92', 'pooled_recall95'] = 'precision92',
                     change: Literal['all', 'flagged', 'fp', 'fn', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp', 't2'] = 'flagged',
                     page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100)):
        from learner_benchmark.service import cases as read
        try:
            return serve(lambda base: read(base, cohort, point, change, page, limit))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/learner-benchmark/explanation/{cohort}/{identity}')
    def learner_reason(cohort: int = PathParameter(..., ge=1), identity: str = PathParameter(..., max_length=100),
                       point: Literal['precision92', 'pooled_recall95'] = 'precision92'):
        from learner_benchmark.service import explanation as read
        try:
            return serve(lambda base: read(base, cohort, identity, point))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/matched-repeat/cases')
    def matched_rows(cohort: int = Query(2026101841, ge=1),
                     change: Literal['all', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp', 'fp', 'fn', 't2'] = 'all',
                     page: int = Query(1, ge=1, le=10000), limit: int = Query(10, ge=1, le=100)):
        from matched_repeat.service import cases as read
        try:
            return serve(lambda base: read(base, cohort, change, page, limit))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/matched-repeat/explanation/{cohort}/{identity}')
    def matched_reason(cohort: int = PathParameter(..., ge=1), identity: str = PathParameter(..., max_length=100)):
        from matched_repeat.service import explanation as read
        try:
            return serve(lambda base: read(base, cohort, identity))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/repeat-benchmark/cases')
    def repeat_rows(cohort: int = Query(2026101831, ge=1), outcome: Literal['all', 'tp', 'fp', 'fn', 'tn'] = 'tp',
                    page: int = Query(1, ge=1, le=10000), limit: int = Query(20, ge=1, le=100)):
        try:
            return serve(lambda base: repeat_cases(base, cohort, outcome, page, limit))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/repeat-benchmark/explanation/{cohort}/{identity}')
    def repeat_reason(cohort: int = PathParameter(..., ge=1), identity: str = PathParameter(..., max_length=100)):
        try:
            return serve(lambda base: repeat_explanation(base, cohort, identity))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    @api.get('/sales-audit')
    def sales():
        return serve(sales_report)

    @api.get('/sales-audit/cases')
    def cases(outcome: Literal['all', 'tp', 'fp', 'fn', 'tn'] = 'all',
              page: int = Query(1, ge=1, le=10000), limit: int = Query(20, ge=1, le=100)):
        return serve(lambda base: sales_cases(base, outcome, page, limit))

    @api.get('/sales-audit-v2')
    def sales_v2():
        return serve(sales_v2_report)

    @api.get('/sales-audit-v2/cases')
    def cases_v2(outcome: Literal['all', 'tp', 'fp', 'fn', 'tn'] = 'all',
                 page: int = Query(1, ge=1, le=10000), limit: int = Query(20, ge=1, le=100),
                 change: Literal['all', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp'] = 'all'):
        return serve(lambda base: sales_v2_cases(base, outcome, page, limit, change))

    @api.get('/sales-audit-v2/explanation/{source_row}')
    def explanation(source_row: int = PathParameter(..., ge=1)):
        try:
            return serve(lambda base: sales_v2_explanation(base, source_row))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc

    return api
