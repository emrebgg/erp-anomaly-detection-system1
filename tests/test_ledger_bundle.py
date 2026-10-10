import joblib
import pytest
from ledger_benchmark.advanced import save_bundle


def test_interrupted_bundle_write_keeps_previous_complete_model(tmp_path,monkeypatch):
    path=tmp_path/'models.joblib'
    joblib.dump({'version':'previous'},path)
    def interrupted(bundle,temporary):
        temporary.write_bytes(b'incomplete')
        raise OSError('interrupted disk write')
    monkeypatch.setattr('ledger_benchmark.advanced.joblib.dump',interrupted)
    with pytest.raises(OSError):
        save_bundle({'version':'new'},path)
    assert joblib.load(path)=={'version':'previous'}


def test_completed_bundle_replaces_old_file_without_leftover_partial(tmp_path):
    path=tmp_path/'models.joblib'
    save_bundle({'version':'new'},path)
    assert joblib.load(path)=={'version':'new'}
    assert not path.with_name('models.joblib.partial').exists()
