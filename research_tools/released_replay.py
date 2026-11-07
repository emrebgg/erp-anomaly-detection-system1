"""Replay selected old research receipts with the byte-pinned 1.19 engine."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from procurement_desktop.history import verified_archive, RAG_PROCESS_V119_ENGINE, V7_CORPUS

MODULES={'research_tools.verify_procurement_process_receipt','research_tools.verify_procurement_process_rag'}
RUNNER='''
import importlib,json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
sys.path.append(sys.argv[2])
from procurement_legal.analysis_identity import engine_fingerprint
if engine_fingerprint()!=sys.argv[5]:raise ValueError('released_engine_changed')
module=importlib.import_module(sys.argv[3])
if not Path(module.__file__).resolve().is_relative_to(Path(sys.argv[2]).resolve()):raise ValueError('verifier_import_changed')
print(json.dumps(module.verify(Path(sys.argv[4])),ensure_ascii=True,allow_nan=False))
'''


def replay_v119(module,folder):
    if module not in MODULES:raise ValueError('unsupported_research_replay')
    raw=verified_archive((RAG_PROCESS_V119_ENGINE,V7_CORPUS));repo=Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix='research-v119-') as temporary:
        root=Path(temporary).resolve()
        with ZipFile(BytesIO(raw)) as archive:
            members=archive.infolist()
            if len({m.filename for m in members})!=len(members) or sum(m.file_size for m in members)>32*1024*1024:raise ValueError('released_archive_shape')
            if any(not (root/m.filename).resolve().is_relative_to(root) for m in members):raise ValueError('released_archive_path')
            archive.extractall(root)
        child=subprocess.run([sys.executable,'-I','-c',RUNNER,str(root),str(repo),module,str(Path(folder).resolve()),RAG_PROCESS_V119_ENGINE],
            cwd=root,capture_output=True,encoding='ascii',timeout=120,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if child.returncode:raise ValueError('released_research_replay_failed: '+child.stderr[-1200:])
        return json.loads(child.stdout)
