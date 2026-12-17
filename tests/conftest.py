"""Optional CI sharding: ``pytest --shard 2/4`` runs the second of four file groups.

Whole test files stay together so module-scoped fixtures are built once.
Files are assigned round-robin in path order, which keeps the split stable
and roughly balanced. Without ``--shard`` nothing changes.
"""
from __future__ import annotations


def pytest_addoption(parser):
    parser.addoption('--shard', default=None, help='Run shard K of N test files, written K/N (1-based).')


def pytest_collection_modifyitems(config, items):
    value = config.getoption('--shard')
    if not value:
        return
    index, total = (int(part) for part in value.split('/'))
    if not 1 <= index <= total:
        raise ValueError(f'invalid --shard {value}')
    files = sorted({item.nodeid.split('::', 1)[0] for item in items})
    chosen = {name for position, name in enumerate(files) if position % total == index - 1}
    keep = [item for item in items if item.nodeid.split('::', 1)[0] in chosen]
    dropped = [item for item in items if item.nodeid.split('::', 1)[0] not in chosen]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = keep
