# ERPsim document-context experiment

## Purpose and evidence boundary

This is a versioned, document-level experiment on publisher-labelled SAP ERPsim simulation data. It is not an evaluation on a real company’s records, and it does not measure Turkish legal compliance. The publisher annotations describe scenarios in a SAP ERPsim game simulation; they are not independent expert adjudications from operational companies. The upstream references are the [publisher’s ERP fraud data page](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) and the associated [research paper](https://arxiv.org/abs/2206.04460). The local source metadata records that no dataset license is assumed from the paper or mirror.

This is a development comparison, not a new blind test. The `fraud_3` run was seen in an earlier experiment. The three-fold OOF scores on `normal_2`, `fraud_1`, and `fraud_2` are also used for candidate and threshold selection. `normal_1` is a negative stress run from the same participant group as development run `fraud_1`; it is not an independent negative holdout. The report must not be presented as fresh external validation or production performance.

## Source and run composition

The downloaded ERPsim archive is locally pinned at SHA-256 `63541679ce87dc6240a73f8e91e8c8cab0111c015e8e6545e912d2d672e0f53b`. This digest identifies the archive version held in this workspace; it is **not a publisher-provided checksum**. Before training, the pipeline checks that the selected extracted CSVs match their members in that archive. The report freeze also binds the archive, CSVs, schema/readme files, code, checkpoint metadata, and prior benchmark input.

The unit of prediction is a run-qualified accounting document. `document_id` combines the simulation run and source document number, preventing identically numbered documents in separate runs from being joined. A document is positive when any of its source rows carries a publisher fraud label. Labels and source identifiers are excluded from model inputs.

| Run | Use in this experiment | Source rows | Positive source rows | Documents | Positive documents |
|---|---|---:|---:|---:|---:|
| `normal_2` | Development | 32,337 | 0 | 8,720 | 0 |
| `fraud_1` | Development | 39,430 | 24 | 13,571 | 6 |
| `fraud_2` | Development | 36,778 | 50 | 10,267 | 12 |
| `fraud_3` | Previously seen run, development stress comparison | 37,407 | 86 | 10,207 | 14 |
| `normal_1` | Previously seen negative stress run | 54,677 | 0 | 17,087 | 0 |

The development pool therefore contains 32,558 documents and only 18 positive documents (74 positive source rows). The `fraud_3` comparison contains 10,207 documents and 14 positive documents (86 positive source rows). These are source-run counts, not counts of independent companies or experiments.

## Inputs and document context

The row transformer produces 119 whitelisted features: 19 categorical and 100 numeric. It uses financial magnitudes, quantities, ratios, role and field-presence signals, document-position quality checks, and peer-price deviations against fitted references. Identifier columns such as the publisher label, document number, position, transaction type, time, vendor/material keys, and source row IDs are either excluded or used only to form groups and quality checks.

The document transformer produces 238 inputs: 19 categorical set summaries and 219 numeric summaries. It aggregates the 119 row-level features using per-document category sets, numeric medians/maxima, and category distinct counts. Complete-document context is available when the document is scored; this is not a claim of real-time detection before a document is complete.

For each OOF fold, peer references are fitted only on normal documents in that fold’s training portion. The final reference transformer is fitted on all normal development documents. The `TabICL` context cap is applied only to its training context: positive training documents are retained and up to 2,048 total training documents are selected using a fixed seed. Evaluation documents are never dropped by this cap.

## Models and selection

Four prespecified document classifiers are compared:

- CatBoost with native categorical inputs and square-root class weighting.
- LightGBM with ordinal categorical encoding, median numeric imputation, and square-root class weighting.
- Extra Trees with the same encoded input representation and balanced class weights.
- `TabICLClassifier` with two estimators and a local, bounded training context.

The three-fold split is stratified at the document level with seed 42. Out-of-fold scores cover every development document once. Folds mix documents from the three development runs; they do not hold out a whole simulation run. Each candidate’s operating threshold is selected from those OOF scores: meet both precision and recall of at least 0.90 with at least three true-positive documents when possible; otherwise choose maximum OOF F1, breaking ties by precision and then threshold. Candidate selection then orders by whether both targets were met, OOF F1, OOF average precision, precision, and model name. Neither `fraud_3` nor `normal_1` outcomes are used to choose a candidate or threshold.

After OOF selection, each candidate is refit on the entire development pool and the model files, thresholds, source/code hashes, and development artifacts are frozen. Only after this freeze does the pipeline load `fraud_3` and `normal_1` to produce scores. Predictions are persisted separately from truth before evaluation metrics are calculated. All documents and source rows are retained.

Precision and recall confidence intervals in the result bundle use document-level Wilson intervals. They describe uncertainty under a document-level binomial calculation; they do not measure variation across independent companies, simulation runs, or participant groups. Scenario-level recall is reported separately for positive publisher scenarios in `fraud_3`.

## TabICL checkpoint and optional dependency setup

The TabICL checkpoint metadata pins repository `jingang/TabICL`, revision `4dcd344ece2c00be9e831fdd35bed57b5ad83e19`, and file `tabicl-classifier-v2-20260212.ckpt`. The published LFS SHA-256 is `bdc7dbd5e4ff21f8f0456fcf90c6b7cdf72dbea960f2d05b19bec19f9b3d4ed0`; the local provisioning helper checks both this digest and the expected 110,368,038-byte size. The checkpoint uses the BSD 3-Clause license recorded in the metadata. ERPsim source data remains local; the helper downloads only the public TabICL checkpoint.

This frozen training protocol includes TabICL as a candidate and sets `device="cuda"`, so training requires a local CUDA-capable GPU and a compatible CUDA-enabled PyTorch build. `requirements-tabicl.txt` pins TabICL and its helper packages but does not install PyTorch or choose its CUDA wheel. The core application can serve the frozen report and evidence without loading the TabICL checkpoint or running GPU inference.

Install a PyTorch build appropriate for the local CUDA environment before installing the separate TabICL requirements. This leaves the project’s general requirements file unchanged:

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-tabicl.txt
.\.venv\Scripts\python.exe prepare_erpsim_context.py
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline
.\.venv\Scripts\python.exe -m erpsim_context.integrity_v2
```

The first command contains TabICL, `einops`, and `psutil`; it does not select a PyTorch/CUDA wheel. Install a compatible PyTorch build separately. The second command provisions and verifies the pinned checkpoint. In a clean workspace, the third command runs the frozen protocol into `outputs/erpsim_context_v1` with an explicit UTF-8 process encoding. The fourth command creates the canonical `outputs/erpsim_context_v1_utf8` bundle. For an existing legacy bundle, run the repair command only; do not rerun training. A completed output directory is immutable; use a new versioned output when a run is incomplete or when a protocol change is intended.

The earlier comparison artifact is `outputs/erpsim_advanced/benchmark.json`; its module entry point is `python -m erp_benchmark.advanced --phase all` (there is no root-level `erpsim_advanced.py`). That earlier benchmark reports separate row- and document-level views; this context experiment evaluates documents only. Their scores are not a direct model-only comparison because the feature sets and protocols differ. The context pipeline binds the existing benchmark JSON as an input so the comparison’s provenance can be checked.

## Results

The canonical bundle passes `erpsim_context.integrity_v2.verify`. Its analysis ID is `0a138003452d61e24f1341c44e082f33b8dc78dbca2cc8a95ba8b0da009df3fb`. Results below are copied from that verified report. `fraud_3` is previously seen and remains a development stress comparison, not a blind holdout.

The original Windows run’s JSON files were valid UTF-8, but its identity calculation decoded them using the Windows CP1252 default. Turkish text such as `öğrenilmiş` therefore produced a different identity from an explicit UTF-8 calculation. The original bundle and its previous identity are preserved at `outputs/erpsim_context_v1/` and recorded as the repair parent. The canonical bundle at `outputs/erpsim_context_v1_utf8/` makes the encoding explicit, binds the parent bundle and repair code, and changes no fitted model, prediction, truth, feature, or metric payload. This is a metadata encoding repair, not a new model version or experiment; the model version remains `erpsim_context_v1`, all results below are unchanged, and no retraining was performed.

The OOF selection threshold and metrics use all 32,558 development documents, including only 18 positive documents. Counts are TP / FP / FN / TN. Bracketed precision and recall intervals are document-level 95% Wilson intervals.

| Candidate | Threshold | Precision (95% CI) | Recall (95% CI) | F1 | AP | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---:|---:|
| CatBoost | 0.114858 | 0.3143 [0.1855, 0.4798] | 0.6111 [0.3862, 0.7969] | 0.4151 | 0.3934 | 11 / 24 / 7 / 32,516 |
| LightGBM | 0.134803 | 0.4000 [0.2188, 0.6134] | 0.4444 [0.2456, 0.6628] | 0.4211 | 0.3762 | 8 / 12 / 10 / 32,528 |
| Extra Trees | 0.505281 | 0.2963 [0.1585, 0.4848] | 0.4444 [0.2456, 0.6628] | 0.3556 | 0.3054 | 8 / 19 / 10 / 32,521 |
| TabICL (2 estimators) | 0.886246 | 0.3636 [0.1973, 0.5705] | 0.4444 [0.2456, 0.6628] | 0.4000 | 0.2831 | 8 / 14 / 10 / 32,526 |

The validation-only rule selected `lightgbm_sqrt`. Both 0.90 precision/recall targets were unmet for every candidate, so the protocol fell back to maximum OOF F1; LightGBM had the highest OOF F1. No `fraud_3` or `normal_1` result determined that selection.

`fraud_3` contains 10,207 documents, of which 14 are positive. The threshold for each candidate is the value frozen from OOF selection above. Counts are again TP / FP / FN / TN.

| Candidate | Precision (95% CI) | Recall (95% CI) | F1 | AP | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---:|
| CatBoost | 0.6923 [0.4237, 0.8732] | 0.6429 [0.3876, 0.8366] | 0.6667 | 0.6762 | 9 / 4 / 5 / 10,189 |
| LightGBM · selected by OOF | 0.7778 [0.4526, 0.9368] | 0.5000 [0.2680, 0.7320] | 0.6087 | 0.6552 | 7 / 2 / 7 / 10,191 |
| Extra Trees | 0.7143 [0.3589, 0.9178] | 0.3571 [0.1634, 0.6124] | 0.4762 | 0.5614 | 5 / 2 / 9 / 10,191 |
| TabICL (2 estimators) | 0.7778 [0.4526, 0.9368] | 0.5000 [0.2680, 0.7320] | 0.6087 | 0.7486 | 7 / 2 / 7 / 10,191 |

The earlier advanced benchmark’s document-level CatBoost result on the same previously seen `fraud_3` run was 8 TP, 3 FP, and 6 FN (F1 0.6400, AP 0.6143). The OOF-selected context pipeline model produced 7 TP, 2 FP, and 7 FN (F1 0.6087, AP 0.6552). Its F1 is lower, so this result does not support promoting the new model. CatBoost had 9 TP and 4 FP in the same reused run, and TabICL had the highest AP at 0.7486; neither test result was used to replace the OOF-selected LightGBM. Choosing between candidates based on these observed test metrics would make this already-seen run part of model selection.

The earlier baseline reports stratified document-cluster bootstrap intervals; the context bundle reports Wilson intervals across documents. These are not the same interval procedure, and neither captures uncertainty across independent companies or simulation runs. The positive-scene recall for the selected LightGBM is:

| Publisher scenario | Detected / positive documents | Recall |
|---|---:|---:|
| `Corporate_Injury_I` | 0 / 2 | 0.0000 |
| `Invoice_Kickback_I` | 2 / 2 | 1.0000 |
| `Invoice_Kickback_II` | 1 / 2 | 0.5000 |
| `Larceny_I` | 0 / 2 | 0.0000 |
| `Larceny_II` | 1 / 1 | 1.0000 |
| `Larceny_III` | 1 / 3 | 0.3333 |
| `Larceny_IV` | 2 / 2 | 1.0000 |

On the 17,087-document `normal_1` negative stress run, the false-alarm counts were CatBoost 4, LightGBM 7, Extra Trees 22, and TabICL 2. The OOF-selected LightGBM therefore flagged 7 / 17,087 documents in this same-participant-group stress run. It has no positive class, so recall and average precision are undefined; these counts are not an estimate of a real-company false-alarm rate.

The original text artifacts remain under `docs/benchmarks/erpsim_context_v1/`. Canonical metadata and the unchanged report are copied under `docs/benchmarks/erpsim_context_v1_utf8/`. Model files, predictions, features, and truth Parquet files remain in the local `outputs/erpsim_context_v1_utf8/` bundle and are not included in the documentation copy.
