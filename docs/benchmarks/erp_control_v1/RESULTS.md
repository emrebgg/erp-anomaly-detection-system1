# Internal-control review signals v1 — results

Protocol: [protocol.md](protocol.md), committed in `edcaebb` before any run. Code: `erp_audit_control_v1`
(commit `8b8770a`). Run on 2026-12-19. Raw outputs: [synthetic_result.json](synthetic_result.json),
[bpi_result.json](bpi_result.json).

## Part A — synthetic injection, seeds 1401–1406 (single run)

| Type | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| `sod_order_receipt` | 72 | 0 | 0 | 100 % | 100 % |
| `sod_invoice_payment` | 72 | 0 | 0 | 100 % | 100 % |
| `price_change_after_receipt` | 72 | 0 | 0 | 100 % | 100 % |

Each ledger also carried 12 decoys per type (same user as a system actor, cancelled records, price change before
the first receipt/invoice); none fired. **Criterion (≥ 99 % / ≥ 99 %) met.** This only shows that the rules are coded
as written; injections and labels come from the author's generator.

## Part B — real SAP log (BPI Challenge 2019), no labels

Whole log, `mapping=3`, trail on: 235,349 orders, 228,903 invoices, 460,417 receipts, 189,202 payments,
1,125,954 trail rows; 402 distinct person users (batch jobs and `NONE` are system actors and never count).

| Type | Signals | Rate |
|---|---|---|
| `sod_order_receipt` | 5,085 | 2.2 % of orders |
| `sod_invoice_payment` | 1,006 | 0.5 % of payments |
| `price_change_after_receipt` | 3,282 | 1.4 % of orders |

**Mapping check (sample seed 973, 30 per type, independent checker `research_tools/check_bpi_control.py` that
does not import `erp_audit`):** 30/30, 30/30, 30/30. **Criterion (≥ 29/30) met.**

Disclosed deviation: the protocol named 60,000-invoice chunks; with the trail such a chunk exceeds the 64 MB upload
limit, so the run used 25,000-invoice chunks. Chunks keep purchase documents whole and all three rules look inside
one case, so the chunk size cannot change which signals are found. The first attempt stopped on the size limit
before producing any signal.

## What this does and does not show

- The signals reflect real events in a real ERP log at a measured rate, and the importer maps SAP users correctly.
- It does not show that any flagged case is an irregularity. BPI is a private company's log; Turkish internal-control
  standards do not bind it. A segregation-of-duties signal is a compliance flag against Kamu İç Kontrol Standardı 9;
  Standard 9.2 itself accepts that small units cannot always separate duties. Price change after receipt has no
  pinned legal source and is shown as a review mark only.
- The signals never become alerts and never go to the LLM.
