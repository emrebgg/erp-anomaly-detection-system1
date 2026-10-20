"""Cache the verified large archive without inventing labels for unknown rows."""
import hashlib
import json
from pathlib import Path
import warnings

import pandas as pd

from finrca_benchmark.core import read, sha, write_once

SOURCE_SHA256 = 'fb660073a9bee5cd5eae992718b675c07863147ad28cf386e2af5f191b82f588'


def cache(root):
    import rdata
    root = Path(root).resolve()
    folder = root / 'data/research_2026_10_19'
    path = folder / 'cartels_rdata.Rdata'
    if sha(path) != SOURCE_SHA256:
        raise ValueError('Different Rdata source')
    if (folder / 'cartel_cache_manifest.json').exists():
        raise FileExistsError('Preserve verified cache')
    print('Reading pinned Rdata; no publisher R code executes', flush=True)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        objects = rdata.read_rda(path)
    frame = objects['df_full']
    if not isinstance(frame, pd.DataFrame) or len(frame) != 3861477 or len(frame.columns) != 22:
        raise ValueError('Source shape differs from independent audit')
    expected = {'True': 8045, 'False': 10762, '<MISSING>': 3842670}
    counts = {str(k): int(v) for k, v in frame.is_cartel.astype('string').fillna('<MISSING>').value_counts().items()}
    if counts != expected:
        raise ValueError('Source target counts differ')
    entries = {}
    for name, subset in [('cartels_full.parquet', frame), ('cartels_labeled.parquet', frame.loc[frame.is_cartel.notna()])]:
        target = folder / name
        if target.exists():
            raise FileExistsError('Preserve existing source cache ' + name)
        print('Writing verified cache', name, len(subset), flush=True)
        subset.to_parquet(target, index=False, compression='zstd')
        restored = pd.read_parquet(target)
        pd.testing.assert_frame_equal(restored, subset.reset_index(drop=True), check_dtype=True)
        entries[name] = {'rows': len(subset), 'bytes': target.stat().st_size, 'sha256': sha(target)}
        del restored
    manifest = {'source_url': 'https://zenodo.org/records/17595875', 'source_sha256': SOURCE_SHA256,
                'label_counts_before_filters': counts, 'unlabeled_are_negatives': False,
                'files': entries, 'publisher_code_executed': False,
                'dtypes': {c: str(t) for c, t in frame.dtypes.items()},
                'date_note': 'R Date constructor warnings preserved. Cached values are exactly as read, NOT yet validated calendar dates. No model features or splits prepared.',
                'parser_warnings': sorted({str(w.message) for w in captured}), 'code_sha256': sha(Path(__file__))}
    write_once(folder / 'cartel_cache_manifest.json', manifest)
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    cache(Path.cwd())
