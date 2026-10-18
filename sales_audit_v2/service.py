"""Verified read-only V2 development results, without training or downloading."""
from pathlib import Path
from sales_audit.pipeline import verify
from sales_audit.service import case_page
from .pipeline import VERSION


def sales_report(root):
    root = Path(root)
    report = verify(root, root / 'outputs' / VERSION)
    if report['version'] != VERSION or report['primary_method'] != 'selected_single':
        raise ValueError('Sales V2 report version differs')
    return report


def sales_cases(root, outcome='all', page=1, limit=20, change='all'):
    return case_page(root, sales_report(root), VERSION, outcome, page, limit, change)
