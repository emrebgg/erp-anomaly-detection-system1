"""Pinned published inputs; explicit preparation only, never API downloads."""
from pathlib import Path
import hashlib
import io
import zipfile

import numpy as np
import pandas as pd
import requests
from sklearn.model_selection import train_test_split

from invoice_benchmark.source import obtain as obtain_synb, load as load_synb
from invoice_benchmark.features import RAW_FIELDS, build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from invoice_benchmark.pair_models_v2 import COLUMNS

SHILL_URL = 'https://archive.ics.uci.edu/static/public/562/shill+bidding+dataset.zip'
SHILL_SHA = 'f76ed5d0223a7f1a36a80bedcccc2beff080e27fd6873cab0ea74253730600db'
SHILL_ZIP_SHA = '7502def8fd2293835db6adff516e7eed4636fa18cb29df3b8a44b02f42d9087c'
SHILL_FEATURES = ['Bidder_Tendency', 'Bidding_Ratio', 'Successive_Outbidding', 'Last_Bidding',
    'Auction_Bids', 'Starting_Price_Average', 'Early_Bidding', 'Winning_Ratio', 'Auction_Duration']
SOURCE_PAGES = {'synb2b': 'https://zenodo.org/records/21668281',
    'shill': 'https://archive.ics.uci.edu/dataset/562/shill+bidding+dataset'}
PAPER_URL = 'https://zenodo.org/api/records/21670659/files/synb2b_paper.tex/content'
PAPER_SHA = 'aa8549abdcb0c1d73fd0ab8cbd71bea6e3da1ad26d89845cb99552b7e5e688f1'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for part in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def obtain_shill(root):
    folder = Path(root) / 'data/domain_benchmark/raw'
    path = folder / 'shill.csv'
    if not path.exists():
        r = requests.get(SHILL_URL, timeout=60)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != SHILL_ZIP_SHA:
            raise ValueError('Shill source archive differs')
        # Read one exact member, never extract paths from the archive.
        content = zipfile.ZipFile(io.BytesIO(r.content)).read('Shill Bidding Dataset.csv')
        if hashlib.sha256(content).hexdigest() != SHILL_SHA:
            raise ValueError('Shill source CSV differs')
        folder.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if digest(path) != SHILL_SHA:
        raise ValueError('Shill source CSV differs')
    frame = pd.read_csv(path)
    if len(frame) != 6321 or frame.Class.value_counts().to_dict() != {0: 5646, 1: 675} or not frame.Record_ID.is_unique:
        raise ValueError('Shill source labels/identities differ')
    return frame


def source_files(root):
    return ['data/synb2b/raw/synb2b_fraud.parquet', 'data/domain_benchmark/raw/shill.csv',
        'data/domain_benchmark/raw/synb2b_paper.tex', 'data/domain_benchmark/derived/synb2b_features.parquet']


def prepare(root):
    root = Path(root)
    frame = load_synb(obtain_synb(root))
    obtain_shill(root)
    paper = root / 'data/domain_benchmark/raw/synb2b_paper.tex'
    if not paper.exists():
        response = requests.get(PAPER_URL, timeout=60)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != PAPER_SHA:
            raise ValueError('Published paper differs')
        paper.parent.mkdir(parents=True, exist_ok=True)
        paper.write_bytes(response.content)
    if digest(paper) != PAPER_SHA:
        raise ValueError('Published paper differs')
    path = root / 'data/domain_benchmark/derived/synb2b_features.parquet'
    if not path.exists():
        predictors = frame[['transaction_id', *RAW_FIELDS]]
        features = build_features(predictors).join(build_pair_features(predictors)[0])[COLUMNS]
        path.parent.mkdir(parents=True, exist_ok=True)
        features.to_parquet(path)
    return datasets(root)


