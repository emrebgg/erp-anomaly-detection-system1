"""Entry evidence labels and score explanations shared by every interface."""
import numpy as np
import pandas as pd

from .advanced import raw_contributions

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
                'balance_abs': 'Borç/alacak dengesizliği', 'amount_abs_max': 'En büyük satır tutarı',
                'counterpart_outgoing_lag_days_mean': 'Bağlantılı hedef fişin giriş gecikmesi (gün)',
                'counterpart_outgoing_offhours_fraction': 'Bağlantılı hedef fişte mesai dışı giriş oranı',
                'counterpart_outgoing_user_pair_unseen_fraction': 'Eğitimde görülmeyen kullanıcı eşleşmesi (hedef fiş)',
                'counterpart_inbound_lag_days_mean': 'Bu fişe bağlanan fişlerin giriş gecikmesi (gün)',
                'counterpart_inbound_offhours_fraction': 'Bu fişe bağlanan fişlerde mesai dışı giriş oranı',
                'counterpart_inbound_user_pair_unseen_fraction': 'Eğitimde görülmeyen kullanıcı eşleşmesi (bağlanan fiş)',
                'habit_user_support': 'Kullanıcının bağlantı-tutarlı eğitim fişi sayısı',
                'habit_user_offhours_rate': 'Kullanıcının eğitimdeki mesai dışı giriş oranı',
                'habit_entry_offhours': 'Mesai dışı giriş (08:00–18:00 dışı)'}
CONTROL_NOTES = {'reference_consistency': 'Çözülen referanslarda ortak hesap yok ve tutar farkı var',
                 'user_hours': 'Eğitimde neredeyse hiç mesai dışı girişi olmayan kullanıcı mesai dışında giriş yaptı'}


