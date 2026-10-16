"""Opt-in view for the separate v2 experiment and its strictly earlier evidence."""
import json

import numpy as np
import pandas as pd

from .pair_integrity_v2 import verify
from .service import InvoiceBenchmarkService, _value
from .source import SOURCE_PATH


class InvoicePairBenchmarkService(InvoiceBenchmarkService):
    def __init__(self, root):
        super().__init__(root)
        controls = self.report['controls']
        self.pair_output = self.root / 'outputs/synb2b_pairs_v2'
        manifest = verify(self.root, self.pair_output)
        self.report = json.loads((self.pair_output / 'report.json').read_text(encoding='utf8'))
        self.report.update(analysis_id=manifest['analysis_id'], controls=controls)
        self.manifest = manifest
        self.features = pd.read_parquet(self.pair_output / 'features.parquet')
        self.pair_evidence = pd.read_parquet(self.pair_output / 'pair_evidence.parquet')
        predictions = pd.read_parquet(self.pair_output / 'predictions.parquet')
        if (not self.events.index.equals(self.features.index) or not self.events.index.equals(self.pair_evidence.index)
                or not self.events.index.equals(predictions.index)):
            raise ValueError('Pair-context evidence is misaligned')
        selected = self.report['selected_model']
        self.events['score'] = predictions[selected + '_score']
        self.events['predicted'] = predictions[selected + '_flag'].astype(bool)
        self.events['outcome'] = np.select([
            self.events.label.eq(1) & self.events.predicted,
            self.events.label.eq(0) & self.events.predicted,
            self.events.label.eq(1) & ~self.events.predicted], ['tp', 'fp', 'fn'], default='tn')
        raw = pd.read_parquet(self.root / SOURCE_PATH)
        # Label/topology columns are not exposed as reference evidence inputs.
        self.reference_events = raw.set_index('transaction_id').loc[:, [
            'timestamp', 'invoice_id', 'datetime_utc', 'buyer_id', 'supplier_id', 'amount',
            'payment_terms_days', 'supplier_bank_account']]
        extra = [self.root / 'invoice_benchmark/pair_service_v2.py', *[path for path in self.pair_output.rglob('*') if path.is_file()]]
        self._fingerprints.update({str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in extra})

    def assert_unchanged(self):
        super().assert_unchanged()
        verify(self.root, self.pair_output)

    def evidence(self, identity):
        result = super().evidence(identity)
        trace = self.pair_evidence.loc[identity]
        key = trace['same_context_reference_id']
        if pd.isna(key):
            key = trace['nearest_reference_id']
        result['pair_reference'] = None
        if pd.notna(key):
            reference = self.reference_events.loc[key]
            current = self.reference_events.loc[identity]
            if (reference.timestamp >= current.timestamp or reference.buyer_id != current.buyer_id
                    or reference.supplier_id != current.supplier_id):
                raise ValueError('Invoice pair reference is not strictly past on the same edge')
            result['pair_reference'] = {'transaction_id': str(key),
                **{name: _value(value) for name, value in reference.items()},
                'age_days': float((current.timestamp - reference.timestamp) / 86400),
                'relative_amount_gap': float(abs(current.amount - reference.amount) / max(current.amount, reference.amount, 1.)),
                'causal_earlier': True,
                'interpretation': 'Aynı alıcı/satıcı ilişkisinde daha önceki benzer işlem. Benzerlik mükerrerlik veya hile kanıtı değildir.'}
        return result
