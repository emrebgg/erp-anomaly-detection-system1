"""Byte and semantic binding for the separate card-payment experiment."""
import hashlib
from pathlib import Path

from anomaly_recognition.integrity import inside, json_bytes, sha256
from erpsim_context.integrity_v2 import read


def verify(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    manifest = read(output / "manifest.json")
    if (output / "manifest.sha256").read_text(encoding="ascii").strip() != sha256(output / "manifest.json"):
        raise ValueError("Payment manifest differs")
    if manifest.get("schema_version") != 1:
        raise ValueError("Unknown payment manifest schema")
    files = manifest.get("files", {})
    if not {"plan.json", "freeze.json", "report.json", "test_predictions.parquet", "test_truth.parquet"}.issubset(files):
        raise ValueError("Payment manifest registration is incomplete")
    for name, wanted in files.items():
        if sha256(inside(output, name)) != wanted:
            raise ValueError("Payment artifact differs: " + name)
    freeze = read(output / "freeze.json")
    for section in ("source_sha256", "code_sha256"):
        if not freeze.get(section):
            raise ValueError("Payment freeze lacks dependencies")
        for name, wanted in freeze[section].items():
            if sha256(inside(root, name)) != wanted:
                raise ValueError("Payment dependency differs: " + name)
    for section in ("model_sha256", "development_sha256"):
        if not freeze.get(section) or any(files.get(name) != wanted for name, wanted in freeze[section].items()):
            raise ValueError("Payment frozen artifacts differ: " + section)
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    report = read(output / "report.json")
    if manifest.get("analysis_id") != identity or report.get("analysis_id") != identity:
        raise ValueError("Payment identity differs")
    if any(report.get(name) != value for name, value in freeze.items()):
        raise ValueError("Payment report differs from frozen selection")
    if report.get("evaluation_kind") != "external_publisher_labels_real_card_transactions":
        raise ValueError("Payment dataset provenance differs")
    if report.get("erp_performance") is not None or report.get("legal_compliance") is not None:
        raise ValueError("Card results cannot be presented as ERP or legal validation")
    return report
