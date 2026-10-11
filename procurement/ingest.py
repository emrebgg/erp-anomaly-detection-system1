import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

METADATA_URL = "https://api.figshare.com/v2/articles/12715853"
SOURCE_PAGE = "https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/"
DOI = "https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1"
PUBLISHER_FILE_NAME = "BPI_Challenge_2019.xes"
PUBLISHER_FILE_SIZE = 728558522
PUBLISHER_FILE_MD5 = "4eb909242351193a61e1c15b9c3cc814"
PUBLISHER_FILE_DOWNLOAD_URL = "https://ndownloader.figshare.com/files/24072995"
CASE_FIELDS = {"concept:name": "case_id", "Purchasing Document": "purchase_document",
               "Item": "item", "Item Type": "item_type", "Item Category": "item_category",
               "Company": "company", "Vendor": "vendor", "Name": "vendor_name", "Source": "source_system",
               "Spend area text": "spend_area", "Sub spend area text": "sub_spend_area",
               "Spend classification text": "spend_classification", "Document Type": "document_type"}


def digest(path: Path, kind="md5"):
    return digests(path, kind)[kind]


def digests(path: Path, *kinds):
    hashes = {kind: hashlib.new(kind) for kind in set(kinds)}
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            for h in hashes.values():
                h.update(chunk)
    return {kind: h.hexdigest() for kind, h in hashes.items()}


def obtain(directory: Path):
    raw = directory / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    metadata_file = raw / "metadata.json"
    if metadata_file.exists():
        metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    else:
        response = requests.get(METADATA_URL, timeout=30)
        response.raise_for_status()
        metadata = response.json()
        metadata_file.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    spec = next(f for f in metadata["files"] if f["name"].endswith(".xes"))
    if (spec["name"] != PUBLISHER_FILE_NAME or int(spec["size"]) != PUBLISHER_FILE_SIZE
            or spec["computed_md5"].lower() != PUBLISHER_FILE_MD5):
        raise ValueError("BPI 2019 publisher file metadata differs from the pinned DOI release.")
    target = raw / spec["name"]
    if not target.exists():
        print("Resmî BPI 2019 XES indiriliyor...", flush=True)
        response = requests.get(spec["download_url"], stream=True, timeout=(20, 180))
        response.raise_for_status()
        partial = target.with_suffix(".part")
        with partial.open("wb") as stream:
            for chunk in response.iter_content(4 * 1024 * 1024):
                stream.write(chunk)
        partial.replace(target)
    if target.stat().st_size != spec["size"] or digest(target) != spec["computed_md5"]:
        raise ValueError("XES boyutu veya yayıncı MD5 değeri eşleşmiyor. Dosyayı kontrol edin.")
    return target, metadata


def tag(element):
    return element.tag.rsplit("}", 1)[-1]


def attrs(element):
    result = {}
    for child in element:
        if tag(child) == "event":
            continue
        key, value = child.attrib.get("key"), child.attrib.get("value")
        if key:
            result[key] = value
    return result


def normalize(xes: Path, directory: Path, official_metadata=None):
    """Stream trace-by-trace, preserving every event and original sequence index."""
    directory.mkdir(parents=True, exist_ok=True)
    event_path = directory / "events.parquet"
    case_path = directory / "cases.parquet"
    event_schema = pa.schema([("event_id", pa.string()), ("case_id", pa.string()),
        ("activity", pa.string()), ("timestamp", pa.timestamp("ms", tz="UTC")),
        ("resource", pa.string()), ("user", pa.string()), ("cumulative_net", pa.float64()),
        ("source_order", pa.int32())])
    cases, events = [], []
    n_events, n_cases = 0, 0
    context = ET.iterparse(xes, events=("start", "end"))
    _, root = next(context)
    with pq.ParquetWriter(event_path, event_schema, compression="zstd") as writer:
        def flush():
            if not events:
                return
            frame = pd.DataFrame(events)
            frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True, errors="raise")
            if frame.timestamp.isna().any():
                raise ValueError("XES içinde eksik olay zamanı.")
            writer.write_table(pa.Table.from_pandas(frame, schema=event_schema, preserve_index=False))
            events.clear()
        for event, element in context:
            if event != "end" or tag(element) != "trace":
                continue
            values = attrs(element)
            record = {dest: values.get(source, "UNKNOWN") for source, dest in CASE_FIELDS.items()}
            record["goods_receipt_required"] = values.get("Goods Receipt") == "true"
            record["gr_based_invoice"] = values.get("GR-Based Inv. Verif.") == "true"
            for index, child in enumerate(c for c in element if tag(c) == "event"):
                a = attrs(child)
                events.append({"event_id": f"{record['case_id']}:{index}", "case_id": record["case_id"],
                    "activity": a.get("concept:name", "UNKNOWN"), "timestamp": a.get("time:timestamp"),
                    "resource": a.get("org:resource", "NONE"), "user": a.get("User", "NONE"),
                    "cumulative_net": float(a.get("Cumulative net worth (EUR)", "nan")), "source_order": index})
                n_events += 1
            cases.append(record)
            n_cases += 1
            element.clear()
            root.clear()
            if len(events) >= 100_000:
                flush()
                print(f"XES: {n_cases:,} kalem / {n_events:,} olay", flush=True)
        flush()
    case_frame = pd.DataFrame(cases)
    if case_frame.case_id.duplicated().any():
        raise ValueError("XES içinde tekrarlanan kalem kimliği.")
    case_frame.to_parquet(case_path, index=False, compression="zstd")
    if official_metadata is not None and (n_cases != 251734 or n_events != 1595923):
        raise ValueError(f"Resmî veri sayımları eşleşmiyor: {n_cases}/{n_events}")
    all_events = pd.read_parquet(event_path)
    manifest = dict(dataset="BPI Challenge 2019", citation="van Dongen, B.F. (2019), BPI Challenge 2019. 4TU.ResearchData.",
        doi=DOI, source_page=SOURCE_PAGE, metadata_url=METADATA_URL, license="CC BY 4.0",
        md5=digest(xes), sha256=digest(xes, "sha256"), publisher_md5_verified=official_metadata is not None,
        raw_bytes=xes.stat().st_size, cases=n_cases, events=n_events,
        purchase_documents=int(case_frame.purchase_document.nunique()),
        activities=int(all_events.activity.nunique()), resources=int(all_events.resource.nunique()),
        start=all_events.timestamp.min().isoformat(), end=all_events.timestamp.max().isoformat(),
        event_id_note="event_id is locally generated from trace ID and original event index; not an original invoice ID",
        amount_note="Anonymized cumulative net worth; not actual EUR exposure and never summed across unrelated event types",
        labels_available=False)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)
    return manifest