# Names for model inputs that are not in the short evidence list above; used when a score is explained.
_OTHER_LABELS = {
    'line_count': 'Satır sayısı', 'amount_sum': 'Satır tutarları toplamı', 'amount_mean': 'Ortalama satır tutarı',
    'amount_std': 'Satır tutarlarının yayılımı', 'amount_min': 'En küçük satır tutarı', 'amount_max': 'En büyük satır tutarı',
    'log_amount_sum': 'Satır tutarlarının log toplamı', 'debit_sum': 'Borç toplamı', 'credit_sum': 'Alacak toplamı',
    'debit_lines': 'Borç satırı sayısı', 'credit_lines': 'Alacak satırı sayısı', 'signed_net': 'Borç eksi alacak',
    'abs_gross': 'Brüt tutar', 'unique_accounts': 'Farklı hesap sayısı', 'unique_users': 'Farklı kullanıcı sayısı',
    'unique_tax_rates': 'Farklı vergi oranı sayısı', 'credit_debit_ratio': 'Alacak/borç oranı',
    'balance_ratio': 'Dengesizliğin brüt tutara oranı', 'posting_document_lag_days': 'Belge–kayıt tarihi farkı (gün)',
    'entered_posting_lag_days': 'Kayıt tarihi–giriş gecikmesi (gün)', 'entered_posting_lag_hours': 'Kayıt tarihi–giriş gecikmesi (saat)',
    'entered_document_lag_hours': 'Belge–giriş gecikmesi (saat)', 'document_month': 'Kayıt ayı', 'document_day': 'Ayın günü',
    'posting_weekday_sin': 'Kayıt tarihinin haftanın günü (sin)', 'posting_weekday_cos': 'Kayıt tarihinin haftanın günü (cos)',
    'posting_is_weekend_from_date': 'Kayıt tarihi hafta sonu', 'entered_weekday_sin': 'Girişin haftanın günü (sin)',
    'entered_weekday_cos': 'Girişin haftanın günü (cos)', 'posting_month_sin': 'Kayıt ayı (sin)', 'posting_month_cos': 'Kayıt ayı (cos)',
    'entry_hour_sin': 'Giriş saati (sin)', 'entry_hour_cos': 'Giriş saati (cos)',
    'account_freq_min': 'En nadir hesabın eğitim sıklığı', 'account_freq_mean': 'Hesapların ortalama eğitim sıklığı',
    'account_freq_max': 'En sık hesabın eğitim sıklığı', 'account_freq_sum': 'Hesap sıklıkları toplamı',
    'account_unseen_mean': 'Eğitimde görülmeyen hesap satırı oranı',
    'user_freq_min': 'Kullanıcının eğitim sıklığı (en düşük)', 'user_freq_mean': 'Kullanıcının eğitim sıklığı (ortalama)',
    'user_freq_max': 'Kullanıcının eğitim sıklığı (en yüksek)', 'user_freq_sum': 'Kullanıcı sıklıkları toplamı',
    'user_unseen_sum': 'Eğitimde görülmeyen kullanıcı satırı', 'user_unseen_mean': 'Eğitimde görülmeyen kullanıcı satırı oranı',
    'account_pair_count': 'Hesap çifti sayısı', 'account_pair_unseen_count': 'Eğitimde görülmeyen hesap çifti sayısı',
    'account_pair_train_freq_mean_log': 'Hesap çiftlerinin ortalama eğitim sıklığı', 'account_pair_train_freq_max': 'En sık hesap çiftinin eğitim sıklığı',
    'account_pair_unseen_fraction': 'Eğitimde görülmeyen hesap çifti oranı', 'ref_present_fraction': 'Referanslı satır oranı',
    'context_account_amount_log_delta_mean': 'Hesap tutarı referansından ortalama sapma',
    'context_amount_over_account_train_q90_fraction': 'Hesabın eğitimdeki %90 tutarını aşan satır oranı',
    'context_account_unknown_fraction': 'Eğitimde görülmeyen hesap satırı oranı (bağlam)',
    'context_ref_declared_count': 'Belirtilen referans sayısı', 'context_ref_resolved_count': 'Çözülen referans sayısı',
    'context_ref_unknown_fraction': 'Çözülemeyen referans oranı', 'context_ref_ambiguous_count': 'Belirsiz referans sayısı',
    'context_ref_target_age_days_mean': 'Referans verilen fişin yaşı (gün, ortalama)', 'context_ref_target_age_days_max': 'Referans verilen fişin yaşı (gün, en çok)',
    'context_ref_amount_log_ratio_mean': 'Bağlantılı tutar oranı (log)', 'context_ref_amount_log_ratio_max_abs': 'Bağlantılı tutar oranı (log, en büyük)',
    'context_ref_account_compared_count': 'Hesabı karşılaştırılan referans sayısı', 'context_ref_user_compared_count': 'Kullanıcısı karşılaştırılan referans sayısı',
    'context_ref_text_jaccard_mean': 'Bağlantılı açıklama benzerliği', 'context_ref_text_compared_count': 'Açıklaması karşılaştırılan referans sayısı',
    'relation_inbound_account_diversity': 'Bu fişe bağlanan fişlerde farklı hesap sayısı',
    'relation_inbound_account_set_diversity': 'Bu fişe bağlanan fişlerde farklı hesap kümesi sayısı',
    'relation_inbound_user_diversity': 'Bu fişe bağlanan fişlerde farklı kullanıcı sayısı',
    'relation_inbound_amount_mismatch_fraction': 'Bu fişe bağlanan fişlerde tutar uyuşmazlığı oranı',
    'relation_inbound_user_mismatch_fraction': 'Bu fişe bağlanan fişlerde kullanıcı uyuşmazlığı oranı',
    'relation_outgoing_declared_count': 'Belirtilen hedef fiş sayısı', 'relation_outgoing_resolved_count': 'Çözülen hedef fiş sayısı',
    'relation_outgoing_unknown_count': 'Çözülemeyen hedef fiş sayısı', 'relation_outgoing_ambiguous_count': 'Belirsiz hedef fiş sayısı',
    'relation_outgoing_pair_train_freq_mean_log': 'Bağlantı hesap örüntüsünün eğitim sıklığı (ortalama)',
    'relation_outgoing_pair_train_freq_max_log': 'Bağlantı hesap örüntüsünün eğitim sıklığı (en yüksek)',
    'relation_outgoing_pair_unseen_fraction': 'Eğitimde görülmeyen bağlantı örüntüsü oranı',
    'relation_outgoing_amount_mismatch_fraction': 'Hedef fişle tutar uyuşmazlığı oranı',
    'relation_outgoing_user_mismatch_fraction': 'Hedef fişle kullanıcı uyuşmazlığı oranı',
    'relation_outgoing_target_inbound_degree_mean': 'Hedef fişe bağlanan fiş sayısı (ortalama)',
    'relation_outgoing_target_inbound_degree_max': 'Hedef fişe bağlanan fiş sayısı (en çok)',
    'relation_outgoing_target_inbound_account_diversity_mean': 'Hedef fişe bağlananlarda farklı hesap sayısı',
    'relation_outgoing_target_inbound_user_diversity_mean': 'Hedef fişe bağlananlarda farklı kullanıcı sayısı',
    'relation_outgoing_target_inbound_amount_mismatch_fraction_mean': 'Hedef fişe bağlananlarda tutar uyuşmazlığı oranı',
    'relation_outgoing_target_inbound_user_mismatch_fraction_mean': 'Hedef fişe bağlananlarda kullanıcı uyuşmazlığı oranı',
}
_PEER_GROUPS = {'signature_users': 'hesap yönü ve kullanıcı grubu', 'signature': 'benzer hesap yönleri', 'users': 'kullanıcı'}
_PEER_MEASURES = {'support_log': 'eğitimdeki fiş sayısı (log)', 'unknown': 'eğitimde görülmedi', 'lag_median': 'medyan gecikme (gün)',
                  'lag_q90': '%90 gecikme (gün)', 'lag_q99': '%99 gecikme (gün)', 'lag_delta': 'gecikme sapması (gün)',
                  'lag_scaled_delta': 'ölçekli gecikme sapması', 'amount_delta': 'tutar sapması (log)',
                  'amount_scaled_delta': 'ölçekli tutar sapması', 'weekday_surprisal': 'gün örüntüsünden sapma',
                  'hour_surprisal': 'saat örüntüsünden sapma'}
