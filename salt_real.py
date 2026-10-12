"""Prepare/verify the pinned genuine sales dataset and the frozen System 1 run."""
from pathlib import Path
import json

from salt_audit.integrity import verify_run
from salt_audit.pipeline import run


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    run(root)
    manifest, report = verify_run(root)
    print(json.dumps({'analysis_id': manifest['analysis_id'], 'population': report['population'],
                      'candidate_count': report['candidate_count'],
                      'model_unchanged_after_scoring': report['model_unchanged_after_scoring'],
                      'real_precision': None, 'real_recall': None}, indent=2))
