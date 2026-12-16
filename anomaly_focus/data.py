"""Load the ULB/Worldline card dataset and build past-only features.

Every engineered feature of transaction ``i`` is computed only from
transactions that happened before ``i`` (strictly earlier position in the
chronological order) and never from labels, so it is available at scoring
time and cannot leak the outcome.
"""
from collections import defaultdict, deque
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/card_payments/raw/creditcard.arff'
RAW_SHA256 = 'fdaf12730dc1fc426f318b71349f24f5c5fd00aa1152940be7e7509ae3d89d2a'
SOURCE = {
    'name': 'ULB/Worldline Avrupa kart işlemleri (Eylül 2013)',
    'openml_id': 1597,
    'url': 'https://www.openml.org/d/1597',
    'citation': 'Dal Pozzolo, Caelen, Johnson, Bontempi (2015), Calibrating Probability with '
                'Undersampling for Unbalanced Classification, IEEE SSCI.',
    'label_meaning': 'Bankanın soruşturmasıyla doğrulanmış sahtecilik (1) / meşru (0).',
    'limits': [
        'V1–V28 gizlilik nedeniyle kaynakta PCA ile anonimleştirilmiştir; anlamları yayımlanmamıştır.',
        'Kart, müşteri veya işyeri kimliği yoktur; kart bazlı davranış geçmişi kurulamaz.',
        'Time alanı ilk işlemden geçen saniyedir; takvim saati değildir.',
    ],
}

V = [f'V{i}' for i in range(1, 29)]
PAST_FEATURES = ['prev_nn1', 'prev_nn5', 'prev_close_cnt', 'same_amt_1h', 'tx_last10m']
FEATURES = V + ['log_amount', 'hour'] + PAST_FEATURES

LABELS = {
    **{v: f'{v} (anonim bileşen)' for v in V},
    'log_amount': 'İşlem tutarı',
    'hour': 'Başlangıca göre saat dilimi',
    'prev_nn1': 'Son 1 saatteki en benzer işleme uzaklık',
    'prev_nn5': 'Son 1 saatteki 5. en benzer işleme uzaklık',
    'prev_close_cnt': 'Son 1 saatte çok benzer işlem sayısı',
    'same_amt_1h': 'Son 1 saatte aynı tutarlı işlem sayısı',
    'tx_last10m': 'Son 10 dakikadaki toplam işlem hacmi',
}


def file_sha256(path):
    digest = sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load(path=RAW, verify=True):
    """Return transactions in chronological order with a stable ``tx_id``.

    ``tx_id`` is the zero-based row position in the published source file, so
    every finding can be traced back to the original record.
    """
    path = Path(path)
    if verify and file_sha256(path) != RAW_SHA256:
        raise ValueError('Kaynak dosyanın SHA-256 özeti beklenen yayın sürümüyle eşleşmiyor.')
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            if line.strip().lower() == '@data':
                break
        frame = pd.read_csv(handle, header=None, quotechar="'")
    frame.columns = ['Time'] + V + ['Amount', 'Class']
    if frame.isna().any().any():
        raise ValueError('Kaynakta eksik değer bulundu; şema beklenenden farklı.')
    frame['Class'] = frame['Class'].astype(int)
    if not set(frame['Class'].unique()) <= {0, 1}:
        raise ValueError('Etiket alanı yalnız 0/1 olmalı.')
    frame.insert(0, 'tx_id', np.arange(len(frame)))
    frame = frame.sort_values(['Time', 'tx_id'], kind='stable').reset_index(drop=True)
    return frame


def add_features(frame, scale_rows=None, window=12000, horizon=3600, batch=500, test_share=0.2, folds=5):
    """Add model features.

    ``scale_rows`` bounds the rows used for distance scaling. The default is the
    first forward-chaining block, which precedes every validation block.
    Each row looks back over at most ``window`` earlier rows and ``horizon``
    seconds; the busiest hour of the source has about 10,600 transactions, so
    the time horizon, not the row cap, is binding.
    Features are returned as float32, the precision every model and the
    explanation code use, so scores and TreeSHAP see identical inputs.
    """
    frame = frame.copy()
    n = len(frame)
    frame['log_amount'] = np.log1p(frame['Amount'])
    frame['hour'] = (frame['Time'] // 3600) % 24
    scale_rows = scale_rows or max(1, int(n * (1 - test_share)) // folds)
    x = frame[V + ['log_amount']].to_numpy(np.float64)
    mu = x[:scale_rows].mean(0)
    sd = x[:scale_rows].std(0) + 1e-6
    z = ((x - mu) / sd).astype(np.float32)
    t = frame['Time'].to_numpy()
    sq = (z.astype(np.float64) ** 2).sum(1)
    nn1 = np.full(n, np.nan, np.float32)
    nn5 = np.full(n, np.nan, np.float32)
    close = np.zeros(n, np.float32)
    for start in range(0, n, batch):
        end = min(n, start + batch)
        low = max(0, start - window)
        d2 = sq[start:end, None] + sq[None, low:end] - 2 * (z[start:end].astype(np.float64) @ z[low:end].T.astype(np.float64))
        rows = np.arange(start, end)[:, None]
        cols = np.arange(low, end)[None, :]
        earlier = (cols < rows) & (cols >= rows - window) & (t[None, low:end] >= t[start:end, None] - horizon)
        d2 = np.where(earlier, np.maximum(d2, 0), np.inf)
        part = np.partition(d2, 4, axis=1)[:, :5] if d2.shape[1] >= 5 else np.sort(d2, axis=1)
        part = np.sort(part, axis=1)
        nn1[start:end] = np.sqrt(part[:, 0])
        if part.shape[1] >= 5:
            nn5[start:end] = np.sqrt(part[:, 4])
        close[start:end] = (d2 < 4.0).sum(1)
    nn1[~np.isfinite(nn1)] = np.nan
    nn5[~np.isfinite(nn5)] = np.nan
    frame['prev_nn1'] = nn1
    frame['prev_nn5'] = nn5
    frame['prev_close_cnt'] = close
    amounts = frame['Amount'].to_numpy()
    same = np.zeros(n, np.float32)
    recent = defaultdict(deque)
    for i in range(n):
        queue = recent[amounts[i]]
        while queue and queue[0] < t[i] - horizon:
            queue.popleft()
        same[i] = len(queue)
        queue.append(t[i])
    frame['same_amt_1h'] = same
    frame['tx_last10m'] = (np.arange(n) - np.searchsorted(t, t - 600, side='left')).astype(np.float32)
    frame[FEATURES] = frame[FEATURES].astype(np.float32)
    frame.attrs['scale'] = {'mu': mu.tolist(), 'sd': sd.tolist(), 'rows': scale_rows}
    return frame


def chronological_split(n, test_share=0.2, folds=5):
    """Development/test cut plus forward-chaining blocks inside development."""
    cut = int(n * (1 - test_share))
    blocks = np.array_split(np.arange(cut), folds)
    return cut, blocks
