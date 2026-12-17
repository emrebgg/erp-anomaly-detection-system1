# Prozorro DASU monitoring · pre-registered protocol (v1)

Written and committed **before** any monitoring conclusion (violation type) or tender detail was downloaded.
Only the public monitoring *list* (id, status, tender_id, reasons, procuringStages, monitoringPeriod) had been read
(85,754 rows on 2026-12-17, status counts only). No model, rule or threshold has been fitted.

## Source and label

- Labels: Ukrainian State Audit Service (Держаудитслужба, DASU) procurement monitoring conclusions, public API
  `https://audit-api.prozorro.gov.ua/api/2.5/monitorings/{id}` → `conclusion.violationOccurred`,
  `conclusion.violationType`. Written by the auditor, not by this project: **independent label**.
- Features: Prozorro public tender API `https://public-api.prozorro.gov.ua/api/2.5/tenders/{tender_id}`.
- Access: from the user's desktop browser pane (cloud egress blocks these hosts). Raw JSON lines saved with SHA-256.
- Licence: Prozorro data are published as open data under Ukrainian law (Law 922-VIII Art. 10, open data);
  recorded as found in `sources.md` after download.
- **Selection bias:** DASU chooses which procurements to monitor (risk indicators, authority/media/public
  requests). Results hold *within monitored procurements only*; they are not a population fraud rate.

## Sample (fixed before download)

- Monitorings whose `id` starts with hex `0`, `1`, `2` or `3` (deterministic ~25 % subset, ~21k), status in
  `addressed, declined, completed, closed`, with a `conclusion` that has `violationOccurred` set.
- Time key: monitoring `dateCreated`. Train `< 2023-01-01`, validation `2023-01-01 .. 2023-12-31`,
  **test `>= 2024-01-01`** (one run). Monitorings without a resolvable tender are dropped and counted.

## Targets

- **T1** (maps to the system's `limit_22d` / `split_purchase` concept, i.e. wrong procedure used to avoid
  competition): `corruptionProcurementMethodType` in `violationType`.
- **T2** (any violation): `violationOccurred == true`.

## Features (fields set before monitoring; no post-monitoring fields)

`procurementMethodType`, `mainProcurementCategory`, log10 `value.amount` (UAH, other currencies dropped as
missing), `value.valueAddedTaxIncluded`, CPV division (first 2 digits of the first item), item count,
`procuringEntity.kind`, tender year and month, monitoring `reasons` (5 flags), `procuringStages` (3 flags).
Excluded (possible leakage through the monitoring itself): tender `status`, awards, contracts, contract changes,
cancellations, documents, monitoring posts/conclusion text.

## Detectors

- **R1 (rule, system concept):** non-competitive method (`reporting`, `negotiation`, `negotiation.quick`) and
  `value.amount >= c`. Cutoff `c` chosen on train+validation only (max F1 for T1). Score for ranking = amount
  for non-competitive methods, else 0.
- **M1 / M2 (LightGBM, the system's ML concept):** fixed params (num_leaves 31, learning_rate 0.05,
  min_child_samples 50, feature_fraction 0.8, seed 962), fit on train, rounds by early stopping on validation
  (max 2000, patience 100, metric AP), decision threshold = max F1 on validation. Then refit is **not** done.
- **Baselines:** positive rate; "flag all".

## Reporting (test, one run)

Precision, recall, F1 at the pre-chosen threshold, average precision, positive rate, confusion counts, and
95 % bootstrap CIs (1,000 resamples of test monitorings, seed 961). Per-`procurementMethodType` breakdown.
Results are written to `result_v1.json` whatever they are; a weak or negative result is reported as is.
Any later change is v2 with a new time window or a disjoint id subset (e.g. `4..7`), never this test set.

## Not claimed

Not a Turkish ledger; Turkish 22/d law is not applied. The frozen `erp_audit` detector is not run on this data
(it needs invoices/payments). This measures whether the system's two concepts transfer to an independently
labelled real procurement source.

## Amendment 1 (2026-12-17, before any test-set metric was computed)

The sample (21,491 monitorings, all tenders resolved after one retry pass) was downloaded in the user's desktop
browser pane. Moving the file to the cloud was blocked (saving a download to the user's disk needs their approval),
so the analysis runs **inside the browser page** with `research_tools/prozorro_dasu_v1.js` (committed before it is
run). LightGBM is not available there, so **M1/M2 become L2-regularised logistic regression** on the same features
(one-hot categoricals; log10 amount in 0.5-wide bins, one-hot; missing = own level), full-batch Adam, lr 0.05,
400 epochs, L2 1e-3, fixed init 0. Everything else (sample, split, targets, R1, threshold on validation, single
test run, bootstrap seed 961) is unchanged. Only aggregate results leave the page; the raw rows' SHA-256 is recorded.
No label statistics per split had been looked at before this amendment.
