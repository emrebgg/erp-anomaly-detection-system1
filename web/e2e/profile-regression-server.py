"""Isolated UI regression server with fixture responses, never a real model.

Run from the repository root. Use only with smoke-full-upload-flow.cjs and
PROCUREMENT_E2E_PROVIDER=fixture; these responses are not model-quality evidence.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import uvicorn
import procurement_desktop.app as application
from procurement_legal.explanation import MODEL
from tests.test_procurement_rag_rationales import FakeClient as RecordFixture
from tests.test_procurement_process_rag import FakeClient as ProcessFixture


class FixtureClient:
    mutation = None
    calls = []

    def __init__(self, settings):
        pass

    def verify_free(self):
        return {'provider': 'ollama', 'model': MODEL, 'model_digest': 'a' * 64}

    def request(self, method, path, **kwargs):
        context = json.loads(kwargs['json']['messages'][1]['content'])
        fixture = ProcessFixture if 'reasoning_mode' in context else RecordFixture
        return fixture.request(self, method, path, **kwargs)

    def close(self):
        pass


if __name__ == '__main__':
    folder = (ROOT / sys.argv[1]).resolve()
    if not folder.is_relative_to(ROOT / 'output/tests') or folder.exists():
        raise ValueError('Use a new isolated output/tests directory')
    application.local_model_client = FixtureClient
    uvicorn.run(application.create_app(folder=folder), host='127.0.0.1', port=8794)
