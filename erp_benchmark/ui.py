import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.metrics import precision_recall_curve
from xgboost import DMatrix
from .pipeline import load_run, features_only


@st.cache_data(show_spinner=False)
def load_frames(root, modified):
    base = Path(root)
    predictions = pd.read_parquet(base / 'outputs/erpsim/predictions.parquet')
    source, _, _ = load_run(base / 'data/erpsim/raw', 'fraud_3')
    return predictions, source


@st.cache_resource(show_spinner=False)
def load_models(path, modified):
    return joblib.load(path)


def render(root):
    out = root / 'outputs/erpsim'
    st.caption('SYSTEM 1 / BAĞIMSIZ YAYINCI ETİKETLERİ / SAP ERPSIM')
    st.title('Etiketli ERP değerlendirme laboratuvarı')
    st.write('Muhasebe kayıtlarındaki hile senaryolarını, kendi kurallarımızdan bağımsız yayıncı etiketleriyle değerlendirin.')
    if not (out / 'benchmark.json').exists():
        st.info('ERPsim sonuçlarını üretmek için: .venv\\Scripts\\python.exe erpsim.py')
        st.stop()
    report = json.loads((out / 'benchmark.json').read_text(encoding='utf-8'))
    st.info('Veri SAP ERP ortamında oynanan kontrollü ERPsim simülasyonundan gelir. Etiketler araştırmacılara aittir; gerçek şirket veya mevzuat doğruluğu anlamına gelmez. Bu modellerin sonuçları BPI loglarına aktarılmaz.')
    st.caption(f"[Yayıncı veri sayfası]({report['dataset']['publisher']}) · [Araştırma makalesi]({report['dataset']['paper']}) · System 2 / LLM kullanılmadı.")
    a, b, c, d = st.columns(4)
    a.metric('Test muhasebe satırı', '37.407')
    b.metric('Yayıncı etiketli hileli satır', '86')
    c.metric('Pozitif belge', str(report['dataset']['files']['fraud_3.csv']['fraud_documents']))
    d.metric('Doğrulamada seçilen model', report['selected_model'])
    tabs = st.tabs(['Bağımsız test sonuçları', 'Kayıtları incele', 'Protokol ve veri kökeni'])
    predictions, source = load_frames(str(root), (out / 'predictions.parquet').stat().st_mtime)
    bundle = load_models(str(out / 'models.joblib'), (out / 'models.joblib').stat().st_mtime)
    with tabs[0]:
        st.subheader('37.407 satırın tamamında son test')
        table = pd.DataFrame(report['metrics']).T[['precision', 'recall', 'f1', 'average_precision', 'tp', 'fp', 'fn']]
        st.dataframe(table.style.format({'precision': '{:.3f}', 'recall': '{:.3f}', 'f1': '{:.3f}', 'average_precision': '{:.3f}', 'tp': '{:.0f}', 'fp': '{:.0f}', 'fn': '{:.0f}'}), width='stretch')
        st.caption('TP: yakalanan hileli satır. FP: yanlış alarm. FN: kaçırılan hileli satır. Hile oranı yaklaşık %0,23; genel accuracy burada yanıltıcı olur.')
        st.write('Seçilen model ve eşikleri yalnız fraud_2 doğrulama koşusunda belirlendi. Bu test ekranındaki sonuçlar model/eşik seçmek için kullanılmadı.')
        chosen = st.selectbox('İncelenecek model', list(report['metrics']), index=list(report['metrics']).index(report['selected_model']))
        selection = report['threshold_selection'][chosen]
        if not selection['precision_target_met']:
            st.warning('Bu model doğrulamada %90 precision hedefini karşılayamadı. Gösterilen eşik doğrulama F1 değeriyle seçildi; yüksek doğruluk garantisi yok.')
        st.write('İnceleme kapasitesine göre ilk sıralardaki sonuçlar')
        st.dataframe(pd.DataFrame(report['ranking_metrics'][chosen]).T, width='stretch')
        st.write('Precision–recall eğrisi · son test')
        precision, recall, _ = precision_recall_curve(predictions.is_fraud.astype(int), predictions[f'{chosen}_score'])
        curve = pd.DataFrame({'recall': recall[::-1], 'precision': precision[::-1]})
        st.line_chart(curve, x='recall', y='precision', height=260)
        st.write('Belge bazında değerlendirme · aynı belgenin satırları birlikte')
        st.dataframe(pd.DataFrame({k: {f: v[f] for f in ['precision', 'recall', 'tp', 'fp', 'fn']} for k, v in report['document_metrics'].items()}).T, width='stretch')
        st.write('İlk N belgeyi inceleyen denetçinin erişebildiği bulgular')
        st.dataframe(pd.DataFrame(report['document_metrics'][chosen]['ranking']).T, width='stretch')
        st.caption('Belge sıralaması ile otomatik eşik kararı ayrı çalışma biçimleridir. Bu sıralama son testte gözlenen sonucu gösterir; gelecekte aynı başarıyı garanti etmez.')
        st.write('Hile türüne göre tespit')
        st.dataframe(pd.DataFrame(report['per_scenario']).query('model == @chosen'), hide_index=True, width='stretch')
    with tabs[1]:
        method = st.selectbox('Sıralama modeli', list(report['metrics']), index=list(report['metrics']).index(report['selected_model']))
        with st.expander('Belge inceleme kuyruğu · en yüksek skorlu ilk 100 belge', expanded=True):
            documents = predictions.groupby('document_id').agg(score=(f'{method}_score', 'max'), alarm=(f'{method}_flag', 'max'), publisher_fraud=('is_fraud', 'max'), rows=('record_id', 'size')).sort_values('score', ascending=False).head(100)
            show_doc_truth = st.checkbox('Belge kuyruğunda yayıncı etiketlerini göster', value=False)
            st.dataframe(documents if show_doc_truth else documents.drop(columns='publisher_fraud'), width='stretch')
            st.download_button('İlk 100 belgeyi CSV indir', (documents if show_doc_truth else documents.drop(columns='publisher_fraud')).to_csv().encode('utf-8-sig'), 'erpsim_document_queue.csv', 'text/csv')
            doc_id = st.selectbox('Belgenin tüm satırlarını aç', documents.index.tolist())
            doc_source = source[source.document_id.eq(doc_id)]
            st.dataframe(doc_source[['record_id', 'Position', 'Transaktionsart', 'amount in local currency', 'quantity'] + (['Label'] if show_doc_truth else [])], hide_index=True, width='stretch')
            st.caption('Aynı belgenin tüm satırları tek inceleme birimidir. Sıralama belge satırlarının en yüksek model skoruyla yapılır; etiketler sıralamada kullanılmaz.')
        view = st.selectbox('Kayıt görünümü', ['En yüksek skorlu 100 satır', 'Modelin tüm alarmları', 'Yayıncı etiketli tüm hileli satırlar', 'Modelin kaçırdığı hileli satırlar'])
        shown = predictions.sort_values(f'{method}_score', ascending=False)
        if view == 'Modelin tüm alarmları':
            shown = shown[shown[f'{method}_flag']]
        elif view == 'Yayıncı etiketli tüm hileli satırlar':
            shown = shown[shown.is_fraud]
        elif view == 'Modelin kaçırdığı hileli satırlar':
            shown = shown[shown.is_fraud & ~shown[f'{method}_flag']]
        else:
            shown = shown.head(100)
        show_truth = st.checkbox('Yayıncı etiketlerini göster', value=False)
        cols = ['record_id', 'Belegnummer', 'Position', 'Transaktionsart', f'{method}_score', f'{method}_flag'] + (['Label'] if show_truth else [])
        st.dataframe(shown[cols].head(500), hide_index=True, width='stretch')
        st.download_button('Bu sıralamayı CSV indir', shown[cols].to_csv(index=False).encode('utf-8-sig'), 'erpsim_review.csv', 'text/csv')
        if not shown.empty:
            identity = st.selectbox('Muhasebe satırını aç', shown.head(500).record_id.tolist())
            row = source[source.record_id.eq(identity)].iloc[0]
            predicted = predictions[predictions.record_id.eq(identity)].iloc[0]
            st.subheader(f"Belge {row.Belegnummer} · satır {row.Position}")
            st.caption(f"Yerel kayıt kimliği: {identity}. Kaynak satır: {row.source_row}. Birleştirilmiş veride belge/satır çifti tekrarlanabilir; yerel kimlik özgün satır konumunu içerir.")
            st.write(f"**Model skoru:** {predicted[f'{method}_score']:.6f} · **Eşik:** {report['thresholds'][method]:.6f} · **Alarm:** {'Evet' if predicted[f'{method}_flag'] else 'Hayır'}")
            st.caption('Model skoru, kalibre edilmiş hile olasılığı değildir.')
            if show_truth:
                st.write(f"**Yayıncı etiketi:** {row.Label}")
            frame = pd.DataFrame([row])
            rarity = bundle['models']['marginal_rarity'].contributions(frame).iloc[0].sort_values(ascending=False).head(8)
            st.write('Normal eğitim koşusuna göre en nadir alanlar')
            st.dataframe(pd.DataFrame({'alan': rarity.index, 'değer': [str(row[k]) for k in rarity.index], 'nadirlik': rarity.values}), hide_index=True, width='stretch')
            st.caption('Bu alanlar marginal_rarity yönteminin katkılarıdır; diğer modellerin karar açıklaması veya hukuki dayanak değildir.')
            with st.expander('XGBoost SHAP katkıları'):
                matrix = bundle['preprocessor'].transform(features_only(frame, bundle['categorical'], bundle['numeric'])).astype(np.float32)
                contributions = bundle['models']['xgboost'].get_booster().predict(DMatrix(matrix), pred_contribs=True)[0]
                names = bundle['preprocessor'].get_feature_names_out()
                ix = np.argsort(np.abs(contributions[:-1]))[::-1][:10]
                st.dataframe(pd.DataFrame({'özellik': names[ix], 'log_odds_katkısı': contributions[ix]}), hide_index=True, width='stretch')
                st.caption('XGBoost modelinin katkılarıdır. Etiketler ve yayıncı açıklama dosyaları model girdisine verilmedi.')
            with st.expander('Bu belgenin tüm kaynak satırları'):
                related = source[source.document_id.eq(row.document_id)]
                st.dataframe(related.drop(columns=['Label', 'is_fraud']) if not show_truth else related, hide_index=True, width='stretch')
    with tabs[2]:
        st.subheader('Koşular arasında ayrım')
        st.json(report['protocol'])
        st.write('normal_1 karşılaştırma için indirilip doğrulandı; bu deneyde eğitim veya seçimde kullanılmadı. normal_2 içindeki Scrap ve indirim olayları hile sayılmaz.')
        st.write('Etiketler, belge/satır numarası, kayıt saati ve işlem açıklaması model özellikleri değildir. Uzman özellik açıklama dosyaları yalnız arşivde korunur; eğitimde kullanılmaz.')
        st.dataframe(pd.DataFrame(report['dataset']['files']).T, width='stretch')
        st.write('Bağımsız koşularda tekrar eden özellik vektörleri')
        overlap = report['cross_run_feature_overlap']
        st.json({k: v for k, v in overlap.items() if k != 'novel_test_metrics'})
        st.dataframe(pd.DataFrame(overlap['novel_test_metrics']).T, width='stretch')
        for limitation in report['limitations']:
            st.write('• ' + limitation)
        st.caption('İndirme arşivi için yerel SHA256: ' + report['dataset']['archive_sha256'])
        st.download_button('ERPsim yöntem raporunu indir', (out / 'ERP_SIM_RAPORU.md').read_bytes(), 'ERP_SIM_RAPORU.md', 'text/markdown')
        st.download_button('Tam deney sonuçlarını JSON indir', (out / 'benchmark.json').read_bytes(), 'erpsim_benchmark.json', 'application/json')
