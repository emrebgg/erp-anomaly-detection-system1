"""Transaction-level inspection for the context-aware ledger prototype."""
import io
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from .advanced import TYPE_NAMES, score_batch
from .artifacts import active_output

FIELDS = ['posting_id', 'document_date', 'posting_date', 'entered_date', 'gl_account',
          'amount', 'cd_flag', 'user', 'tax_rate', 'ref_id']
FIELD_LABELS = {'context_ref_unknown_count': 'Çözülemeyen referans sayısı',
                'relation_inbound_degree': 'Bu fişe bağlı kaynak fiş sayısı',
                'relation_outgoing_pair_unseen_count': 'Eğitimde görülmeyen bağlantı örüntüsü sayısı',
                'peer_signature_lag_delta': 'Benzer hesap yönlerine göre gecikme sapması (gün)',
                'peer_users_weekday_surprisal': 'Kullanıcının gün örüntüsünden sapma',
                'context_ref_amount_changed_fraction': 'Bağlantılı tutar uyuşmazlığı oranı',
                'context_ref_user_jaccard_mean': 'Bağlantılı kullanıcı benzerliği',
                'context_ref_text_equal_fraction': 'Bağlantılı açıklama eşitliği',
                'context_ref_account_jaccard_mean': 'Bağlantılı hesap benzerliği',
                'context_account_amount_log_delta_max': 'Hesap tutarı referansından en büyük sapma',
                'entered_document_lag_days': 'Belge–giriş gecikmesi (gün)',
                'entered_is_weekend_from_date': 'Hafta sonu girişi',
                'account_unseen_sum': 'Eğitimde görülmeyen hesap satırı',
                'balance_abs': 'Borç/alacak dengesizliği', 'amount_abs_max': 'En büyük satır tutarı'}


@st.cache_data(show_spinner=False)
def read_table(path, modified, kind='parquet'):
    return pd.read_parquet(path) if kind == 'parquet' else pd.read_csv(path, sep=';', dtype={'posting_id': str, 'ref_id': str})


@st.cache_resource(show_spinner=False)
def read_model(path, modified):
    return joblib.load(path)


def explain_component(row, bundle):
    detector = row['detector']
    model = bundle['model'].models[detector]
    keys = bundle['model'].feature_columns[detector]
    features = pd.DataFrame([{k: row[k] for k in keys}])
    if detector == 'reference_consistency':
        return pd.DataFrame({'alan':[FIELD_LABELS.get(k,k) for k in keys], 'özellik':keys,
                             'değer':[float(row[k]) for k in keys],
                             'kontrol':'Çözülen referanslarda ortak hesap yok ve tutar farkı var'})
    if type(model).__module__.startswith('catboost'):
        from catboost import Pool
        contributions = model.get_feature_importance(Pool(features), type='ShapValues')[0]
    else:
        contributions = np.asarray(model.predict(features, pred_contrib=True))[0]
    indices = np.argsort(np.abs(contributions[:-1]))[::-1][:10]
    return pd.DataFrame({'alan': [FIELD_LABELS.get(keys[i], keys[i]) for i in indices],
                         'özellik': [keys[i] for i in indices],
                         'değer': [float(row[keys[i]]) for i in indices],
                         'model_katkısı': contributions[indices]})


