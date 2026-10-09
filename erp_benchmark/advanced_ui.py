import io
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.metrics import precision_recall_curve

from .pipeline import load_run


@st.cache_data(show_spinner=False)
def read_results(root, modified):
    base = Path(root)
    predictions = pd.read_parquet(base / 'outputs/erpsim_advanced/predictions.parquet')
    source, _, _ = load_run(base / 'data/erpsim/raw', 'fraud_3')
    return predictions, source


@st.cache_resource(show_spinner=False)
def read_models(path, modified):
    return joblib.load(path)


def render(root):
    out = root / 'outputs/erpsim_advanced'
    st.caption('SYSTEM 1 / SATIR + BELGE MODELLERİ / YAYINCI ETİKETLERİ')
    st.title('ERP anomali inceleme merkezi')
    st.write('Ekonomik ilişkiler ve belge bağlamıyla tespit; sabit modellerle yeni CSV dosyalarını da analiz edin.')
    if not (out / 'benchmark.json').exists():
        st.info('Yeni deney sürüyor. Sonuçları üretmek için: .venv\\Scripts\\python.exe -m erp_benchmark.advanced')
        return
    report = json.loads((out / 'benchmark.json').read_text(encoding='utf-8'))
    dev = report['development']
    st.info('SAP ERPsim yayıncı etiketli simülasyondur. BPI 2019 gerçek log analizi ayrı çalışma alanındadır. System 2 / LLM kullanılmıyor.')
    st.caption('fraud_3 önceki deneylerde incelendi: aşağıdaki sonuçlar yeniden kullanılan bir koşudan gelir; yeni, kör test veya gerçek şirket doğruluğu değildir.')
    predictions, source = read_results(str(root), (out / 'predictions.parquet').stat().st_mtime)
    bundle = read_models(str(out / 'models.joblib'), (out / 'models.joblib').stat().st_mtime)
    tabs = st.tabs(['Sonuçlar', 'Belge ve satır incele', 'Yeni CSV analiz et', 'Deney protokolü'])
    with tabs[0]:
        unit_title = st.radio('Değerlendirme birimi', ['Muhasebe satırı', 'Muhasebe belgesi'], horizontal=True)
        unit = 'row' if unit_title == 'Muhasebe satırı' else 'document'
        m = report['results'][unit]
        a, b, c, d = st.columns(4)
        a.metric('Precision', f"%{m['precision'] * 100:.1f}")
        b.metric('Recall', f"%{m['recall'] * 100:.1f}")
        c.metric('Doğru tespit / yanlış alarm', f"{m['tp']} / {m['fp']}")
        d.metric('Kaçırılan', str(m['fn']))
        st.write(f"**Seçilen model:** {m['model']} · **F1:** {m['f1']:.3f} · **AP:** {m['average_precision']:.3f} · **Sabit eşik:** {m['threshold']:.6f}")
        if m['precision'] >= .9 and m['recall'] >= .9:
            st.success('Bu değerlendirme koşusunda precision ve recall birlikte %90 üzerinde. Veri ve test kapsamı aşağıda belirtilmiştir.')
        else:
            st.warning('Bu koşuda precision ve recall birlikte %90 hedefini karşılamıyor. Aşağıda yanlış alarmlar ve kaçırılan örnekler incelenebilir.')
        ci = m['confidence_95']
        st.caption(f"Belge bootstrap %95 aralığı: precision %{ci['precision'][0]*100:.1f}–%{ci['precision'][1]*100:.1f}; recall %{ci['recall'][0]*100:.1f}–%{ci['recall'][1]*100:.1f}. Yalnız {report['test_fraud_documents']} pozitif belge var; aralıklar tüm veri belirsizliğini kapsamaz.")
        st.write(f"{report['test_rows']:,} satırın ve {report['test_documents']:,} belgenin tamamı değerlendirilir; testin normal kayıtları örneklenip azaltılmaz.")
        st.caption('Satır modeli yalnız o satırın etiketiyle ölçülür. Belge modeli, en az bir hileli satır içeren belgeyi bulur; bütün satırları doğru tespit edilmiş sayılmaz.')
        st.subheader('Önceki deney ve geliştirilmiş sürüm')
        baseline = json.loads((root / 'outputs/erpsim/benchmark.json').read_text(encoding='utf-8'))
        base = baseline['metrics'][baseline['selected_model']] if unit == 'row' else baseline['document_metrics'][baseline['selected_model']]
        st.dataframe(pd.DataFrame([{'sürüm': 'Önceki · 6 hileli eğitim belgesi', **{k: base[k] for k in ['precision', 'recall', 'f1', 'tp', 'fp', 'fn']}},
                                  {'sürüm': 'Yeni · 18 hileli geliştirme belgesi', **{k: m[k] for k in ['precision', 'recall', 'f1', 'tp', 'fp', 'fn']}}]), hide_index=True, width='stretch')
        st.caption('Yeni sürümde eğitim verisi, özellikler, model ailesi ve seçim protokolü değişti. Fark yalnız model algoritmasına atfedilemez; iki sürüm de aynı son koşuyu değerlendirir.')
        st.write('İlk N kaydı inceleme bütçesi · otomatik alarm eşiğinden ayrı')
        st.dataframe(pd.DataFrame(m['ranking']).T, width='stretch')
        truth = predictions.is_fraud if unit == 'row' else predictions.groupby('document_id').is_fraud.max()
        scores = predictions.row_score if unit == 'row' else predictions.groupby('document_id').document_score.first()
        precision, recall, _ = precision_recall_curve(truth.astype(int), scores)
        st.line_chart(pd.DataFrame({'recall': recall[::-1], 'precision': precision[::-1]}), x='recall', y='precision', height=250)
        st.write('Senaryo kırılımı')
        st.dataframe(pd.DataFrame(report['per_scenario']), hide_index=True, width='stretch')
    with tabs[1]:
        docs = predictions.groupby('document_id').agg(score=('document_score', 'first'), alarm=('document_flag', 'first'), rows=('record_id', 'size'), publisher_fraud=('is_fraud', 'max')).sort_values('score', ascending=False)
        show_truth = st.checkbox('Yayıncı etiketlerini göster', value=False, key='advanced_truth')
        view = st.selectbox('Belge kuyruğu', ['En yüksek skorlu 100 belge', 'Tüm belge alarmları', 'Yanlış alarm belgeleri', 'Kaçırılan hileli belgeler'])
        selected = docs.head(100) if view.startswith('En yüksek') else docs[docs.alarm] if view == 'Tüm belge alarmları' else docs[docs.alarm & ~docs.publisher_fraud] if view == 'Yanlış alarm belgeleri' else docs[~docs.alarm & docs.publisher_fraud]
        if 'Yanlış' in view or 'Kaçırılan' in view:
            st.caption('Bu filtre yalnız etiketli değerlendirme verisinde kullanılabilir; karar ve sıralama etiketlere bağlı değildir.')
        shown = selected if show_truth else selected.drop(columns='publisher_fraud')
        st.dataframe(shown, width='stretch')
        st.download_button('Belge kuyruğunu indir', shown.to_csv().encode('utf-8-sig'), 'document_queue.csv', 'text/csv')
        if not selected.empty:
            identity = st.selectbox('İncelenecek belge', selected.index.tolist())
            related = source[source.document_id.eq(identity)]
            flags = predictions[predictions.document_id.eq(identity)].set_index('record_id')
            fields = ['record_id', 'Position', 'Transaktionsart', 'material', 'vendor', 'transaction', 'amount in local currency', 'amount', 'quantity'] + (['Label'] if show_truth else [])
            detail = related[fields].set_index('record_id').join(flags[['row_score', 'row_flag', 'document_score', 'document_flag']])
            st.dataframe(detail, width='stretch')
            st.caption('Skorlar kalibre edilmiş hile olasılığı değildir. Tutar alanları farklı kaynak alanlarıdır; satırları toplayıp finansal kayıp hesaplamıyoruz.')
            st.write('Belgedeki birim değerler · modelin kullandığı ekonomik ilişkilerden biri')
            local = related['amount in local currency'].abs().div(related.quantity.abs().where(related.quantity.abs().gt(1e-9)))
            value = related.amount.abs().div(related.quantity.abs().where(related.quantity.abs().gt(1e-9)))
            st.dataframe(pd.DataFrame({'kayıt': related.record_id, 'yerel_tutar/miktar': local, 'tutar/miktar': value}), hide_index=True, width='stretch')
            st.caption('Bu değerler kanıttır; tek başına hile kuralı, SHAP katkısı veya mevzuat ihlali değildir.')
        st.write('Satır modeli tarafından kaçırılan hileli kayıtlar · değerlendirme görünümü')
        missed = predictions[predictions.is_fraud & ~predictions.row_flag]
        st.dataframe(missed if show_truth else missed.drop(columns=['Label', 'is_fraud']), hide_index=True, width='stretch')
    with tabs[2]:
        st.subheader('Etiketsiz yeni muhasebe kayıtlarını analiz edin')
        st.write('ERPsim kaynak CSV şeması veya 52 İngilizce özellik alanı + Belegnummer kabul edilir. Belgenin tüm satırlarını aynı dosyada yükleyin. Label alanı gerekmez; varsa karar hesabından çıkarılır.')
        st.caption('Bu modeller ERPsim şemasında eğitildi. Başka ERP veya BPI XES dosyası için alan eşleştirmesi ve ayrıca doğrulama gerekir.')
        template = source.head(0)[bundle['categorical'] + bundle['numeric'] + ['Belegnummer']]
        st.download_button('Boş CSV şablonu indir', template.to_csv(index=False).encode('utf-8-sig'), 'erp_input_template.csv', 'text/csv')
        sample_docs = source.document_id.drop_duplicates().head(10)
        sample = source.loc[source.document_id.isin(sample_docs), template.columns]
        st.download_button('Etiketsiz örnek CSV indir', sample.to_csv(index=False).encode('utf-8-sig'), 'erp_unlabelled_sample.csv', 'text/csv')
        uploaded = st.file_uploader('Muhasebe CSV dosyası', type=['csv'])
        if uploaded and st.button('Sabit modellerle analiz et', type='primary'):
            try:
                from .inference import infer
                data = uploaded.getvalue()
                try:
                    frame = pd.read_csv(io.BytesIO(data), dtype=str, encoding='utf-8-sig')
                except UnicodeDecodeError:
                    frame = pd.read_csv(io.BytesIO(data), dtype=str, encoding='latin1')
                with st.spinner('Satır ve belge skorları hesaplanıyor…'):
                    result = infer(bundle, frame)
                st.session_state['advanced_upload_result'] = result
                st.session_state['advanced_upload_name'] = uploaded.name
            except (ValueError, TypeError, pd.errors.ParserError) as exc:
                st.error(str(exc))
        if 'advanced_upload_result' in st.session_state:
            result = st.session_state['advanced_upload_result']
            st.caption('Son analiz: ' + st.session_state['advanced_upload_name'])
            st.success(f"{len(result['rows']):,} satır, {len(result['documents']):,} belge. Belge alarmı: {int(result['documents'].flag.sum())}; satır alarmı: {int(result['rows'].row_flag.sum())}.")
            st.dataframe(result['documents'].head(100), hide_index=True, width='stretch')
            st.download_button('Tüm satır sonuçlarını indir', result['rows'].to_csv(index=False).encode('utf-8-sig'), 'scored_rows.csv', 'text/csv')
            st.download_button('Belge sonuçlarını indir', result['documents'].to_csv(index=False).encode('utf-8-sig'), 'scored_documents.csv', 'text/csv')
    with tabs[3]:
        st.write('Geliştirme modelleri · belge gruplu OOF sonuçları')
        for unit in ['row', 'document']:
            st.write('Satır' if unit == 'row' else 'Belge')
            st.dataframe(pd.DataFrame(dev['metrics'][unit]).T[['precision', 'recall', 'f1', 'average_precision', 'threshold', 'both_90_targets_met']], width='stretch')
        st.caption('Bu tablo model ve eşik seçimi için kullanılan geliştirme verisidir. Bağımsız test sonucu olarak sunulmaz.')
        st.json({k: v for k, v in dev.items() if k not in ['metrics', 'fold_results', 'limitations']})
        st.write('Kat bazında sonuçlar · sabit 0,5 eşik, seçim eşiği değildir')
        st.dataframe(pd.DataFrame(dev['fold_results']), width='stretch')
        st.write('Özellik örtüşmesi')
        st.json(report['overlap'])
        for limitation in dev['limitations']:
            st.write('• ' + limitation)
        st.download_button('Hocaya sunulacak yöntem raporu', (out / 'GELISTIRILMIS_PROTOTIP_RAPORU.md').read_bytes(), 'SYSTEM_1_RAPORU.md', 'text/markdown')
        st.download_button('Tam sonuçları JSON indir', (out / 'benchmark.json').read_bytes(), 'advanced_benchmark.json', 'application/json')
