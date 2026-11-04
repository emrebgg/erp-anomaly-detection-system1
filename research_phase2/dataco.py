"""Public DataCo V5: order-level suspicion classification without outcome fields."""
import numpy as np
import pandas as pd

CATEGORIES = ['Type','Market','Customer Segment','Order Region','Order Country','Shipping Mode']
NUMERIC = {'Order Item Total':'sum','Order Item Quantity':'sum','Product Price':'mean',
           'Order Item Discount Rate':'mean','Days for shipment (scheduled)':'mean'}
REQUIRED = ['Order Id','Order Item Id','Customer Id','order date (DateOrders)','Order Status',*CATEGORIES,*NUMERIC]


def prepare_orders(raw):
    if raw.columns.has_duplicates or not len(raw) or set(REQUIRED)-set(raw):
        raise ValueError('Missing/duplicate public DataCo schema')
    raw=raw[REQUIRED].copy()
    for col in ['Order Id','Order Item Id','Customer Id','Order Status']:
        if raw[col].isna().any() or raw[col].astype(str).str.strip().eq('').any():
            raise ValueError('Missing order/customer/item/status')
    if raw['Order Item Id'].duplicated().any():
        raise ValueError('Duplicate order line item')
    raw['order_time']=pd.to_datetime(raw['order date (DateOrders)'],format='%m/%d/%Y %H:%M',errors='raise')
    raw['target']=raw['Order Status'].eq('SUSPECTED_FRAUD').astype(int)
    grouped=raw.groupby('Order Id',sort=True)
    for col in ['Customer Id','order_time','target',*CATEGORIES]:
        if grouped[col].nunique(dropna=False).gt(1).any():
            raise ValueError('Conflicting order-level '+col)
    result=grouped[['Customer Id','order_time','target',*CATEGORIES]].first().rename(columns={'Customer Id':'customer_id'})
    for col,agg in NUMERIC.items():
        raw[col]=pd.to_numeric(raw[col],errors='raise')
        if np.isinf(raw[col].to_numpy(float)).any():
            raise ValueError('Infinite order amount')
        result['num__'+col]=raw.groupby('Order Id')[col].agg(agg)
    result['num__item_count']=grouped.size()
    result.index=result.index.astype(str)
    return result, {'line_items':len(raw),'orders':len(result),'suspected_orders':int(result.target.sum()),
        'target':'Order Status == SUSPECTED_FRAUD; suspicion, not adjudicated fraud',
        'excluded':'All identifiers/PII/status/delivery/actual-shipping/profit and all non-whitelisted columns'}


def temporal_customer_split(frame):
    times=np.sort(frame.order_time.unique())
    if len(times)<5:
        raise ValueError('Insufficient distinct order timestamps')
    cal_time,test_time=times[int(len(times)*.6)],times[int(len(times)*.8)]
    role=pd.Series('train',index=frame.index)
    role.loc[frame.order_time>=cal_time]='calibration'; role.loc[frame.order_time>=test_time]='test'
    later=set(frame.loc[role.ne('train'),'customer_id']); test_customers=set(frame.loc[role.eq('test'),'customer_id'])
    role.loc[role.eq('train') & frame.customer_id.isin(later)]='purged'
    role.loc[role.eq('calibration') & frame.customer_id.isin(test_customers)]='purged'
    audit={'calibration_start':str(cal_time),'test_start':str(test_time),'purged_rows':int(role.eq('purged').sum()),
           'partitions':{},'customer_overlap':{}}
    for name in ['train','calibration','test']:
        part=frame.loc[role.eq(name)]
        if part.empty: raise ValueError('Empty customer/time partition: '+name)
        audit['partitions'][name]={'rows':len(part),'customers':part.customer_id.nunique(),
            'time_min':str(part.order_time.min()),'time_max':str(part.order_time.max())}
    for a,b in [('train','calibration'),('train','test'),('calibration','test')]:
        overlap=set(frame.loc[role.eq(a),'customer_id']) & set(frame.loc[role.eq(b),'customer_id'])
        if overlap or frame.loc[role.eq(a),'order_time'].max()>=frame.loc[role.eq(b),'order_time'].min():
            raise ValueError('Customer/time leakage')
        audit['customer_overlap'][a+':'+b]=0
    return role,audit


def predictor_frame(orders, without_payment_type=False):
    cats=[c for c in CATEGORIES if not (without_payment_type and c=='Type')]
    return orders[[*cats,*[c for c in orders if c.startswith('num__')]]].copy()


def encode_fit(train):
    categories={c:sorted(train[c].dropna().astype(str).unique()) for c in train if not c.startswith('num__')}
    return {'categories':categories,'numeric':[c for c in train if c.startswith('num__')]}


def encode(frame, state):
    values=[pd.to_numeric(frame[c],errors='raise').to_numpy(float) for c in state['numeric']]
    names=list(state['numeric'])
    for col,choices in state['categories'].items():
        for i,value in enumerate(choices):
            values.append(frame[col].astype('string').eq(value).fillna(False).to_numpy(float))
            names.append(col+'__'+str(i))
    return pd.DataFrame(np.column_stack(values),index=frame.index,columns=names,dtype='float32')
