"""Create an offline, score-blinded review packet from a verified sales invoice run."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from .ingest import SOURCE_PAGE, SOURCE_URL
from .service import SalesInvoiceService, _csv_frame

RAW_LINE_COLUMNS = (
    "row_id", "invoice_id", "stock_code", "description", "quantity", "unit_price",
    "invoice_date", "customer_id", "country", "source_sheet", "source_row",
)
TEMPLATE_COLUMNS = ("analysis_id", "invoice_id", "label", "reviewer_id", "note")
LABELS = ("anomaly", "normal", "uncertain", "unassessable")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _readme(version: str, analysis_id: str, source_sha256: str, total_invoices: int,
            total_lines: int) -> str:
    labels = ", ".join(f"`{label}`" for label in LABELS)
    return f"""# Kör satış faturası inceleme paketi

Bu paket, bağımsız akademik inceleme için UCI Online Retail II kaynak kayıtlarından seçilmiş faturaların ham satırlarını içerir. Kaynak veri, etiketli bir hile veya usulsüzlük veri kümesi değildir. Bu paket bir suç, hile veya hukuk ihlali iddiası sunmaz.

İnceleme yöntemi:

- İki incelemeci her faturayı birbirinden bağımsız değerlendirmeli ve model çıktısına erişmeden karar vermelidir.
- Her incelemeci `review_template.csv` içinde her fatura için şu etiketlerden birini yazmalı: {labels}. `reviewer_id` alanı incelemecinin kimliğini belirtmelidir.
- `uncertain` veya `unassessable` kullanımı, yeterli bağlam bulunmadığında uygundur. Kaynak satırlarını değiştirmeyin; açıklamaları `note` alanına ekleyin.
- `sources/0001.csv` gibi dosya adları, `review_template.csv` içindeki fatura kimlikleriyle `manifest.json` listesinde eşleştirilir.
- İptal/iade, yüksek miktar veya fiyat farklılığı tek başına `anomaly` kararı için yeterli değildir; kullanılan kaynak kanıtını ve iş gerekçesini `note` alanına yazın.

Etiketlerin anlamı:

- `anomaly`: Elde bulunan kaynak kanıtı ve iş bağlamıyla doğrulanabilir işlem/veri tutarsızlığı var; hile veya hukuki ihlal kararı anlamına gelmez.
- `normal`: Değerlendirmeye yeterli bağlam içinde sorun bulunmadı; mutlak doğruluk garantisi değildir.
- `uncertain`: Bağlam mevcut, fakat birden çok makul yorum nedeniyle karar verilemiyor.
- `unassessable`: Gerekli fiyat listesi, onay, tahsilat, sevkiyat veya başka doğrulama kaydı bulunmadığı için değerlendirilemiyor.

İki incelemecinin etiketleri uyuşmazsa üçüncü, farklı bir incelemeci karar vermelidir. Yeterli kanıt yokken zorunlu normal/anomali etiketi üretmeyin. Paket bağımsızlık veya körlüğü programatik olarak kanıtlamaz; ayrı inceleme oturumları gereklidir.

Kaynak: [UCI Online Retail II dataset card]({SOURCE_PAGE}) ve [publisher archive]({SOURCE_URL}). Yayıncı atfı: Chen, D. (2012). *Online Retail II*. UCI. DOI: 10.24432/C5CG6D. Lisans: CC BY 4.0.

