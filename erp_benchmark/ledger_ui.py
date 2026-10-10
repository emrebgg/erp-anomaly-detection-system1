import io
import json

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.metrics import precision_recall_curve


@st.cache_data(show_spinner=False)
def read_predictions(path, modified):
    return pd.read_parquet(path)


@st.cache_resource(show_spinner=False)
def read_bundle(path, modified):
    return joblib.load(path)


def render(root):
    out = root / 'outputs/ledger2026'
    st.caption('SYSTEM 1 / GENEL MUHASEBE / KRONOLOJİK DEĞERLENDİRME')
    st.title('Muhasebe anomalileri · 2026 benchmark')
    if not (out / 'benchmark.json').exists():
        st.info('Yeni muhasebe deneyi hazırlanıyor. Çalıştırma: .venv\\Scripts\\python.exe ledger2026.py')
        return
    r = json.loads((out / 'benchmark.json').read_text(encoding='utf-8'))
    p = read_predictions(str(out / 'predictions.parquet'), (out / 'predictions.parquet').stat().st_mtime)
    bundle = read_bundle(str(out / 'models.joblib'), (out / 'models.joblib').stat().st_mtime)
    name, m = r['selected_model'], r['metrics'][r['selected_model']]
    st.info('Bu veri tek kurgusal şirketin sentetik genel muhasebe kayıtlarıdır. Etiketler yayıncının ürettiği denetim anomalileridir; gerçek hile veya Türk mevzuatı ihlali değildir. ERPsim ve BPI sonuçları ayrı tutulur.')
    st.caption(f"[Yayıncı veri seti · CC BY 4.0](https://doi.org/{r['dataset']['doi']}) · System 2 / LLM kullanılmadı.")
    st.caption('Tarih özellikleri geliştirilirken son dönem yeniden değerlendirildi; bu sonuç yeni bir kör test değildir. Model ve eşik her deneyde yalnız önceki doğrulama döneminden seçilir.')
    st.caption('Skorlar kalibre edilmiş hile olasılığı değildir. Sabit eşik, doğrulama döneminde seçilmiş bir inceleme kararıdır.')
    tabs = st.tabs(['Kronolojik test', 'Kayıt ve model kanıtı', 'Yeni CSV analiz et', 'Yöntem ve veri'])
    with tabs[0]:
        a, b, c, d = st.columns(4)
        a.metric('Precision', f"%{m['precision']*100:.1f}")
        b.metric('Recall', f"%{m['recall']*100:.1f}")
        c.metric('Doğru tespit / yanlış alarm', f"{int((p.flag & p.label.eq(1)).sum())} / {int((p.flag & p.label.eq(0)).sum())}")
        d.metric('Kaçırılan', str(int((~p.flag & p.label.eq(1)).sum())))
        st.write(f"**Model:** {name} · **F1:** {m['f1']:.3f} · **AP:** {m['average_precision']:.3f} · **Sabit eşik:** {r['thresholds'][name]:.6f}")
        if m['precision'] >= .9 and m['recall'] >= .9:
            st.success('Bu sentetik, kronolojik testte precision ve recall birlikte %90 üzerinde.')
        else:
            st.warning('Bu testte precision ve recall birlikte %90 hedefini karşılamıyor. Sonuçlar ve tür kırılımları aşağıda açıkça gösterilir.')
        st.write(f"Test: {r['protocol']['test']['entries']:,} muhasebe belgesi, {r['protocol']['test']['positives']} etiketli anomali. Normal belgelerin tamamı değerlendirilir.")
        st.caption('Bir muhasebe belgesi tek değerlendirme birimidir; belgenin her satırını ayrı başarı örneği saymıyoruz.')
        ci = r['confidence_95']
        st.caption(f"Belge bootstrap %95 aralığı: precision %{ci['precision'][0]*100:.1f}–%{ci['precision'][1]*100:.1f}; recall %{ci['recall'][0]*100:.1f}–%{ci['recall'][1]*100:.1f}.")
        st.write('Yayıncı anomali türüne göre tespit')
        st.dataframe(pd.DataFrame(r['per_type']), hide_index=True, width='stretch')
        st.caption('Yüksek toplam recall, her anomali türünün yakalandığı anlamına gelmez. Tür desteği ve kaçırılan örnekler birlikte değerlendirilir.')
        precision, recall, _ = precision_recall_curve(p.label, p.score)
        st.line_chart(pd.DataFrame({'recall': recall[::-1], 'precision': precision[::-1]}), x='recall', y='precision', height=250)
    with tabs[1]:
        show_truth = st.checkbox('Yayıncı etiketlerini göster', value=False, key='ledger_truth')
        view = st.selectbox('Muhasebe inceleme kuyruğu', ['En yüksek skorlu 100 belge', 'Tüm alarmlar', 'Yanlış alarmlar', 'Kaçırılan anomaliler'])
        rows = p.sort_values('score', ascending=False)
        rows = rows.head(100) if view.startswith('En yüksek') else rows[rows.flag] if view == 'Tüm alarmlar' else rows[rows.flag & rows.label.eq(0)] if view == 'Yanlış alarmlar' else rows[~rows.flag & rows.label.eq(1)]
        fields = ['entry_id', 'score', 'flag'] + (['label', 'marking'] if show_truth else [])
        st.dataframe(rows[fields], hide_index=True, width='stretch')
        st.download_button('Bu kuyruğu CSV indir', rows[fields].to_csv(index=False).encode('utf-8-sig'), 'ledger_queue.csv', 'text/csv')
        if not rows.empty:
            selected = st.selectbox('Muhasebe belgesini aç', rows.head(500).entry_id.tolist())
            row = p.loc[p.entry_id.eq(selected)].iloc[0]
            st.write(f"**Belge:** {selected} · **Skor:** {row.score:.6f} · **Alarm:** {'Evet' if row.flag else 'Hayır'}")
            x = pd.DataFrame([{k: row[k] for k in bundle['feature_columns']}])
            model = bundle['model']
            with st.expander('Model kararına katkı veren alanlar', expanded=True):
                contributions = None
                if name == 'lightgbm':
                    contributions = np.asarray(model.predict(x, pred_contrib=True))[0]
                elif name == 'xgboost':
                    from xgboost import DMatrix
                    contributions = model.get_booster().predict(DMatrix(x), pred_contribs=True)[0]
                if contributions is not None:
                    indices = np.argsort(np.abs(contributions[:-1]))[::-1][:10]
                    keys = x.columns[indices]
                    st.dataframe(pd.DataFrame({'alan': keys, 'değer': [row[k] for k in keys], 'SHAP_log_odds': contributions[indices]}), hide_index=True, width='stretch')
                    st.caption('SHAP katkıları bu modelin skorunu açıklar; neden-sonuç, hile kanıtı veya hukuki dayanak değildir.')
                else:
                    indices = np.argsort(model.feature_importances_)[::-1][:10]
                    keys = x.columns[indices]
                    st.dataframe(pd.DataFrame({'alan': keys, 'belgedeki_değer': [row[k] for k in keys], 'genel_model_önemi': model.feature_importances_[indices]}), hide_index=True, width='stretch')
                    st.caption('Genel model önemidir; bu belgenin bireysel karar katkısı değildir.')
            with st.expander('Modelin bütün özellik değerleri'):
                st.dataframe(x.T.rename(columns={0: 'değer'}), width='stretch')
    with tabs[2]:
        st.write('Yayıncı genel muhasebe şemasındaki CSV dosyasını yükleyin. Belgenin tüm posting satırları birlikte olmalı; label/marking ve üretici bayrakları karar hesabına girmez.')
        st.caption('Temel alanlar: posting_id, document_date, posting_date, entered_date, gl_account, amount, cd_flag, user, tax_rate, ref_id. CSV ayracı noktalı virgül veya virgül olabilir.')
        template_fields = ['posting_id', 'document_date', 'posting_date', 'entered_date', 'gl_account', 'amount', 'cd_flag', 'user', 'tax_rate', 'ref_id']
        st.download_button('Etiketsiz CSV şablonu', pd.DataFrame(columns=template_fields).to_csv(index=False, sep=';').encode('utf-8-sig'), 'ledger_template.csv', 'text/csv')
        upload = st.file_uploader('Genel muhasebe CSV dosyası', type=['csv'], key='ledger_upload')
        if upload and st.button('Muhasebe belgelerini analiz et', type='primary'):
            try:
                from ledger_benchmark.core import score_batch
                lines = pd.read_csv(io.BytesIO(upload.getvalue()), sep=None, engine='python', encoding='utf-8-sig', dtype={'posting_id': str, 'ref_id': str})
                if len(lines) > 300000:
                    raise ValueError('En fazla 300.000 posting satırı yüklenebilir.')
                with st.spinner('Muhasebe belgeleri hesaplanıyor…'):
                    result = score_batch(lines, bundle)
                st.session_state['ledger_upload_result'] = result
            except (ValueError, TypeError, KeyError, pd.errors.ParserError) as exc:
                st.error(str(exc))
        if 'ledger_upload_result' in st.session_state:
            result = st.session_state['ledger_upload_result']
            st.success(f"{len(result):,} belge analiz edildi; {int(result.flag.sum())} inceleme adayı.")
            st.dataframe(result[['entry_id', 'score', 'flag']].sort_values('score', ascending=False).head(100), hide_index=True, width='stretch')
            st.download_button('Yeni belge sonuçlarını indir', result.to_csv(index=False).encode('utf-8-sig'), 'ledger_scored.csv', 'text/csv')
    with tabs[3]:
        st.write('Model seçimi yalnız doğrulamada')
        st.dataframe(pd.DataFrame(r['validation_metrics']).T, width='stretch')
        st.json(r['protocol'])
        st.json(r['dataset'])
        for limitation in r['limitations']:
            st.write('• ' + limitation)
        st.download_button('Muhasebe benchmark raporu', (out / 'report.md').read_bytes(), 'MUHASEBE_RAPORU.md', 'text/markdown')
        st.download_button('Tam sonuçlar JSON', (out / 'benchmark.json').read_bytes(), 'ledger_benchmark.json', 'application/json')
