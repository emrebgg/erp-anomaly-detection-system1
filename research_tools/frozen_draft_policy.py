"""Replay only a known, sealed draft policy; never execute an input plan's code."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from procurement_desktop import history

RUNNER = '''
import json,sys
sys.path.insert(0,sys.argv[1])
from procurement_reasoning.drafts import validate_prose
rows=[]
for item in json.load(sys.stdin):
    try:
        validate_prose(item['raw'],item['context'])
        rows.append({'valid':True})
    except ValueError as exc:
        rows.append({'valid':False,'failure_code':str(exc)})
print(json.dumps(rows,ensure_ascii=True))
'''


def validate_many(items, policy_hash):
    raw = history.verified_archive((history.RUNTIME_LEGACY_ENGINE, history.V6_CORPUS))
    with ZipFile(BytesIO(raw)) as archive:
        if sha256(archive.read('procurement_reasoning/drafts.py')).hexdigest() != policy_hash:
            raise ValueError('unsupported_frozen_draft_policy')
        with TemporaryDirectory(prefix='frozen-draft-policy-') as directory:
            root = Path(directory).resolve()
            if any(not (root/m.filename).resolve().is_relative_to(root) for m in archive.infolist()):
                raise ValueError('frozen_policy_path')
            archive.extractall(root)
            response = subprocess.run([sys.executable, '-I', '-c', RUNNER, str(root)],
                input=json.dumps(items, ensure_ascii=True, allow_nan=False), capture_output=True,
                encoding='ascii', cwd=root, timeout=45,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    if response.returncode:
        raise ValueError('frozen_policy_unavailable')
    values = json.loads(response.stdout)
    if type(values) is not list or len(values) != len(items) or any(type(v.get('valid')) is not bool for v in values):
        raise ValueError('frozen_policy_response')
    return values
