import numpy as np
import pandas as pd

from ledger_benchmark.peers import PEER_COLUMNS, build_peer_features, fit_peers


def entries(amounts, *, user='alice', prefix='e', start='2023-01-02'):
    rows=[]
    for i, amount in enumerate(amounts):
        for account,side in [('1000','D'),('2000','C')]:
            rows.append({'posting_id':prefix+str(i), 'document_date':start,
                         'entered_date':pd.Timestamp(start)+pd.Timedelta(days=2,hours=10),
                         'gl_account':account,'cd_flag':side,'user':user,'amount':amount})
    return pd.DataFrame(rows)


def test_peer_norms_use_training_amount_and_lag_not_current_batch():
    reference=fit_peers(entries([100]*40))
    current=entries([100,10000],prefix='new',start='2024-01-02')
    actual=build_peer_features(current,reference)
    assert actual.loc['new0','peer_signature_amount_delta']==0
    assert actual.loc['new1','peer_signature_amount_delta']>4
    assert actual.loc['new1','peer_signature_lag_delta']==0
    with_outlier=pd.concat([current,entries([1e10],prefix='outsider',user='new')])
    pd.testing.assert_frame_equal(actual,build_peer_features(with_outlier,reference).loc[actual.index])


def test_peer_features_metadata_shuffle_and_fixed_schema():
    train=entries([100,200]*20)
    ref=fit_peers(train)
    current=entries([300,100],prefix='v',user='unseen')
    initial=build_peer_features(current,ref)
    changed=current.assign(label=1,marking=8,weekend=True,text='anomaly',posting_id=current.posting_id)
    pd.testing.assert_frame_equal(initial,build_peer_features(changed.sample(frac=1,random_state=1),ref))
    assert list(initial)==PEER_COLUMNS
    assert np.isfinite(initial.to_numpy()).all()
    assert initial.peer_users_unknown.eq(1).all()


def test_low_support_uses_global_distribution_and_keeps_support_separate():
    common=entries([100]*40)
    rare=entries([100000],prefix='rare',user='bob')
    rare['gl_account']=rare.gl_account.map({'1000':'9000','2000':'8000'})
    ref=fit_peers(pd.concat([common,rare]))
    row=build_peer_features(rare,ref).iloc[0]
    assert row.peer_signature_unknown==0
    assert row.peer_signature_support_log==np.log1p(1)
    assert row.peer_signature_amount_delta>5