def show_entry(result, bundle, raw, key, *, audit_as_of=None):
    options = result.sort_values('score', ascending=False).head(500).entry_id.tolist()
    if not options:
        st.info('Bu görünümde kayıt yok.')
        return
    selected = st.selectbox('İşlemi aç', options, key=key)
    row = result.loc[result.entry_id.eq(selected)].iloc[0]
    st.write(f"**Belge:** {selected} · **İnceleme kararı:** {'Alarm' if row.flag else 'Eşik altında'} · **Skor:** {row.score:.6f}")
    detector = str(row.detector)
    hint = TYPE_NAMES.get(int(detector[1:]), detector) if detector.startswith('M') and detector[1:].isdigit() else detector
    st.caption(f'En yüksek skoru veren model kanalı: {hint}. Bu, yayıncı etiketinin bilindiği veya hilenin doğrulandığı anlamına gelmez.')
    if raw is not None:
        lines = raw.loc[raw.posting_id.astype(str).eq(str(selected))]
        st.dataframe(lines[[f for f in FIELDS + ['text'] if f in lines]], hide_index=True, width='stretch')
    evidence = [k for k in FIELD_LABELS if k in row.index]
    st.write('Kayıttaki denetim göstergeleri')
    st.dataframe(pd.DataFrame({'gösterge': [FIELD_LABELS[k] for k in evidence],
                               'değer': [row[k] for k in evidence]}), hide_index=True, width='stretch')
    st.caption('Bilinmeyen referans, kayıt geçmişinin eksik olabileceğini gösterir. Tek başına hile kanıtı sayılmaz.')
    with st.expander('Modelin karar katkıları'):
        st.dataframe(explain_component(row, bundle), hide_index=True, width='stretch')
        st.caption('Öğrenilen modellerde katkılar log-odds değerine aittir. Açık tutarlılık kontrolünde tetikleyen koşullar gösterilir. Bu açıklamalar hukuki gerekçe değildir.')
    if audit_as_of:
        st.caption('Bu denetimde bilgi kesim zamanı: ' + str(audit_as_of))


