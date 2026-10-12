"""Complete-order aggregates without treating anonymized IDs as amounts."""
from __future__ import annotations

import numpy as np
import pandas as pd

HEADER_REQUIRED = ['SALESDOCUMENT', 'CREATIONTIMESTAMP', 'SALESDOCUMENTTYPE', 'SALESORGANIZATION',
                   'TRANSACTIONCURRENCY', 'CUSTOMERPAYMENTTERMS', 'SHIPPINGCONDITION']
ITEM_REQUIRED = ['ID', 'SALESDOCUMENT', 'CREATIONTIMESTAMP', 'PRODUCT', 'PLANT', 'SHIPPINGPOINT',
                 'SOLDTOPARTY', 'SHIPTOPARTY', 'BILLTOPARTY', 'PAYERPARTY']
PARTIES = ['SOLDTOPARTY', 'SHIPTOPARTY', 'BILLTOPARTY', 'PAYERPARTY']


def prepare_orders(headers, items, customers, addresses):
    for frame, fields in [(headers, HEADER_REQUIRED), (items, ITEM_REQUIRED),
                          (customers, ['CUSTOMER', 'ADDRESSID']), (addresses, ['ADDRESSID'])]:
        if set(fields) - set(frame):
            raise ValueError('Missing SALT source columns: ' + str(sorted(set(fields) - set(frame))))
    for frame, key in [(headers, 'SALESDOCUMENT'), (items, 'ID'), (customers, 'CUSTOMER'), (addresses, 'ADDRESSID')]:
        if frame[key].isna().any() or frame[key].duplicated().any():
            raise ValueError('Source primary key is missing or not unique: ' + key)
    h = headers.copy().set_index('SALESDOCUMENT', drop=False)
    h.index.name = 'document_index'
    i = items.copy()
    h['CREATIONTIMESTAMP'] = pd.to_datetime(h.CREATIONTIMESTAMP, errors='raise')
    i['CREATIONTIMESTAMP'] = pd.to_datetime(i.CREATIONTIMESTAMP, errors='raise')
    if h.CREATIONTIMESTAMP.isna().any() or i.CREATIONTIMESTAMP.isna().any():
        raise ValueError('Missing source timestamps; complete-order temporal splitting is not possible')
    orphan_items = i.loc[~i.SALESDOCUMENT.isin(h.index)].copy()
    linked = i.loc[i.SALESDOCUMENT.isin(h.index)]
    group = linked.groupby('SALESDOCUMENT', sort=False, observed=True)
    h['item_count'] = group.size().reindex(h.index, fill_value=0)
    for name, field in [('product_count', 'PRODUCT'), ('plant_count', 'PLANT'),
                        ('shipping_point_count', 'SHIPPINGPOINT'), ('sold_to_count', 'SOLDTOPARTY')]:
        h[name] = group[field].nunique().reindex(h.index, fill_value=0)
    # A mixed-party order is not declared invalid. Its customer-specific profile falls back.
    first_customer = group.SOLDTOPARTY.first().reindex(h.index)
    h['customer_id'] = first_customer.astype('Int64').astype('string').fillna('<MISSING>')
    h.loc[h.sold_to_count.gt(1), 'customer_id'] = '<MULTIPLE>'
    h['role_count'] = sum(group[field].nunique().reindex(h.index, fill_value=0) for field in PARTIES)
    h['first_item_created'] = group.CREATIONTIMESTAMP.min().reindex(h.index)
    h['last_item_created'] = group.CREATIONTIMESTAMP.max().reindex(h.index)
    h['available_at'] = pd.concat([h.CREATIONTIMESTAMP, h.last_item_created], axis=1).max(axis=1)
    span = (h.last_item_created - h.first_item_created).dt.total_seconds().div(3600).fillna(0)
    gap = (h.last_item_created - h.CREATIONTIMESTAMP).dt.total_seconds().div(3600).fillna(0)
    h['header_item_gap_hours'] = gap
    for feature, source in [('log_items', 'item_count'), ('log_products', 'product_count'),
                            ('log_plants', 'plant_count'), ('log_shipping_points', 'shipping_point_count'),
                            ('log_sold_to_count', 'sold_to_count'), ('log_role_count', 'role_count')]:
        h[feature] = np.log1p(h[source])
    h['log_span_hours'] = np.log1p(span.clip(lower=0))
    h['log_header_item_gap_hours'] = np.log1p(gap.abs())
    known_customer = set(customers.CUSTOMER)
    missing_party = pd.Series(False, index=linked.index)
    missing_role = pd.Series(False, index=linked.index)
    for field in PARTIES:
        # RelBench -1/null is a missing FK sentinel, not a non-existent customer record.
        present = linked[field].notna() & linked[field].ge(0)
        missing_party |= present & ~linked[field].isin(known_customer)
        missing_role |= ~present
    h['unresolved_customer_ref'] = missing_party.groupby(linked.SALESDOCUMENT).any().reindex(h.index, fill_value=False)
    h['missing_party_role'] = missing_role.groupby(linked.SALESDOCUMENT).any().reindex(h.index, fill_value=False)
    unresolved_address = customers.ADDRESSID.notna() & customers.ADDRESSID.ge(0) & ~customers.ADDRESSID.isin(addresses.ADDRESSID)
    bad_customer = set(customers.loc[unresolved_address, 'CUSTOMER'])
    bad_address = linked[PARTIES].isin(bad_customer).any(axis=1)
    h['unresolved_address_ref'] = bad_address.groupby(linked.SALESDOCUMENT).any().reindex(h.index, fill_value=False)
    h['no_items_in_release'] = h.item_count.eq(0)
    h['data_quality'] = h[['unresolved_customer_ref', 'unresolved_address_ref', 'no_items_in_release']].any(axis=1)
    # Missing party roles alone can reflect extraction/anonymization; they are diagnostic only.
    train_end, validation_end, test_end = pd.Timestamp('2019-01-01'), pd.Timestamp('2020-01-01'), pd.Timestamp('2021-01-01')
    h['partition'] = 'outside_window'
    start = h.CREATIONTIMESTAMP
    h.loc[start.ge('2018-01-01') & h.available_at.lt(train_end), 'partition'] = 'train'
    h.loc[start.ge(train_end) & h.available_at.lt(validation_end), 'partition'] = 'validation'
    h.loc[start.ge(validation_end) & h.available_at.lt(test_end), 'partition'] = 'test'
    # Boundary-spanning documents are never assigned by only the header or an item timestamp.
    h['document_id'] = h.SALESDOCUMENT.astype('string')
    return h.reset_index(drop=True), orphan_items
