"""Locate the released ledger model without changing historical benchmarks."""
import json

ALLOWED = {'ledger2026_advanced','ledger2026_robust','ledger2026_relations','ledger2026_controls',
           'ledger2026_counterparts','ledger2026_counterparts_controls',
           'ledger2026_ensemble','ledger2026_ensemble_controls',
           'ledger2026_cents_v1_ensemble_controls'}


def active_output(root):
    manifest=root/'outputs/ledger_release.json'
    if not manifest.exists():
        return root/'outputs/ledger2026_advanced'
    release=json.loads(manifest.read_text(encoding='utf-8'))
    folder=release['output_folder']
    if folder not in ALLOWED:
        raise ValueError('Unknown released ledger artifact folder')
    return root/'outputs'/folder
