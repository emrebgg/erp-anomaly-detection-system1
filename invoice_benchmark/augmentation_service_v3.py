"""Fresh-network cases, collision-safe IDs and strictly earlier source references."""
import json

import numpy as np
import pandas as pd

from .augmentation_integrity_v3 import verify
from .augmentation_protocol_v3 import TEST_SEEDS
from .service import InvoiceBenchmarkService, _value


def network_index(frame, seed):
    result = frame.copy()
    result.index = pd.Index([f'{seed}:{identity}' for identity in frame.index], name='transaction_id')
    return result


class AugmentedInvoiceService(InvoiceBenchmarkService):
    def __init__(self, root):
        super().__init__(root)
        controls = self.report['controls']
        self.augmented_output = self.root / 'outputs/synb2b_augmented_v3'
        manifest = verify(self.root, self.augmented_output)
        self.report = json.loads((self.augmented_output / 'report.json').read_text(encoding='utf8'))
        self.report.update(analysis_id=manifest['analysis_id'], controls=controls)
        self.manifest = manifest
        events, features, traces, predictions = [], [], [], []
        for seed in TEST_SEEDS:
            folder = self.augmented_output / 'networks' / str(seed)
            raw = pd.read_parquet(folder / 'source.parquet').set_index('transaction_id')
            raw['source_transaction_id'] = raw.index.astype(str)
            raw['network_seed'] = seed
            items = [raw, pd.read_parquet(folder / 'features.parquet'),
                     pd.read_parquet(folder / 'pair_evidence.parquet'), pd.read_parquet(folder / 'predictions.parquet')]
            if any(not raw.index.equals(item.index) for item in items):
                raise ValueError('Augmented case evidence is misaligned')
            for destination, item in zip((events, features, traces, predictions), items):
                destination.append(network_index(item, seed))
        self.events, self.features = pd.concat(events), pd.concat(features)
        self.pair_evidence, scores = pd.concat(traces), pd.concat(predictions)
        if len(self.events) != 500000 or self.events.index.duplicated().any():
            raise ValueError('Augmented case population/namespace differs')
        selected = self.report['selected_model']
        self.events['score'] = scores[selected + '_score']
        self.events['predicted'] = scores[selected + '_flag'].astype(bool)
        self.events['label'] = self.events.fraud_injected.astype(int)
        self.events['topology'] = self.events.fraud_topology
        self.events['outcome'] = np.select([
            self.events.label.eq(1) & self.events.predicted,
            self.events.label.eq(0) & self.events.predicted,
            self.events.label.eq(1) & ~self.events.predicted], ['tp', 'fp', 'fn'], default='tn')
        self.reference_events = self.events.loc[:, ['timestamp', 'invoice_id', 'datetime_utc', 'buyer_id', 'supplier_id',
            'amount', 'payment_terms_days', 'supplier_bank_account', 'network_seed', 'source_transaction_id']]
        extra = [self.root / 'invoice_benchmark/augmentation_service_v3.py',
                 *[path for path in self.augmented_output.rglob('*') if path.is_file()]]
        self._fingerprints.update({str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in extra})

    def assert_unchanged(self):
        super().assert_unchanged()
        verify(self.root, self.augmented_output)

    @staticmethod
    def _event(identity, row):
        return {**InvoiceBenchmarkService._event(identity, row),
                'network_seed': _value(row.network_seed), 'source_transaction_id': str(row.source_transaction_id),
                'supplier_bank_account': _value(row.supplier_bank_account)}

    def evidence(self, identity):
        result = super().evidence(identity)
        current = self.reference_events.loc[identity]
        trace = self.pair_evidence.loc[identity]
        raw_key = trace['same_context_reference_id']
        if pd.isna(raw_key):
            raw_key = trace['nearest_reference_id']
        result['pair_reference'] = None
        if pd.notna(raw_key):
            key = f'{int(current.network_seed)}:{raw_key}'
            reference = self.reference_events.loc[key]
            if (reference.timestamp >= current.timestamp or reference.network_seed != current.network_seed
                    or reference.buyer_id != current.buyer_id or reference.supplier_id != current.supplier_id):
                raise ValueError('Augmented reference is not strictly earlier in the same network/relationship')
            result['pair_reference'] = {'transaction_id': key, **{name: _value(value) for name, value in reference.items()},
                'age_days': float((current.timestamp - reference.timestamp) / 86400),
                'relative_amount_gap': float(abs(current.amount - reference.amount) / max(current.amount, reference.amount, 1.)),
                'causal_earlier': True,
                'interpretation': 'Aynı ağ/alıcı/satıcı ilişkisindeki daha eski ham işlem. Benzerlik tek başına hile kanıtı değildir.'}
        return result
