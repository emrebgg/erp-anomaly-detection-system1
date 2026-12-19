# Internal-control review signals v1 — pre-registered protocol

Written and committed **before** any run of `erp_audit.benchmark_control` or `ingest_bpi.control_report`.
Version under test: `erp_audit_control_v1` (`erp_audit/signals_control.py`, `erp_audit/trail.py`,
`erp_audit/synth_control.py`). Legal basis: `erp_audit/control_sources/` (Kamu İç Kontrol Standartları,
Standard 9, RG 26.12.2007/26738), hash-pinned in `erp_audit/control_sources.py`.

## What is tested

Three review signals on an optional audit-trail table (`trail`):

| Type | Rule |
|---|---|
| `sod_order_receipt` | the person who created an active order also recorded an accepted receipt of it |
| `sod_invoice_payment` | the person who recorded an issued invoice also recorded its completed payment |
| `price_change_after_receipt` | a person changed an active order's price after its first receipt or first invoice |

They are review signals, never alerts, and are never sent to the LLM. A segregation-of-duties signal is a
compliance flag against Standard 9, not evidence of irregularity (Standard 9.2 accepts staff shortage).

## Part A — synthetic injection (locked seeds)

- Seeds **1401–1406** (unused). Ledgers from `synth.generate(seed)`; trail and injections from
  `synth_control.add_trail(ledger, seed)`: 12 positives and 12 decoys per type per ledger.
- Single run, after this file is committed. No change to the rules after seeing the result; any change becomes
  `erp_audit_control_v2` with new seeds.
- **Criterion:** per type, precision ≥ 99 % and recall ≥ 99 % summed over the six ledgers.
- What this shows: the rules are coded as written. It does not show anything about real organisations, because
  injections and labels come from the author's generator.

## Part B — real SAP log (BPI Challenge 2019), no labels

- Data: `data/bpi2019/normalized` (gitignored), all companies, `mapping=3`, `trail=True`, chunks of 60,000
  invoices as in earlier BPI runs.
- Reported: signal counts per type, distinct person users, share of orders/payments flagged.
- **Mapping check (pre-registered):** sample seed **973** (unused) draws 30 signals per type uniformly at random.
  An independent script, written without importing `erp_audit`, re-reads the raw event log for each sampled case
  and checks that the flagged condition holds in the raw events (same user string on both activities; price
  change timestamp after the first goods receipt or invoice receipt). Criterion: ≥ 29/30 per type.
- What this shows: the signals reflect real events in a real ERP log, at a measured rate. It does not show that
  any flagged case is an irregularity: BPI is a private company's SAP log and Turkish internal-control standards
  do not bind it; the legal basis is shown to illustrate how the signal reads for a Turkish public body.

## Reporting

Results go to `docs/benchmarks/erp_control_v1/` (JSON + this protocol's commit hash), whether or not the
criteria are met.
