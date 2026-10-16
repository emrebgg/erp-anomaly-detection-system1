"""Read-only labelled invoice benchmark with source evidence and error cases."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .integrity import verify
from .controls_integrity_v2 import verify as verify_controls
from .source import TOPOLOGIES


class InvoiceCaseNotFound(LookupError):
    pass


class InvoiceBenchmarkService:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.output = self.root / 'outputs/synb2b_v1'
        self.controls_output = self.root / 'outputs/invoice_controls_v2'
        self.manifest = verify(self.root, self.output)
        self.controls_manifest = verify_controls(self.root, self.controls_output)
        self.report = json.loads((self.output / 'report.json').read_text(encoding='utf8'))
        self.report['analysis_id'] = self.manifest['analysis_id']
        self.report['controls'] = json.loads((self.controls_output / 'report.json').read_text(encoding='utf8'))
        self.report['controls']['analysis_id'] = self.controls_manifest['analysis_id']
        self.controls = json.loads((self.controls_output / 'cases.json').read_text(encoding='utf8'))
        self.features = pd.read_parquet(self.output / 'features.parquet')
        self.events = pd.read_parquet(self.output / 'events.parquet')
        predictions = pd.read_parquet(self.output / 'predictions.parquet')
        if (self.features.index.duplicated().any() or self.events.index.duplicated().any()
                or not self.events.index.equals(predictions.index) or not self.features.index.equals(predictions.index)):
            raise ValueError('Labelled invoice evidence is misaligned')
        model = self.report['selected_model']
        self.events['score'] = predictions[model + '_score']
        self.events['predicted'] = predictions[model + '_flag'].astype(bool)
        self.events['label'] = self.events.fraud_injected.astype(int)
        self.events['topology'] = self.events.fraud_topology
        self.events['outcome'] = np.select([
            self.events.label.eq(1) & self.events.predicted,
            self.events.label.eq(0) & self.events.predicted,
            self.events.label.eq(1) & ~self.events.predicted], ['tp', 'fp', 'fn'], default='tn')
        self._fingerprints = self._capture()

    def _capture(self):
        files = [self.root / 'invoice_benchmark/service.py']
        for output in (self.output, self.controls_output):
            files += [path for path in output.rglob('*') if path.is_file()]
        return {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in files}

    def assert_unchanged(self):
        for name, wanted in self._fingerprints.items():
            stat = Path(name).stat()
            if (stat.st_size, stat.st_mtime_ns) != wanted:
                raise ValueError('Invoice benchmark changed after load')
        verify(self.root, self.output)
        verify_controls(self.root, self.controls_output)

    def metadata(self):
        self.assert_unchanged()
        return copy.deepcopy(self.report)

    def cases(self, outcome='all', q='', page=1, page_size=20, topology='all'):
        self.assert_unchanged()
        if (outcome not in {'all', 'tp', 'fp', 'fn', 'tn'} or page < 1 or not 1 <= page_size <= 100
                or len(q) > 200 or topology not in {'all', *TOPOLOGIES}):
            raise ValueError('Invalid labelled invoice filters')
        frame = self.events
        if outcome != 'all':
            frame = frame[frame.outcome.eq(outcome)]
        if topology != 'all':
            frame = frame[frame.topology.eq(topology).fillna(False)]
        if q.strip():
            needle = q.strip().casefold()
            mask = pd.Series(False, index=frame.index)
            for column in ('invoice_id', 'buyer_id', 'supplier_id'):
                mask |= frame[column].str.casefold().str.contains(needle, regex=False)
            mask |= frame.index.to_series().str.casefold().str.contains(needle, regex=False)
            frame = frame[mask]
        frame = frame.sort_values(['score', 'invoice_id'], ascending=[False, True], kind='stable')
        subset = frame.iloc[(page - 1) * page_size:page * page_size]
        return {'analysis_id': self.manifest['analysis_id'], 'items': [self._event(index, row) for index, row in subset.iterrows()],
                'total': len(frame), 'page': page, 'page_size': page_size}

    @staticmethod
    def _event(identity, row):
        columns = ('invoice_id', 'datetime_utc', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days',
                   'supplier_category', 'buyer_country', 'label', 'topology', 'score', 'predicted', 'outcome')
        return {'transaction_id': str(identity), **{name: _value(row[name]) for name in columns}}

    def evidence(self, identity):
        self.assert_unchanged()
        if identity not in self.events.index:
            raise InvoiceCaseNotFound('Labelled invoice not found in final period')
        row = self.events.loc[identity]
        features = self.features.loc[identity]
        signals = []
        definitions = [
            ('edge_nearamount_7d_count', 'Yakın tutarlı önceki fatura', 'Aynı alıcı/satıcı ilişkisinde son yedi günün tutar benzerliği; mükerrerlik kesinliği değildir.'),
            ('supplier_bank_changed', 'Satıcı banka hesabı değişimi', 'Yalnız geçmişte görülen hesapla karşılaştırılır; geçerli hesap değişikliği olabilir.'),
            ('edge_terms_delta', 'Geçmiş vadeye göre fark', 'Aynı ilişkinin önceki vadelerinden gün cinsinden fark.'),
            ('bank_prior_supplier_count', 'Aynı hesabı kullanan önceki satıcı', 'Yalnız daha eski olaylardan görülen ortak hesap bağlamıdır; tek başına hile kanıtı değildir.'),
            ('edge_amount_ratio_to_median', 'İlişki geçmişine göre tutar oranı', 'En fazla önceki yirmi işlem tutarının medyanına oran; nedensel açıklama değildir.'),
        ]
        for key, title, meaning in definitions:
            if key in features:
                signals.append({'code': key, 'title': title, 'value': _value(features[key]), 'meaning': meaning})
        return {'analysis_id': self.manifest['analysis_id'], 'event': self._event(identity, row),
                'features': {name: _value(value) for name, value in features.items()}, 'signals': signals,
                'threshold': self.report['selected_threshold']}

    def control_cases(self):
        self.assert_unchanged()
        return {'analysis_id': self.controls_manifest['analysis_id'], 'items': copy.deepcopy(self.controls), 'total': len(self.controls)}


def _value(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value
