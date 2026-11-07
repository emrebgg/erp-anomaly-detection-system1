"""Read-only retrieval; does not change findings, saved reviews or model drafts."""
from fastapi import APIRouter, HTTPException
from payables_system2.protocol import digest

from procurement_legal.corpus import CorpusError
from .retrieval import RetrievalRequest
from .retrieval_v2 import retrieve, NormalizerUnavailable, normalization_identity

NORMALIZER_SHA256='28f6ac97152f46318a67dc4bc79fcce52289974d14d90b1d67fa602c668caa00'

router = APIRouter(prefix='/api/procurement-rag', tags=['procurement-rag'])


@router.post('/retrieve')
def retrieve_sources(body: RetrievalRequest):
    try:
        identity=normalization_identity()
        if identity!=NORMALIZER_SHA256:raise NormalizerUnavailable('normalizer_bytes_changed')
        result=retrieve(body)
        # Standalone exports have no enclosing RAG policy hash. Bind the actual
        # normalizer bytes here; nested frozen v2 receipts keep their own shape.
        result['normalizer_sha256']=identity
        result['retrieval_sha256']=digest({k:v for k,v in result.items() if k!='retrieval_sha256'})
        return result
    except CorpusError:
        raise HTTPException(503, 'Mevzuat kaynaklarının bütünlüğü doğrulanamadı. Kaynak araması yapılmadı.') from None
    except NormalizerUnavailable:
        raise HTTPException(503, 'Türkçe arama bileşeni doğrulanamadı. Güncel uygulama paketini kullanın.') from None