Paket sürümü: `{version}`
Analiz kimliği: `{analysis_id}`
Kaynak SHA-256: `{source_sha256}`
Fatura sayısı: {total_invoices}
Ham satır sayısı: {total_lines}
"""


def create_review_packet(root: Path | str = Path.cwd(), output: Path | str | None = None,
                         version: str = "v2") -> Path:
    """Collect, validate, and write an exclusive score-blinded ZIP packet."""
    root = Path(root).resolve()
    if version not in {"v1", "v2", "v3"}:
        raise ValueError("version must be v1, v2, or v3")
    output_path = Path(output) if output is not None else Path("outputs") / f"sales_review_{version}.zip"
    if not output_path.is_absolute():
        output_path = root / output_path
    output_path = output_path.resolve()
    if output_path.exists():
        raise FileExistsError(f"Review packet already exists: {output_path}")

    service = SalesInvoiceService(root, version=version)
    service.assert_unchanged()
    sample = service.review_sample()
    analysis_id = str(sample["analysis_id"])
    entries = sample.get("items", [])
    if (analysis_id != str(service.manifest.get("analysis_id", ""))
            or sample.get("total") != len(entries) or not entries
            or any(set(item) != {"invoice_id"} for item in entries)):
        raise ValueError("Blind review sample has an unexpected schema")
    invoice_ids = [str(item["invoice_id"]) for item in entries]
    if len(invoice_ids) != len(set(invoice_ids)):
        raise ValueError("Review sample contains duplicate invoice IDs")

    files: dict[str, bytes] = {}
    manifest_entries = []
    total_lines = 0
    template_rows = []
    for ordinal, invoice_id in enumerate(invoice_ids, start=1):
        packet = service.review_evidence(invoice_id)
        if packet.get("analysis_id") != analysis_id or str(packet.get("invoice_id")) != invoice_id:
            raise ValueError("Blind evidence identity does not match the sample")
        lines = packet.get("lines")
        if not isinstance(lines, list) or not lines:
            raise ValueError(f"Invoice {invoice_id} has no source lines")
        if packet.get("line_total") != len(lines):
            raise ValueError("Blind evidence line count does not match returned source rows")
        if any(set(line) != set(RAW_LINE_COLUMNS) for line in lines):
            raise ValueError("Blind evidence contains missing or derived columns")
        if any(str(line.get("invoice_id")) != invoice_id for line in lines):
            raise ValueError("Blind evidence has mismatched invoice identifiers")
        if len({str(line.get("row_id")) for line in lines}) != len(lines):
            raise ValueError("Blind evidence contains duplicate source row identifiers")
        relative_path = f"sources/{ordinal:04d}.csv"
        frame = pd.DataFrame(lines, columns=RAW_LINE_COLUMNS)
        payload = _csv_frame(frame).encode("utf-8")
        files[relative_path] = payload
        manifest_entries.append({"invoice_id": invoice_id, "file": relative_path, "line_count": len(lines)})
        template_rows.append({"analysis_id": analysis_id, "invoice_id": invoice_id,
                              "label": "", "reviewer_id": "", "note": ""})
        total_lines += len(lines)

    template = pd.DataFrame(template_rows, columns=TEMPLATE_COLUMNS)
    files["review_template.csv"] = _csv_frame(template).encode("utf-8")
    source_sha256 = str(service.manifest.get("source", {}).get("sha256", ""))
    if not source_sha256:
        raise ValueError("Verified run does not expose its source SHA-256")
    files["README.md"] = _readme(version, analysis_id, source_sha256, len(invoice_ids), total_lines).encode("utf-8")
    manifest = {
        "analysis_id": analysis_id,
        "version": version,
        "population_source": "UCI Online Retail II",
        "source_url": SOURCE_URL,
        "source_page": SOURCE_PAGE,
        "source_sha256": source_sha256,
        "total_invoices": len(invoice_ids),
        "total_lines": total_lines,
        "invoices": manifest_entries,
        "files_sha256": {name: _sha256(data) for name, data in sorted(files.items())},
    }
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, sort_keys=True,
                                        indent=2).encode("utf-8") + b"\n"

    # Re-check artifact bindings after collection and immediately before write.
    service.assert_unchanged()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_path, mode="x", compression=ZIP_DEFLATED) as archive:
        for name, payload in files.items():
            archive.writestr(name, payload)
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=("v1", "v2", "v3"), default="v2")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    path = create_review_packet(args.root, args.output, args.version)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
