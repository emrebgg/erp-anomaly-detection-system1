"""Evaluate only the completed human annotation column of a locked template."""
import argparse
from pathlib import Path
import pandas as pd
from finrca_benchmark.core import read, sha, write_once
from .common import output, verify_plan, checked
from .sampling import summarize_annotations


def evaluate(root, annotations, destination):
    root=Path(root).resolve(); folder=output(root)/'operations'
    verify_plan(root,folder)
    lock=read(folder/'prediction_lock.json'); checked(folder,lock['artifacts'])
    template=pd.read_csv(folder/'review_template.csv',keep_default_na=False)
    supplied=pd.read_csv(annotations,keep_default_na=False)
    if list(supplied)!=list(template) or len(supplied)!=len(template) or supplied.case_id.duplicated().any():
        raise ValueError('Preserve every sampled identity and all template columns')
    supplied=supplied.set_index('case_id').reindex(template.case_id).reset_index()
    immutable=[c for c in template if c!='annotation']
    pd.testing.assert_frame_equal(supplied[immutable],template[immutable],check_dtype=False,check_exact=True)
    result=summarize_annotations(supplied)
    result.update({'estimated':True,'policy':'calibrated_5pct','template_sha256':sha(folder/'review_template.csv'),
        'annotations_sha256':sha(annotations),'scope':'Design-based estimates from a completed stratified probability sample; no independent adjudication claim.',
        'uncertainty':'Point estimates only. No uncertainty interval or narrow guarantee is claimed.'})
    write_once(Path(destination),result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('annotations'); parser.add_argument('destination'); parser.add_argument('--root',default='.')
    args=parser.parse_args(); print(evaluate(args.root,args.annotations,args.destination))
