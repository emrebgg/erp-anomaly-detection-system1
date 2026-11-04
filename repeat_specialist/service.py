"""Read-only access to verified research results; never trains or predicts."""
from pathlib import Path

from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse

from finrca_benchmark.core import read
from . import core
from .pipeline import verify
from .presentation import budget_views


def load_report(root):
    verify(root)
    report=read(Path(root)/'docs/benchmarks'/core.VERSION/'report.json')
    if (report['version']!=core.VERSION or report['synthetic'] is not True or report['legal_validation'] is not False
            or report['real_hospital_validated'] is not False or report['expert_validated'] is not False
            or report['acceptance']['production_promoted'] is not False):
        raise ValueError('unsupported_research_claim')
    return report


def summary(root):
    report=load_report(root); frozen=read(Path(root)/'outputs'/core.VERSION/'freeze.json')
    new=[v for k,v in frozen['fits'].items() if k.startswith('binary_')]
    return {k:report[k] for k in ('version','generated_at','unique_test_rows','unique_repeat_cases','training_rows',
            'synthetic','legal_validation','real_hospital_validated','expert_validated','profiles','contrasts','acceptance')}|{
        'new_models':len(new),'reused_models':len(frozen['fits'])-len(new),
        'new_feasible_models':sum(v['operating_point']['feasible'] for v in new),
        'test_worlds':len(report['worlds']),'training_seeds':len(core.SEEDS),'budgets':budget_views(report)}


def router(root):
    root=Path(root).resolve(); api=APIRouter(prefix='/api/repeat-specialist',tags=['Repeat specialist research'])
    @api.get('/summary')
    def get_summary():
        try: return summary(root)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
            raise HTTPException(503,'Model karşılaştırmasının dosyaları veya sürümü doğrulanamadı.') from exc
    @api.get('/report')
    def download_report():
        try: load_report(root)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
            raise HTTPException(503,'Model karşılaştırmasının dosyaları veya sürümü doğrulanamadı.') from exc
        return FileResponse(root/'docs/benchmarks'/core.VERSION/'report.json',media_type='application/json',filename='mukerrer-fatura-model-deneyi.json')
    return api
