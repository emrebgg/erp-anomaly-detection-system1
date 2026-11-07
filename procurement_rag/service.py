"""Read-only retrieval; does not change findings, saved reviews or model drafts."""
from fastapi import APIRouter, HTTPException

from procurement_legal.corpus import CorpusError
from .retrieval import RetrievalRequest
from .retrieval_v2 import retrieve, NormalizerUnavailable

router = APIRouter(prefix='/api/procurement-rag', tags=['procurement-rag'])


@router.post('/retrieve')
def retrieve_sources(body: RetrievalRequest):
    try:
        return retrieve(body)
    except CorpusError:
        raise HTTPException(503, 'Mevzuat kaynaklarının bütünlüğü doğrulanamadı. Kaynak araması yapılmadı.') from None
    except NormalizerUnavailable:
        raise HTTPException(503, 'Türkçe arama bileşeni doğrulanamadı. Güncel uygulama paketini kullanın.') from None
