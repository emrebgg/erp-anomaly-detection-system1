"""Offline replay of one explicitly pinned, superseded condition pilot."""
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from payables_system2.protocol import digest

PLAN = '12968c2701387bf1542bcb121285d455be54096a404ed7b3590c41035972e1c9'
FILES = {'graph':'research_tools/procurement_condition_graph.py',
    'cases':'research_tools/procurement_condition_cases.py',
    'sources':'research_tools/procurement_statute_cases.py',
    'shared_validator':'research_tools/procurement_statute_reasoning.py',
    'transport':'research_tools/procurement_source_review.py',
    'client':'payables_system2/client.py','protocol':'payables_system2/protocol.py',
    'runner':'research_tools/procurement_condition_study.py'}
RUNNER = '''
import sys,json
sys.path.insert(0,sys.argv[1]);sys.path.append(sys.argv[2])
from research_tools.procurement_condition_study import report
print(json.dumps(report(sys.argv[3]),ensure_ascii=True,allow_nan=False))
'''


def replay(folder):
    folder=Path(folder).resolve();plan=json.loads((folder/'plan.json').read_text(encoding='utf8'))
    if plan.pop('plan_sha256')!=PLAN or digest(plan)!=PLAN or set(plan['frozen_modules'])!=set(FILES):
        raise ValueError('unsupported_condition_pilot')
    with TemporaryDirectory(prefix='frozen-condition-pilot-') as directory:
        root=Path(directory)
        for package in ('research_tools','payables_system2'):
            (root/package).mkdir();(root/package/'__init__.py').write_text('',encoding='utf8')
        for name,destination in FILES.items():
            raw=(folder/(name+'-frozen.py')).read_bytes()
            if sha256(raw).hexdigest()!=plan['frozen_modules'][name]:raise ValueError('condition_pilot_code_changed')
            (root/destination).write_bytes(raw)
        result=subprocess.run([sys.executable,'-I','-c',RUNNER,str(root),str(Path(__file__).resolve().parents[1]),str(folder)],
            cwd=root,capture_output=True,encoding='ascii',timeout=90,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if result.returncode:raise ValueError('condition_pilot_replay_unavailable')
    value=json.loads(result.stdout)
    if value.get('plan_sha256')!=PLAN:raise ValueError('condition_pilot_replay_result')
    return value


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=replay(args.folder);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps([{k:v for k,v in a.items() if k!='rows'} for a in result['arms']]))
