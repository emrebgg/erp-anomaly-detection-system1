import os
from pathlib import Path
import subprocess
import sys

import pytest

from procurement_desktop.instance_lock import single_instance


def test_same_folder_cannot_be_locked_twice_but_other_folders_work(tmp_path):
    folder = tmp_path/'records'
    with single_instance(folder):
        with pytest.raises(RuntimeError, match='zaten açık'):
            with single_instance(folder):
                pytest.fail('second server accepted')
        with single_instance(tmp_path/'other'):
            pass
    with single_instance(folder):
        pass


def test_exception_releases_the_operating_system_lock(tmp_path):
    with pytest.raises(ValueError):
        with single_instance(tmp_path):
            raise ValueError('interrupted launch')
    with single_instance(tmp_path):
        pass


def test_another_process_is_blocked_and_can_acquire_after_release(tmp_path):
    script = ('from pathlib import Path; import sys; '
              'from procurement_desktop.instance_lock import single_instance; '
              'guard=single_instance(Path(sys.argv[1])); guard.__enter__(); guard.__exit__(None,None,None)')
    command = [sys.executable, '-c', script, str(tmp_path)]
    environment = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
    with single_instance(tmp_path):
        result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], env=environment,
                                capture_output=True, text=True, encoding='utf-8', timeout=15)
        assert result.returncode != 0 and 'zaten açık' in result.stderr
    assert subprocess.run(command, capture_output=True, timeout=15).returncode == 0