_COUNTERPART_SIDES = {'outgoing': 'Hedef fiş', 'inbound': 'Bağlanan fiş'}
_COUNTERPART_MEASURES = {'lag_days_mean': 'giriş gecikmesi (gün)', 'lag_days_max': 'en uzun giriş gecikmesi (gün)',
                         'weekend_fraction': 'hafta sonu girişi oranı', 'offhours_fraction': 'mesai dışı giriş oranı',
                         'hour_mean': 'giriş saati', 'gross_log_mean': 'tutar (log)',
                         'signature_train_freq_log_mean': 'hesap imzasının eğitim sıklığı',
                         'user_pair_train_freq_log_mean': 'kullanıcı eşleşmesinin eğitim sıklığı',
                         'user_pair_unseen_fraction': 'eğitimde görülmeyen kullanıcı eşleşmesi oranı'}
_LINE_COUNTS = {'acct_lines_': 'Hesap {} satır sayısı', 'user_lines_': 'Kullanıcı {} satır sayısı', 'tax_lines_': 'Vergi oranı {} satır sayısı'}


def feature_label(key):
    """Readable name of one model input; falls back to the raw column name."""
    if key in FIELD_LABELS:
        return FIELD_LABELS[key]
    if key in _OTHER_LABELS:
        return _OTHER_LABELS[key]
    for prefix, template in _LINE_COUNTS.items():
        if key.startswith(prefix):
            return template.format(key[len(prefix):])
    if key.startswith('peer_'):
        for group, group_name in _PEER_GROUPS.items():
            measure = key[len('peer_' + group + '_'):]
            if key.startswith('peer_' + group + '_') and measure in _PEER_MEASURES:
                return f'{group_name.capitalize()}: {_PEER_MEASURES[measure]}'
    if key.startswith('counterpart_'):
        for side, side_name in _COUNTERPART_SIDES.items():
            rest = key[len('counterpart_' + side + '_'):]
            if key.startswith('counterpart_' + side + '_'):
                if rest in _COUNTERPART_MEASURES:
                    return f'{side_name}: {_COUNTERPART_MEASURES[rest]}'
                if rest.startswith('user_'):
                    return f'{side_name}: kullanıcısı {rest[len("user_"):]}'
    return key


def explain_component(row, bundle):
    """Top contributions of the learned channel, or the conditions of an explicit control."""
    detector = row['detector']
    model = bundle['model'].models[detector]
    keys = bundle['model'].feature_columns[detector]
    features = pd.DataFrame([{k: row[k] for k in keys}])
    if detector in CONTROL_NOTES:
        return pd.DataFrame({'alan':[feature_label(k) for k in keys], 'özellik':keys,
                             'değer':[float(row[k]) for k in keys],
                             'kontrol':CONTROL_NOTES[detector]})
    contributions = raw_contributions(model, features)[0]
    indices = np.argsort(np.abs(contributions[:-1]))[::-1][:10]
    return pd.DataFrame({'alan': [feature_label(keys[i]) for i in indices],
                         'özellik': [keys[i] for i in indices],
                         'değer': [float(row[keys[i]]) for i in indices],
                         'model_katkısı': contributions[indices]})
