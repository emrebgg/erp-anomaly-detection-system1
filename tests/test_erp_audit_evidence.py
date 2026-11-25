"""Audit proof hashes survive working copies and Git source exports."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = 'docs/benchmarks/erp_comprehensive_audit_v1'


def verify(read):
    manifest = json.loads(read('artifact-manifest.json'))
    assert manifest['legal_validation'] is False and manifest['semantic_validation'] is False
    for name, expected in manifest['files'].items():
        assert Path(name).name == name
        assert sha256(read(name)).hexdigest() == expected, name
    validation = json.loads(read('process-prose-validation.json'))
    assert sha256(read(validation['junit_file'])).hexdigest() == validation['junit_sha256']


def test_working_copy_proofs_match_declared_bytes():
    verify(lambda name: (ROOT / DIRECTORY / name).read_bytes())


def test_git_archive_preserves_the_same_proof_bytes():
    git = shutil.which('git')
    if not git:
        pytest.skip('Git export check requires a source checkout')
    probe = subprocess.run([git, '-C', str(ROOT), 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if probe.returncode or Path(probe.stdout.strip()).resolve() != ROOT:
        pytest.skip('Git export check requires this source checkout')
    exported = subprocess.run([git, '-C', str(ROOT), 'archive', '--format=zip', 'HEAD', DIRECTORY],
                              check=True, capture_output=True)
    with ZipFile(BytesIO(exported.stdout)) as archive:
        verify(lambda name: archive.read(DIRECTORY + '/' + name))
