"""Only published, integrity-checked results; viewing never initiates LLM calls."""
from pathlib import Path
import re

from fastapi import APIRouter, HTTPException

from . import VERSION
from .pipeline import read, sha


def reports(root):
    folder = Path(root)/'docs'/'benchmarks'/VERSION
    if not (folder/'index.json').exists():
        return {'version': VERSION, 'status': 'not_run', 'reports': []}
    index = read(folder/'index.json')
    if index.get('version') != VERSION:
        raise ValueError('Unknown result version')
    result = []
    for item in index['reports']:
        if not re.fullmatch(r'[a-zA-Z0-9_-]+\.json', item['file']):
            raise ValueError('Invalid publication name')
        path = folder/item['file']
        if sha(path) != item['sha256']:
            raise ValueError('Published result changed')
        report = read(path)
        if report.get('version') != VERSION or report.get('population_exact_llm') is not False:
            raise ValueError('Invalid result scope')
        result.append(report)
    return {'version': VERSION, 'status': 'available', 'reports': result}


def router(root):
    api = APIRouter(prefix='/api/payables-system2')

    @api.get('/reports')
    def published():
        try:
            return reports(root)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(503, 'System 2 sonuçları doğrulanamadı.') from exc

    return api
