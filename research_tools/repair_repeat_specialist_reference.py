"""One pre-test metadata compatibility repair; no refit, retuning or new data."""
from pathlib import Path
import shutil

from finrca_benchmark.core import read,sha,write_once
from payables_model import pipeline as v1
from payables_model_v3 import pipeline as previous
from repeat_specialist import core,pipeline

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'outputs'/core.VERSION; old=ROOT/'outputs/repeat_specialist_v1_attempt1'
    if out.exists() or not old.exists(): raise ValueError('explicit_preserved_attempt_required')
    plan=read(old/'plan.json')
    if (old/'freeze.json').exists() or (old/'prediction_lock.json').exists(): raise ValueError('repair_only_before_freeze_and_tests')
    if sorted(p.name for p in (old/'worlds').iterdir())!=[f'synb2b_{s}' for s in core.CALIBRATION]: raise ValueError('only_original_calibration_worlds_allowed')
    v1.check_files(ROOT,plan['source_sha256'])
    for name,expected in plan['code_sha256'].items():
        path=old/'source_snapshot'/Path(name).name if name in pipeline.OWN_CODE else ROOT/name
        if sha(path)!=expected: raise ValueError('original_source_snapshot_mismatch')
        if name in pipeline.OWN_CODE and name!='repeat_specialist/pipeline.py' and sha(ROOT/name)!=expected:
            raise ValueError('unrelated_experiment_code_changed')
    original=(old/'source_snapshot/pipeline.py').read_text(encoding='utf-8')
    before="        previous.load(root,info); reused[f'reference_v1_hgb_{seed}']=info"
    after="        model=previous.load(root,info)\n        if list(map(int,model.classes_))!=list(range(6)): raise ValueError('legacy_reference_class_order_mismatch')\n        info['classes']=list(range(6)); reused[f'reference_v1_hgb_{seed}']=info"
    if original.replace(before,after)!=(ROOT/'repeat_specialist/pipeline.py').read_text(encoding='utf-8'):
        raise ValueError('repair_must_only_add_verified_reference_class_metadata')
    plan['code_sha256']={**plan['code_sha256'],**{name:sha(ROOT/name) for name in pipeline.OWN_CODE}}
    for seed in core.SEEDS:
        info=plan['reused'][f'reference_v1_hgb_{seed}']; model=previous.load(ROOT,info)
        if list(map(int,model.classes_))!=list(range(6)): raise ValueError('reference_native_class_order_mismatch')
        info['classes']=list(range(6))
    origin_files=[old/'plan.json',old/'failure.json',*sorted((old/'source_snapshot').glob('*.py')),
                  *sorted((old/'fits').glob('*.json')),*sorted((old/'models').iterdir())]
    for seed in core.CALIBRATION:
        origin_files.extend(sorted((old/'worlds'/f'synb2b_{seed}').iterdir()))
        origin_files.extend(sorted((old/'matrices'/str(seed)).iterdir()))
    plan['source_sha256'].update({p.relative_to(ROOT).as_posix():sha(p) for p in origin_files})
    plan['compatibility_repair']={'original_plan_sha256':sha(old/'plan.json'),
        'reason':'Legacy V1 metadata omitted native class list; explicitly checked full six-class order.',
        'models_refit':False,'calibration_regenerated':False,'parameters_changed':False,'test_worlds_generated':0,
        'calibration_results_previously_seen':True,'scope':'Only metadata compatibility. Null/infeasible thresholds and failed outcome remain admissible; no relaxed gate.'}
    write_once(out/'plan.json',plan)
    for name,_,_ in core.fits():
        info=read(old/'fits'/f'{name}.json'); source=old/'models'/Path(info['path']).name
        if sha(source)!=info['model_sha256'] or info['plan_sha256']!=sha(old/'plan.json'): raise ValueError('carried_fit_mismatch')
        target=ROOT/info['path']; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,target)
        info['original_plan_sha256']=info['plan_sha256']; info['plan_sha256']=sha(out/'plan.json')
        write_once(out/'fits'/f'{name}.json',info)
    pipeline.lock_models(ROOT)
    for seed in core.CALIBRATION:
        origin=old/'worlds'/f'synb2b_{seed}'; dest=out/'worlds'/origin.name
        record=read(origin/'generation.json'); v1.check_files(origin,record['files']); dest.mkdir(parents=True)
        for filename in record['files']: shutil.copyfile(origin/filename,dest/filename)
        record.update(original_generation_sha256=sha(origin/'generation.json'),plan_sha256=sha(out/'plan.json'),models_lock_sha256=sha(out/'models_lock.json'))
        write_once(dest/'generation.json',record)
        src=old/'matrices'/str(seed); dst=out/'matrices'/str(seed); dst.mkdir(parents=True)
        matrix=read(src/'matrix.json')
        if sha(src/'features.parquet')!=matrix['sha256']: raise ValueError('carried_matrix_mismatch')
        shutil.copyfile(src/'features.parquet',dst/'features.parquet')
        matrix.update(original_matrix_sha256=sha(src/'matrix.json'),generation_sha256=sha(dest/'generation.json'))
        write_once(dst/'matrix.json',matrix)
    print('Carried six unchanged models and three unchanged calibration worlds; reference metadata repaired',flush=True)


if __name__=='__main__': main()
