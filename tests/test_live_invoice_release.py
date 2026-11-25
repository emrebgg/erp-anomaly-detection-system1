import shutil
from pathlib import Path

import pytest
from research_tools import build_local_release as release

ROOT = Path(__file__).resolve().parents[1]


def test_bulk_sample_copy_cannot_bypass_library_license_admission(tmp_path, monkeypatch):
    source = tmp_path/'source/procurement_desktop/datasets'
    (source/'library').mkdir(parents=True)
    (source/'library/unverified-input.json').write_text('restricted input', encoding='utf-8')
    (source/'bpi2019_sample.json').write_text('public sample', encoding='utf-8')
    destination = tmp_path/'bundle'; destination.mkdir()
    monkeypatch.setattr(release, 'ROOT', tmp_path/'source')
    release.copy_public_samples(destination)
    assert (destination/'procurement_desktop/datasets/bpi2019_sample.json').is_file()
    assert not (destination/'procurement_desktop/datasets/library').exists()


def test_portable_model_verification_rejects_modified_weights_and_feature_code(tmp_path):
    target = tmp_path/'bundle'
    shutil.copytree(ROOT/'procurement_desktop/datasets/live-invoices', target/'procurement_desktop/datasets/live-invoices')
    for name in ('procurement_desktop/live_invoice_model.py', 'procurement_desktop/live_invoices.py',
                 'invoice_benchmark/features.py', 'invoice_benchmark/pair_features_v2.py'):
        path = target/name; path.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT/name, path)
    assert release.verify_live_model(target)['native_catboost_required'] is False
    blob = target/'procurement_desktop/datasets/live-invoices/model.json.gz'; original = blob.read_bytes()
    blob.write_bytes(original+b'changed')
    with pytest.raises(ValueError, match='weights'): release.verify_live_model(target)
    blob.write_bytes(original)
    feature = target/'invoice_benchmark/features.py'; feature.write_bytes(feature.read_bytes()+b'\n# changed\n')
    with pytest.raises(ValueError, match='feature'): release.verify_live_model(target)
