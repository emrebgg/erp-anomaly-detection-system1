"""Synthetic tests for clean-checkout ERPsim account-v2 preparation."""
import hashlib
import json
from pathlib import Path

import pytest

import prepare_erpsim_account as prepare_module


TARGETS = {
    "outputs/erpsim_advanced/benchmark.json": "advanced_benchmark.json",
    "outputs/erpsim_context_v1_utf8/report.json": "context_report.json",
    "outputs/erpsim_context_v1_utf8/manifest.json": "context_manifest.json",
}


def _fixture(tmp_path):
    root = tmp_path / "checkout"
    parents = root / "docs" / "benchmarks" / "erpsim_account_v2" / "parents"
    parents.mkdir(parents=True)
    records = []
    for target, source in TARGETS.items():
        content = ("synthetic parent metadata: " + source + "\n").encode("utf-8")
        (parents / source).write_bytes(content)
        records.append({"target": target, "file": source,
                        "sha256": hashlib.sha256(content).hexdigest()})
    registry = parents / "parents.json"
    registry.write_text(json.dumps({"schema_version": 1, "files": records}), encoding="utf-8")
    return root, parents, registry, records


def test_distributed_parent_metadata_matches_its_registered_hashes():
    root = Path(__file__).resolve().parents[1]
    records = prepare_module._load_registry(root)
    for record in records:
        source = root / prepare_module.REGISTRY.parent / record["file"]
        assert hashlib.sha256(source.read_bytes()).hexdigest() == record["sha256"]


def test_prepare_verifies_and_copies_only_whitelisted_parent_metadata(tmp_path, monkeypatch):
    root, parents, registry, records = _fixture(tmp_path)
    obtained = []
    monkeypatch.setattr(prepare_module, "obtain", lambda path: obtained.append(path))

    result = prepare_module.prepare(root)

    assert obtained == [root.resolve()]
    assert set(result["copied_targets"]) == set(TARGETS)
    for record in records:
        destination = root / record["target"]
        assert hashlib.sha256(destination.read_bytes()).hexdigest() == record["sha256"]
    marker = json.loads((root / "outputs" / "erpsim_parent_metadata.json").read_text(encoding="utf-8"))
    assert marker["status"].startswith("metadata_only_prior_comparisons")
    assert set(marker["copied_targets"]) == set(TARGETS)
    assert not list(root.rglob("*.joblib"))


def test_prepare_checks_every_source_hash_before_copying_or_obtaining(tmp_path, monkeypatch):
    root, parents, registry, records = _fixture(tmp_path)
    (parents / records[-1]["file"]).write_text("tampered metadata\n", encoding="utf-8")
    obtained = []
    monkeypatch.setattr(prepare_module, "obtain", lambda path: obtained.append(path))

    with pytest.raises(ValueError, match="source is missing or differs"):
        prepare_module.prepare(root)

    assert obtained == []
    assert not any((root / record["target"]).exists() for record in records)


def test_prepare_preserves_matching_targets_and_does_not_create_copy_marker(tmp_path, monkeypatch):
    root, _parents, _registry, records = _fixture(tmp_path)
    for record in records:
        path = root / record["target"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((root / "docs" / "benchmarks" / "erpsim_account_v2" / "parents" / record["file"]).read_bytes())
    before = {record["target"]: (root / record["target"]).read_bytes() for record in records}
    obtained = []
    monkeypatch.setattr(prepare_module, "obtain", lambda path: obtained.append(path))

    result = prepare_module.prepare(root)

    assert obtained == [root.resolve()]
    assert result["copied_targets"] == []
    assert {record["target"]: (root / record["target"]).read_bytes() for record in records} == before
    assert not (root / "outputs" / "erpsim_parent_metadata.json").exists()


def test_prepare_refuses_to_overwrite_a_different_existing_target_before_obtain(tmp_path, monkeypatch):
    root, _parents, _registry, records = _fixture(tmp_path)
    conflict = root / records[0]["target"]
    conflict.parent.mkdir(parents=True, exist_ok=True)
    conflict.write_text("locally edited metadata", encoding="utf-8")
    before = conflict.read_bytes()
    obtained = []
    monkeypatch.setattr(prepare_module, "obtain", lambda path: obtained.append(path))

    with pytest.raises(ValueError, match="refusing to overwrite"):
        prepare_module.prepare(root)

    assert obtained == []
    assert conflict.read_bytes() == before
    assert not (root / "outputs" / "erpsim_parent_metadata.json").exists()


def test_prepare_rejects_registry_paths_outside_the_fixed_allowlist(tmp_path, monkeypatch):
    root, _parents, registry, records = _fixture(tmp_path)
    records[0]["target"] = "outputs/erpsim_account_v2/freeze.json"
    registry.write_text(json.dumps({"schema_version": 1, "files": records}), encoding="utf-8")
    obtained = []
    monkeypatch.setattr(prepare_module, "obtain", lambda path: obtained.append(path))

    with pytest.raises(ValueError, match="non-whitelisted path"):
        prepare_module.prepare(root)

    assert obtained == []
    assert not (root / "outputs" / "erpsim_account_v2" / "freeze.json").exists()
