"""Label-free batch inference for uploaded ERPsim-shaped CSV data."""
from pathlib import Path

import numpy as np
import pandas as pd

from .advanced import document_features, predict


MAX_UPLOAD_ROWS = 200_000
OPTIONAL_METADATA = {
    'Label', 'Position', 'Transaktionsart', 'Erfassungsuhrzeit',
}


def _schema(raw_dir=None):
    raw = Path(raw_dir) if raw_dir is not None else Path(__file__).resolve().parents[1] / 'data' / 'erpsim' / 'raw'
    info = pd.read_csv(raw / 'column_information.csv', index_col=0).T
    return info, dict(zip(info['ger'], info['en']))


def _canonicalize_columns(frame, categorical, numeric, raw_dir=None):
    if not isinstance(frame, pd.DataFrame):
        raise TypeError('frame must be a pandas DataFrame parsed from the uploaded CSV.')
    if len(frame) > MAX_UPLOAD_ROWS:
        raise ValueError(f'Upload exceeds the {MAX_UPLOAD_ROWS:,}-row limit.')
    if frame.columns.duplicated().any():
        duplicates = frame.columns[frame.columns.duplicated()].tolist()
        raise ValueError(f'Duplicate input columns: {duplicates[:5]}')

    _, german_to_english = _schema(raw_dir)
    renamed = [german_to_english.get(column, column) for column in frame.columns]
    if len(set(renamed)) != len(renamed):
        raise ValueError('Input has duplicate columns after mapping German headers to English.')
    data = frame.copy()
    data.columns = renamed

    required = set(categorical) | set(numeric) | {'Belegnummer'}
    missing = sorted(required - set(data.columns))
    if missing:
        raise ValueError(f'Missing required ERP fields: {missing}')
    allowed = required | OPTIONAL_METADATA
    unknown = sorted(set(data.columns) - allowed)
    if unknown:
        raise ValueError(f'Unsupported input columns: {unknown[:10]}')

    # Label and descriptive metadata are retained only for neither features nor grouping.
    # Keep the original document value separately before normalizing the model frame.
    original_doc = data['Belegnummer'].copy()
    for field in categorical:
        values = data[field].astype('string').str.strip()
        values = values.mask(values.isna() | values.eq(''), '__missing__')
        data[field] = values.str.replace(r'\.0+$', '', regex=True).astype(str)

    for field in numeric:
        raw = data[field]
        text = raw.astype('string').str.strip()
        missing_value = raw.isna() | text.str.casefold().isin({'', 'nan', 'na', 'n/a', 'null', 'none'})
        parsed = pd.to_numeric(raw.mask(missing_value), errors='coerce')
        invalid = ~missing_value & parsed.isna()
        if invalid.any():
            examples = raw[invalid].astype(str).head(3).tolist()
            raise ValueError(f'Invalid numeric values in {field}: {examples}')
        values = parsed.to_numpy(dtype=float, na_value=np.nan)
        if np.isinf(values).any():
            raise ValueError(f'Non-finite numeric values in {field}.')
        data[field] = values

    doc_text = original_doc.astype('string').str.strip()
    doc_missing = original_doc.isna() | doc_text.eq('')
    if doc_missing.any():
        raise ValueError('Belegnummer is required and must be non-empty for every row.')
    # Match source identifier normalization without exposing IDs to the model.
    data['Belegnummer'] = doc_text.str.replace(r'\.0+$', '', regex=True).astype(str)
    return data


def _thresholds(bundle):
    thresholds = bundle.get('thresholds')
    if not isinstance(thresholds, dict) or not {'row', 'document'} <= set(thresholds):
        raise ValueError('Model bundle must contain fixed row and document thresholds.')
    result = {}
    for unit in ('row', 'document'):
        value = float(thresholds[unit])
        if not np.isfinite(value):
            raise ValueError(f'Invalid {unit} threshold in model bundle.')
        result[unit] = value
    return result


def infer(bundle, frame):
    """Score one complete uploaded batch and return row results plus a document queue.

    `bundle` is the object saved by ``advanced.finalize``. `frame` may use the
    publisher's German headers or the English feature names, with Belegnummer
    required in either schema. Label is optional and discarded before scoring.
    """
    categorical = list(bundle.get('categorical', []))
    numeric = list(bundle.get('numeric', []))
    if not categorical or not numeric:
        raise ValueError('Model bundle is missing its categorical/numeric schema.')
    data = _canonicalize_columns(frame, categorical, numeric)
    if data.empty:
        raise ValueError('Upload contains no rows to score.')

    original_doc = data['Belegnummer'].copy()
    data = data.drop(columns=list(OPTIONAL_METADATA), errors='ignore')
    data['source_row'] = np.arange(len(data), dtype=np.int64)
    data['record_id'] = 'upload:row:' + data['source_row'].astype(str)
    data['document_id'] = 'upload:' + original_doc.astype(str)

    # The feature engineer and document aggregation receive no label or optional
    # descriptive metadata. document_id is used only to assemble full snapshots.
    engineer = bundle.get('engineer')
    models = bundle.get('models')
    thresholds = _thresholds(bundle)
    if engineer is None or not isinstance(models, dict) or not {'row', 'document'} <= set(models):
        raise ValueError('Model bundle must contain the fitted engineer and row/document models.')
    row_features = engineer.transform(data)
    document_matrix, document_categorical = document_features(
        data, row_features, categorical,
    )
    row_scores = np.asarray(predict(models['row'], row_features), dtype=float)
    doc_scores = np.asarray(predict(models['document'], document_matrix), dtype=float)
    if len(row_scores) != len(data) or len(doc_scores) != len(document_matrix):
        raise ValueError('Model returned a score count that does not match the upload.')
    if not np.isfinite(row_scores).all() or not np.isfinite(doc_scores).all():
        raise ValueError('Model produced non-finite scores.')

    doc_score = pd.Series(doc_scores, index=document_matrix.index, name='document_score')
    row_results = pd.DataFrame({
        'record_id': data['record_id'].to_numpy(),
        'document_id': data['document_id'].to_numpy(),
        'source_row': data['source_row'].to_numpy(),
        'Belegnummer': original_doc.to_numpy(),
    })
    for field in ('Position', 'Transaktionsart'):
        if field in frame.columns:
            row_results[field] = frame[field].to_numpy()
        else:
            # German publisher headers map to English names in `data`.
            info, german_to_english = _schema()
            original_name = next((g for g, e in german_to_english.items() if e == field), None)
            if original_name is not None and original_name in frame.columns:
                row_results[field] = frame[original_name].to_numpy()
    row_results['row_score'] = row_scores
    row_results['row_flag'] = row_scores >= thresholds['row']
    row_results['document_score'] = data['document_id'].map(doc_score).to_numpy()
    row_results['document_flag'] = row_results['document_score'] >= thresholds['document']

    document_queue = row_results.groupby('document_id', sort=True).agg(
        Belegnummer=('Belegnummer', 'first'),
        rows=('record_id', 'size'),
    )
    document_queue['score'] = doc_score.reindex(document_queue.index)
    document_queue['flag'] = document_queue['score'] >= thresholds['document']
    document_queue = document_queue.sort_values(
        ['score', 'document_id'], ascending=[False, True], kind='stable',
    ).reset_index()
    return {
        'rows': row_results,
        'documents': document_queue,
        'thresholds': thresholds,
    }
