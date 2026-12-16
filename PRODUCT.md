# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Two confirmed audiences, served by two separate modes of the same app (decided 16.12.2026):

- **Inspection mode (default):** a public-institution procurement officer or internal auditor in Türkiye. Works at a desk on Windows, with ERP/Excel exports and paper or PDF documents beside the screen. Job: load purchase order, invoice, acceptance and payment records, see review candidates with computed facts and the dated legal provision behind each, then save, track and report the case.
- **Research mode:** the thesis advisor, jury and the researcher. Job: see which datasets were analysed, how the models perform (precision, recall, false alarms, missed records), and inspect the evidence behind the thesis claims. Lives in its own sidebar group ("Araştırma"), never mixed into inspection screens.

## Product Purpose

Cerno is a local, single-computer decision-support tool for ERP procurement records. System 1 finds anomaly candidates with rules, process mining and ML; System 2 explains them with retrieved, date-gated Turkish procurement law (4734, 4735, 5018) and a local LLM (Ollama, `gemma4:12b-it-q4_K_M`) behind guardrails. Success: an auditor reaches a defensible, sourced list of review candidates from their own file without leaving the machine.

## Positioning

Every finding carries computed facts, linked records and a legal provision that was valid on the transaction date and in the institution's scope. Output is a review candidate, never a legal verdict.

## Operating Context

Windows x64 ZIP, started with `Baslat.cmd`, served at `http://127.0.0.1:8780`, opened in Edge/Chrome. Turkish UI. Inputs: Excel template or JSON (max 1 MB). Outputs: PDF, Word, Excel reports and a backup file. Optional local Ollama model.

## Capabilities and Constraints

- Five inspection modules: procurement (sipariş/fatura/kabul/ödeme), tender notifications, contract execution, bank/ERP reconciliation, annual purchase limit.
- Saved cases with status tracking, notes, export, backup/restore; human evaluation forms and two-reviewer comparison.
- Research screens: data library (19 packages), model performance, live invoice ML, BPI 2019 full scan, researcher check, validation desk.
- Hard limits that must stay visible: `legal_validation: false`, `semantic_validation: false`; legal corpus verified up to 03.11.2026; results are candidates, not violations.
- All data stays on the machine; nothing is sent elsewhere.

## Brand Commitments

Name **Cerno** (Latin "I discern"), existing mark (`web/src/assets/mark.svg`), brass accent as brand colour. Voice: plain, precise Turkish; states limits honestly.

## Evidence on Hand

Real measured results in `docs/THESIS_SUMMARY_2026-12-16.md` and `docs/benchmarks/`. No real institution deployment or expert legal validation yet; do not claim either.

## Product Principles

1. Inspection first: a first-time auditor sees one obvious next step.
2. Every claim shows its source and its limit.
3. Research evidence is available, but separated from daily work.
4. Local and private by default.

## Accessibility & Inclusion

Keyboard navigation, visible focus, high-contrast and reduced-motion preferences, adjustable font scale (already in Preferences). Target WCAG 2.1 AA contrast in both themes.
