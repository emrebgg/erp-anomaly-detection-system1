"""Replay the registered November pilot with its sealed 1.12.0 policy, offline."""
import argparse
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

PLAN = '0a4897cb9228fb22fcd423415e635bd6dd0c5522d69766467d607cc6db25b3b1'
PILOT = 'ec80dbad2c3044c2b99d78fc8e37c3e54ec64443594723cf6b28567489c3a488'
POLICY = '12d54e78dcb5566e2af7c4036b5465cc62014bc259a163e288dab24876ffb656'
RUNNER = '''
import sys,json,runpy
from pathlib import Path
sys.path.insert(0,sys.argv[1])
sys.path.append(sys.argv[2])
module=runpy.run_path(sys.argv[3],run_name='research_tools._sealed_clause_pilot')
result=module['report'](Path(sys.argv[4]))
print(json.dumps(result,ensure_ascii=True,allow_nan=False))
'''


def replay(folder):
    folder = Path(folder).resolve()
    workspace = Path(__file__).resolve().parents[1]
    pilot = folder/'pilot-frozen.py'
    plan = json.loads((folder/'plan.json').read_text(encoding='utf8'))
    if plan.get('plan_sha256') != PLAN or sha256(pilot.read_bytes()).hexdigest() != PILOT:
        raise ValueError('unsupported_clause_pilot')
    raw = history.verified_archive((history.GEMMA_LEGACY_ENGINE, history.V6_CORPUS))
    with TemporaryDirectory(prefix='sealed-clause-pilot-') as directory:
        root = Path(directory).resolve()
        with ZipFile(BytesIO(raw)) as archive:
            if sha256(archive.read('procurement_reasoning/drafts.py')).hexdigest() != POLICY:
                raise ValueError('clause_pilot_policy')
            if any(not (root/m.filename).resolve().is_relative_to(root) for m in archive.infolist()):
                raise ValueError('clause_pilot_path')
            archive.extractall(root)
        response = subprocess.run([sys.executable, '-I', '-c', RUNNER, str(root), str(workspace), str(pilot), str(folder)],
            capture_output=True, encoding='ascii', cwd=root, timeout=90,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        if response.returncode:
            raise ValueError('clause_pilot_replay_unavailable')
    result = json.loads(response.stdout)
    if result.get('plan_sha256') != PLAN or len(result.get('rows', [])) != 12:
        raise ValueError('clause_pilot_replay_result')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = replay(args.folder)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps(result['arms']))