def render(root):
    output = active_output(root)
    st.set_page_config(page_title='System 1 · Muhasebe fişleri', page_icon='🔎', layout='wide')
    st.title('Muhasebe fişlerinde anomali incelemesi')
    st.caption('İlk aşamanın kapsamı: muhasebe fişleri, hesap/tutar/zaman/kullanıcı örüntüleri ve fişler arasındaki referans ilişkileri.')
    if not (output / 'benchmark.json').exists():
        st.info('Bağlam deneyi hazırlanıyor. Komut: .venv\\Scripts\\python.exe ledger_advanced.py')
        return
    report = json.loads((output / 'benchmark.json').read_text(encoding='utf-8'))
    model_path, prediction_path = output / 'models.joblib', output / 'predictions.parquet'
    bundle = read_model(str(model_path), model_path.stat().st_mtime)
    predictions = read_table(str(prediction_path), prediction_path.stat().st_mtime)
    st.caption('SYSTEM 1 · Tamamlanmış belge/log görüntüsünün geriye dönük denetimi · LLM kullanılmadı')
    st.info('Gösterilen kayıtlar yayıncı etiketli sentetik muhasebe verisidir. Sonuçlar bu şirket/şema için geliştirme ölçümüdür; Türk mevzuatı ihlali kararı değildir. Skor, kalibre edilmiş hile olasılığı değildir.')
    operating = report.get('operating_modes', {'balanced': {'name': 'Dengeli', 'threshold': bundle['threshold']}})
    labels = {value['name']: key for key, value in operating.items()}
    label = st.selectbox('İnceleme yaklaşımı', list(labels))
    mode = labels[label]
    threshold = operating[mode]['threshold']
    predictions = predictions.copy()
    predictions['flag'] = predictions.score.ge(threshold)
    st.caption('Çalışma noktalarının eşikleri H1 doğrulama verisinden seçildi. Kapsamlı inceleme daha çok kayıt ve yanlış alarm üretebilir.')
    tabs = st.tabs(['İşlem incelemesi', 'CSV ile analiz', 'Değerlendirme ve kör noktalar'])
    with tabs[0]:
        view = st.selectbox('İnceleme kuyruğu', ['Alarmlar', 'En yüksek skorlu 100 işlem', 'Tüm işlemler'], key='context_queue')
        rows = predictions.loc[predictions.flag] if view == 'Alarmlar' else predictions.nlargest(100, 'score') if view.startswith('En yüksek') else predictions
        st.write(f'{len(rows):,} belge · Model: {report["selected_model"]} · Eşik: {threshold:.6f}')
        st.dataframe(rows[['entry_id', 'score', 'flag', 'detector']].sort_values('score', ascending=False).head(500), hide_index=True, width='stretch')
        source = root / 'outputs/ledger2026/journal_entries_4203.csv'
        raw = read_table(str(source), source.stat().st_mtime, 'csv') if source.exists() else None
        show_entry(rows, bundle, raw, 'context_saved_entry', audit_as_of=report['audit_as_of'])
        st.download_button('İnceleme kuyruğunu indir', rows[['entry_id', 'score', 'flag', 'detector']].to_csv(index=False).encode('utf-8-sig'), 'transaction_queue.csv', 'text/csv')
    with tabs[1]:
        st.write('Tam muhasebe belgelerini içeren CSV dosyasını yükleyin. Referans verilen belgeler aynı dosyada veya modelin bilinen geçmişinde bulunursa ilişkileri karşılaştırılır.')
        st.caption('Gerekli alanlar: ' + ', '.join(FIELDS) + '. İsteğe bağlı text, yalnız bağlantılı belgelerin açıklamalarını karşılaştırmak için kullanılır. Etiket/marking ve üretici bayrakları karar girdisi değildir.')
        st.download_button('Etiketsiz CSV şablonu', pd.DataFrame(columns=FIELDS + ['text']).to_csv(index=False, sep=';').encode('utf-8-sig'), 'transaction_template.csv', 'text/csv')
        example_path = output / 'etiketsiz_ornek.csv'
        if example_path.exists():
            st.download_button('Hazır örnek işlem dosyası', example_path.read_bytes(), 'transaction_example.csv', 'text/csv')
            st.caption('Örnek dosya önceki sentetik H1 değerlendirmesinden seçilmiştir; yeni doğruluk testi değildir. Aynı bağlamla tekrar denetlemek için bilgi kesim tarihi 30 Haziran 2024 seçilebilir.')
        automatic = st.checkbox('Dosyadaki son giriş zamanını denetim zamanı olarak kullan', value=True)
        cutoff = None
        if not automatic:
            day = st.date_input('Bilgi kesim tarihi')
            cutoff = pd.Timestamp(day) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
        upload = st.file_uploader('İşlem kayıtları CSV', type=['csv'], key='context_upload')
        if upload and st.button('İşlemleri analiz et', type='primary'):
            try:
                raw = pd.read_csv(io.BytesIO(upload.getvalue()), sep=None, engine='python', encoding='utf-8-sig', dtype={'posting_id': str, 'ref_id': str})
                if len(raw) > 300000:
                    raise ValueError('En fazla 300.000 posting satırı yüklenebilir.')
                with st.spinner('Belgeler ve bağlantıları inceleniyor…'):
                    result = score_batch(raw, bundle, as_of=cutoff, mode=mode)
                st.session_state['context_result'] = result
                st.session_state['context_raw'] = raw
                if 'text' not in raw:
                    st.warning('Açıklama alanı yok; referanslar arasındaki açıklama uyuşmazlığı karşılaştırılamadı.')
            except (ValueError, TypeError, KeyError, pd.errors.ParserError) as exc:
                st.error(str(exc))
        if 'context_result' in st.session_state:
            result = st.session_state['context_result']
            result['flag'] = result.score.ge(threshold)
            result['is_anomaly'] = result.flag
            result.attrs['operating_mode'], result.attrs['threshold'] = mode, threshold
            st.success(f'{len(result):,} belge incelendi; {int(result.flag.sum())} inceleme adayı.')
            unknown = int(result.context_ref_unknown_count.gt(0).sum())
            if unknown:
                st.warning(f'{unknown:,} belgenin en az bir referansı çözülemedi. Eksik geçmiş veya bilgi kesim tarihi nedeniyle bağlantılı riskler kaçabilir.')
            st.dataframe(result[['entry_id', 'score', 'flag', 'detector']].nlargest(100, 'score'), hide_index=True, width='stretch')
            show_entry(result, bundle, st.session_state['context_raw'], 'context_uploaded_entry', audit_as_of=result.attrs.get('audit_as_of'))
            st.download_button('Tüm belge sonuçlarını indir', result.to_csv(index=False).encode('utf-8-sig'), 'transaction_results.csv', 'text/csv')
    with tabs[2]:
        active = operating[mode]
        measured = active.get('test', report['metrics'][report['selected_model']])
        first, second, third = st.columns(3)
        first.metric('Precision', f"%{measured['precision']*100:.1f}")
        second.metric('Recall', f"%{measured['recall']*100:.1f}")
        third.metric('Doğru / yanlış / kaçırılan', f"{measured['true_positive']} / {measured['false_positive']} / {measured['false_negative']}")
        st.caption('H2 daha önce geliştirmede görüldü; bu yeni bir kör test değildir. Model ve eşik yalnız H1 doğrulamada seçildi. Bütün normal test belgeleri paydada tutuldu.')
        st.dataframe(pd.DataFrame(active.get('per_type', report['per_type'])), hide_index=True, width='stretch')
        if report.get('operating_modes'):
            st.dataframe(pd.DataFrame([{'yaklaşım': v['name'], 'precision': v['test']['precision'],
                                       'recall': v['test']['recall'], 'yanlış_alarm': v['test']['false_positive'],
                                       'kaçırılan': v['test']['false_negative'], 'eşik': v['threshold']}
                                      for v in operating.values()]), hide_index=True, width='stretch')
        choice = st.selectbox('Hata analizi', ['Kaçırılan anomaliler', 'Yanlış alarmlar'])
        misses = predictions.loc[~predictions.flag & predictions.label.eq(1)] if choice.startswith('Kaçırılan') else predictions.loc[predictions.flag & predictions.label.eq(0)]
        st.dataframe(misses[['entry_id', 'score', 'flag', 'marking']], hide_index=True, width='stretch')
        st.write('Doğrulama dönemiyle model seçimi')
        st.dataframe(pd.DataFrame({k: {f: v[f] for f in ['precision', 'recall', 'f1', 'threshold']} for k, v in report['validation_metrics'].items()}).T, width='stretch')
        st.json(active.get('confidence_95', report['confidence_95']))
        if report.get('review_budgets'):
            st.write('Sabit inceleme bütçesinde tespit ve tür kapsamı')
            st.dataframe(pd.DataFrame([{k:v for k,v in item.items() if k!='per_type'}
                                      for item in report['review_budgets']]),hide_index=True,width='stretch')
        replica_path=output/'replication.json'
        if replica_path.exists():
            replica=json.loads(replica_path.read_text(encoding='utf-8'))
            st.write('Yeni rastgele koşuda sabit model değerlendirmesi')
            st.caption('Aynı yayıncı üreticisi, yeni rastgele tohum. Şirket değişimi veya gerçek veri doğrulaması değildir; bu sonuçla model/eşik yeniden seçilmedi.')
            st.caption(f"Seed {replica['seed']} · {replica['documents']:,} tam fiş / {replica['positives']} anomali · iki yıllık ayrı üretim; H2 paydasıyla birleştirilmedi.")
            st.dataframe(pd.DataFrame([{'yaklaşım':v['name'],**v['test']}
                                      for v in replica['operating_modes'].values()]),hide_index=True,width='stretch')
            st.dataframe(pd.DataFrame(replica['operating_modes'][mode]['per_type']),hide_index=True,width='stretch')
        for limitation in report['limitations']:
            st.caption(limitation)
        st.download_button('Deney raporu indir', (output / 'report.md').read_bytes(), 'CONTEXT_REPORT.md', 'text/markdown')
