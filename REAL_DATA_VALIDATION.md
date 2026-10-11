# Real procurement data demonstration

The runnable real-company example uses the **BPI Challenge 2019** purchase-order event log. The [challenge organizer's source page](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/) explicitly describes a real-life event log collected from a large multinational coatings and paints company operating from the Netherlands. The public log has 251,734 purchase-order item cases, 1,595,923 events, and 42 activity types. The publisher provides the dataset through [4TU.ResearchData](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) under CC BY 4.0; the [BPI challenge report](https://icpmconference.org/2019/wp-content/uploads/sites/6/2019/07/BPI-Challenge-Submission-8.pdf) documents process-compliance checks.

This is genuine anonymized operational data, but it has **no case-level expert fraud or anomaly labels**. The published BPI report defines its own process-compliance method and reports aggregate process results; those are process-review criteria, not confirmed fraud outcomes or a case-level gold standard. A scan also found no verified, openly downloadable company ERP event log with independent case-level fraud ground truth suitable for this demo. For contrast, the [ERPsim fraud release](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) has scenario labels but its publisher explicitly describes simulated data. It stays a separate controlled benchmark.

## Reproduce the review artifact

The full source and normalized data already live in `data/bpi2019`; `outputs/bpi2019` contains the run artifacts. Rebuild the analysis identity, seeded expert-review sample, and API bundle with:

```powershell
.\.venv\Scripts\python.exe real_data_review.py --detail-limit 50
```

The command writes `outputs/bpi2019/analysis_manifest.json`, `expert_review_sample.csv`, `expert_review_protocol.json`, and `real_data_review.json`. `analysis_manifest.json` pins the 4TU DOI and publisher XES file name, byte length, publisher MD5, and source SHA256. It also records SHA256 values for the normalized manifest, normalized events, audit results, model artifact, summary, sampling artifacts, and analysis code; it records model thresholds and the process-control definitions. Its canonical `analysis_id` is included in the API summary, candidate list, and evidence packet so human review can be tied to this exact data, code, and threshold version.

The read-only API bundle includes all candidate cards and detailed event packets for the top `detail_limit` cases sorted by review priority. The on-demand service verifies the pinned publisher file and every artifact hash in the analysis manifest before serving data; it fails closed if the source or any processed file changes. Cards include `fraud_confirmed: false`, `legal_violation_confirmed: false`, and `review_status: unreviewed_candidate`.

For blinded human review, `sample_evidence(case_id)` serves only IDs in the frozen 240-case sample, including cases outside the current candidate queue. It returns source provenance, case/process context, timestamp-aware event trace, and limitations. It omits queue membership, model scores, SHAP, and process-finding flags so reviewers can assess source evidence without seeing the system's selection decision. The sampling CSV and protocol remain separate researcher materials and include the inclusion weights.

The data currently reports 79 cases with at least one process-control deviation, 2,725 statistical outlier candidates, and 2,803 combined review candidates (overlap means these counts do not add). These are case counts, not allegations. The real-data `precision` and `recall` fields are null because the dataset has no expert labels. Model metrics in the separate benchmark report evaluate controlled trace mutations and must not be presented as performance on real fraud.

### Bundle schema

| Path | Purpose |
|---|---|
| `dataset` | Citation, DOI, CC BY 4.0 license, SHA256, case/event totals and publisher label availability. |
| `evaluation` | Candidate totals, null real precision/recall, evidence sample size and interpretation. |
| `process_controls` | Code, display title, scope, severity and interpretation for each trace control. |
| `candidate_cards[]` | API list fields: case/document/vendor/cohort, process or statistical candidate type, control codes, priority, IF score/percentile, and explicit unconfirmed review state. |
| `detailed_evidence[]` | Existing evidence packet format with observed process events, model scores, control evidence, limitations and unconfirmed state. |

`event_id` is generated locally from the case identifier and original event index; it is not an invoice ID. `cumulative_net` is anonymized, repeated event-state data; it is not actual exposure and must not be summed across events. Flags indicate process deviations or statistical review candidates, not fraud, misconduct, or a legal finding. The checks compare first core-event timestamps and exclude traces with reversals/changes from automated sequence decisions; timestamps that tie do not establish an order.

## On-demand API evidence

The API can construct one `RealDataReview(root)` object at startup and reuse it for requests; the 728 MB XES file is read once to verify MD5 and SHA256 in a single streaming pass. `summary()` returns dataset provenance, candidate counts, and `analysis_id`; `candidates(q, channel, page, page_size)` searches and pages through all 2,803 cases (`channel` is `all`, `process`, or `statistical`); `evidence(case_id)` loads only the selected case's normalized event trace. An evidence request for an unflagged source case raises `ReviewCaseNotFound`, which the HTTP layer can map to 404. The object is read-only and does not write reviewer decisions.

Evidence keeps the source event order field for display and sorts by timestamp then source order. Equal timestamps are grouped and marked `timestamp_tied`; that tie does not establish which event happened first. The `temporal_order_note` in every response states this uncertainty. The independent original order index must not be interpreted as chronology within equal timestamps.

Process context matters for every exception. In the **3-way after-GR** path, invoice entry before goods receipt can be surfaced as a process-deviation candidate. In the **3-way before-GR** path, invoice entry before goods receipt is allowed; a clearance before receipt remains a separate review signal. In the **2-way** path, a goods receipt is not required. In **consignment**, invoices are handled outside the purchase-order item process, so an invoice signal needs evidence from that separate process. Reversals and changes exclude a trace from automatic sequence decisions. These guards prevent common path differences from being presented as universal violations.

## Expert review sample

The seeded pack samples both the system candidate queue and cases outside that queue. It uses simple random sampling without replacement within eight strata: candidate status crossed with each of the four process categories. The current 30-case cap per stratum yields 240 cases (120 in each candidate-status group). Each CSV row includes stratum population size, sample size, inclusion probability, inverse-probability design weight, and seed. Re-running the command reproduces the same case selection.

All reviewer verdict, anomaly, fraud, reviewer, and notes fields are blank. Candidate-queue membership identifies only how a case was selected; it is not a label. Reviewers should independently inspect source documents under a written protocol and keep process anomaly, error, fraud, and legal conclusion as separate outcomes. Use the row's design weight for population estimates. Queue-only review can estimate precision for the reviewed flagged population when sampled appropriately, but cannot estimate recall; the outside-queue sample supplies evidence about missed cases. Do not report real-data precision or recall until the sampled outcomes are independently adjudicated.