def datasets(root):
    root = Path(root)
    synb = load_synb(root / 'data/synb2b/raw/synb2b_fraud.parquet')
    raw = synb[['amount', 'payment_terms_days', 'supplier_age_days', 'supplier_category', 'buyer_country']].copy()
    raw[['supplier_category', 'buyer_country']] = raw[['supplier_category', 'buyer_country']].astype(str)
    raw.index = synb.transaction_id
    context = pd.read_parquet(root / 'data/domain_benchmark/derived/synb2b_features.parquet').loc[synb.transaction_id, COLUMNS]
    if context.shape != (100000, 74) or not context.index.equals(raw.index):
        raise ValueError('Causal SynB2B features misaligned')
    # Published paper: positional chronological 70/30; no equal timestamp crosses.
    if synb.timestamp.iloc[69999] >= synb.timestamp.iloc[70000]:
        raise ValueError('Published split crosses equal timestamps')
    actual_age = ((synb.timestamp - synb.groupby('supplier_id').timestamp.transform('min')) / 86400).round(2)
    if not np.allclose(actual_age, synb.supplier_age_days, atol=1e-9):
        raise ValueError('Published raw age is not observed first-seen age')
    shill = obtain_shill(root)
    auctions = shill.groupby('Auction_ID', sort=True).Class.max()
    train, test = train_test_split(auctions.index.to_numpy(), test_size=.3, stratify=auctions.to_numpy(), random_state=20261018)
    fit = np.flatnonzero(shill.Auction_ID.isin(train))
    held = np.flatnonzero(shill.Auction_ID.isin(test))
    if set(shill.iloc[fit].Auction_ID) & set(shill.iloc[held].Auction_ID):
        raise ValueError('Shill auction leakage')
    signature = pd.util.hash_pandas_object(shill[SHILL_FEATURES], index=False)
    return {'synb2b': {'name': 'synb2b', 'raw': raw, 'context': context, 'y': synb.fraud_injected.to_numpy(int),
        'source_id': synb.transaction_id.to_numpy(str), 'groups': synb.supplier_id.to_numpy(str),
        'train': np.arange(70000), 'test': np.arange(70000, 100000), 'categorical': ['supplier_category', 'buyer_country'],
        'topology': synb.fraud_topology.fillna('normal').to_numpy(str),
        'audit': {'rows': 100000, 'train_rows': 70000, 'train_positives': int(synb.fraud_injected.iloc[:70000].sum()),
            'test_rows': 30000, 'test_positives': int(synb.fraud_injected.iloc[70000:].sum()),
            'strict_time_boundary': True, 'test_previously_seen': True, 'labels': 'Fully synthetic injected topology labels; not real company fraud.',
            'source_url': SOURCE_PAGES['synb2b']}},
        'shill': {'name': 'shill', 'raw': shill[SHILL_FEATURES], 'context': shill[SHILL_FEATURES], 'y': shill.Class.to_numpy(int),
            'source_id': shill.Record_ID.to_numpy(str), 'groups': shill.Auction_ID.to_numpy(str),
            'train': fit, 'test': held, 'categorical': [], 'topology': None,
            'audit': {'rows': len(shill), 'train_rows': len(fit), 'train_positives': int(shill.Class.iloc[fit].sum()),
                'test_rows': len(held), 'test_positives': int(shill.Class.iloc[held].sum()),
                'shared_auctions': 0, 'shared_bidders': len(set(shill.Bidder_ID.iloc[fit]) & set(shill.Bidder_ID.iloc[held])),
                'shared_predictor_vectors': len(set(signature.iloc[fit]) & set(signature.iloc[held])),
                'test_previously_seen': False, 'labels': 'Publisher behavioural/clustering labels on scraped eBay bid-in-auction records; not judicial fraud truth.',
                'scope': 'Completed-auction feature classification. No raw timestamp history; source features may use full cohort. Same bidders can cross auction roles; not unseen-bidder or prospective detection.',
                'source_url': SOURCE_PAGES['shill']}}}
