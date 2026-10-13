import sys

import joblib

from procurement.broad_runner import legacy_entrypoint_classes
from procurement.sequence import TransitionSurprisal


def test_legacy_main_pickle_resolves_without_changing_file_or_namespace(tmp_path, monkeypatch):
    module = sys.modules["__main__"]
    placeholder = type("TransitionSurprisal", (), {"__module__": "__main__"})
    monkeypatch.setattr(module, "TransitionSurprisal", placeholder, raising=False)
    model = placeholder()
    model.alpha = .5
    path = tmp_path / "historical.joblib"
    joblib.dump(model, path)
    original = path.read_bytes()
    with legacy_entrypoint_classes():
        restored = joblib.load(path)
        assert type(restored) is TransitionSurprisal
        assert restored.alpha == .5
    assert module.TransitionSurprisal is placeholder
    assert path.read_bytes() == original
