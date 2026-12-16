# Design

Cerno is an Operate surface: a desk tool for procurement auditors, used for long sessions beside ERP exports and paper documents. The interface should disappear into the task. Tokens live in `web/src/styles/index.css`; shared components in `web/src/components/ui` and `web/src/components/shell`.

## Structure

- **Two modes, one sidebar** (`web/src/lib/nav.tsx`). Ungrouped: Başlangıç, Kayıtlı dosyalar. **İnceleme**: the five inspection modules, always expanded. **Araştırma**: thesis screens, collapsible, collapsed by default (`prefs.researchOpen`), forced open on research routes; its overview is `/arastirma`. **Kaynaklar**: Mevzuat, Yardım ve yedek, Tercihler.
- Breadcrumb root follows the mode (`routeMode`): `Cerno` for inspection pages, `Araştırma` for research pages.
- Research links never appear on inspection screens except one quiet entry card on Başlangıç and the plain cross-link on the procurement upload card.
- One primary action per screen. On Başlangıç it is **Dosyamı incele** / **İncelemeye devam et**.

## Colour

- Warm neutrals (`--bg`, `--surface`, `--surface-2/3`, `--line`). The sidebar (`--shell*`) is a second neutral layer: light in the light theme, near-black in the dark theme.
- **Brass** (`--brass`) is the only accent: primary buttons (both themes), current selection, focus ring, unsaved-work dot. Never decoration.
- Semantic tones (`critical`, `serious`, `warning`, `good`, `info`) carry state only and always come with a text label.
- Theme follows the system by default; both themes must pass WCAG AA.

## Type

- One family for the UI: Manrope. `.display` is Manrope 700 with tight tracking, used for page titles at `1.75rem`; section titles `1.125rem`, card titles `0.9375rem`, body `0.9375rem`, meta `0.75rem`.
- Instrument Serif survives only in the `Cerno` wordmark (`.wordmark`) and the PDF export.
- `.eyebrow` is a quiet sentence-case label (`0.75rem`, 600, muted). No uppercase letter-spaced kickers above headings. `PageHeader`, `CardHeader` and `SectionTitle` render an `eyebrow` prop as a meta line under the title, so pass it only when it carries information the title and breadcrumb do not.
- Monospace only for IDs, codes and measurements. Tabular numerals in tables and stats.
- Page titles name the screen in plain words (they match the sidebar label); no slogans.

## Components and motion

- Lists of destinations are divided rows (icon, title, one-line description, chevron), not grids of identical icon cards.
- Cards do not lift on hover; border and shadow change only. No side-stripe borders on rounded boxes.
- Motion conveys state: 150–250 ms fades, skeletons for loading, long model tasks show elapsed time and a cancel button. No continuous pulsing or staggered entrance animation.
- The top bar ships with search, **Yeni**, unsaved and backup indicators, model status and theme. Icon shortcuts are opt-in from Tercihler.

## Language

Plain Turkish for the auditor. Technical terms (RAG, LLM, CatBoost, OOF) belong in research screens and exports, not in inspection headings. Every result screen keeps the limit visible: findings are review candidates, not legal verdicts.
