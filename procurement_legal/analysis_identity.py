"""Content identity for the implementation that produced an analysis."""
from pathlib import Path
import hashlib
import json


def engine_fingerprint():
    root = Path(__file__).resolve().parents[1]
    paths = [p for p in Path(__file__).parent.glob('*.py') if p.name != 'evaluation_release.py']
    # Module calculations, source definitions and selection transports all bind a saved review.
    for package in ('procurement_reasoning', 'procurement_grounding', 'procurement_tender',
                    'procurement_contract', 'procurement_payment', 'procurement_budget',
                    'procurement_rag', 'procurement_process'):
        paths.extend(p for p in (root/package).glob('*.py') if p.name not in ('service.py', 'study.py', 'study_data.py'))
        registry = root/package/'source_registry.json'
        if registry.is_file(): paths.append(registry)
    paths += [root/'procurement_desktop/reasoning.py', root/'procurement_desktop/batching.py',
              root/'payables_system2/protocol.py', root/'payables_system2/client.py']
    files = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
