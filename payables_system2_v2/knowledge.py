"""Small versioned retrieval corpus: method cards, never evaluation examples or legal advice."""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

CARDS = [
    {'id': 'P001', 'title': 'Yakın tutarlı işlem tekrarı', 'families': ['invoice_repeat'],
     'text': 'Aynı alıcı ve satıcının kısa aralıkla yakın tutarlı işlemleri tekrar incelemesine aday olabilir. Tutarların farklı olması tekrarı tek başına dışlamaz. İşlem ritmi, hesap, vade ve mevcut belge bağlantıları birlikte incelenir. Tutar benzerliği tek başına kesin mükerrer fatura veya hile kanıtı değildir.'},
    {'id': 'P002', 'title': 'Bölünmüş ve kısmi ödeme', 'families': ['payment_balance', 'payment_validity'],
     'text': 'Bir fatura birden fazla ödemeyle, bir ödeme birden fazla tahsisle kapatılabilir. Aynı para birimindeki ilgili tahsisler birlikte hesaplanır. Tek bir ödemenin fatura toplamından küçük olması tek başına hata değildir. Açık bakiye ve işlem durumları ayrıca incelenir.'},
    {'id': 'P003', 'title': 'Banka ile ERP tutar farkı', 'families': ['account_matching'],
     'text': 'Ödeme ile banka hareketinin tutar farkı bu araştırmada hesap/eşleşme ailesindedir. Referans, yön, para birimi ve tarihler karşılaştırılır. Kur veya ücret yalnız kaynak kayıtla destekleniyorsa açıklama sayılır; olası bir ücret hayal edilerek fark kapatılmaz.'},
    {'id': 'P004', 'title': 'İşlem tarihinde geçerli satıcı hesabı', 'families': ['account_matching'],
     'text': 'Satıcı hesabı değişikliği, ödeme tarihi ve kullanılan hesap birlikte incelenir. Ödemeden sonraki güncel hesap, önceki ödemeyi kendiliğinden hatalı yapmaz. Gözlenen hesap uyuşmazlığı inceleme adayıdır; kesin banka ret nedeni veya nihai düzeltme olmaması bu gözlemi ortadan kaldırmaz.'},
    {'id': 'P005', 'title': 'Ödeme geçerliliği ve tekrar', 'families': ['payment_validity'],
     'text': 'Ödemenin geçerli faturaya tahsis ilişkisi, fatura iptali, ödeme iptali/ters kaydı ve aynı faturaya diğer ödemeler incelenir. Eksik getirilen tahsis kaydı, kaynakta hiçbir tahsis bulunmadığı anlamına gelmez. Meşru bölünmüş ödeme ile tekrar ödeme ayrılmalıdır.'},
    {'id': 'P006', 'title': 'Kanıt kapsamı ve açıklama', 'families': ['invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching'],
     'text': 'Açıklama gözlenen sayıları, tarihleri ve ilişkileri kaynak atıflarıyla belirtir. Normal kararı belirtilen inceleme kapsamıyla sınırlıdır. Kritik eksik aileye göre adlandırılır. Model skoru doğrulanmış neden veya kalibre edilmiş hile olasılığı değildir. Kanıt kimliği doğrulaması anlamsal veya hukuki doğruluk garantisi vermez.'},
]
for card in CARDS:
    card['source_kind'] = 'project_method_not_legal_authority'


def retrieve(families, query='', limit=3):
    """Family filters + sparse text ranking; tiny corpus does not require a hosted vector database."""
    eligible = [c for c in CARDS if set(c['families']) & set(families)]
    if not eligible:
        return []
    texts = [c['title']+' '+c['text']+' '+' '.join(c['families']) for c in eligible]
    matrix = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform(texts+[query])
    scores = np.asarray((matrix[:-1] @ matrix[-1].T).toarray()).ravel()
    order = sorted(range(len(eligible)), key=lambda i: (-float(scores[i]), eligible[i]['id']))
    return [dict(eligible[i], retrieval_score=round(float(scores[i]), 6)) for i in order[:limit]]
