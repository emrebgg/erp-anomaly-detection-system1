"""Read-only retrieval; does not change findings, saved reviews or model drafts."""
from fastapi import APIRouter, HTTPException

from procurement_legal.corpus import CorpusError
from .retrieval import RetrievalRequest, retrieve

router = APIRouter(prefix='/api/procurement-rag', tags=['procurement-rag'])


@router.post('/retrieve')
def retrieve_sources(body: RetrievalRequest):
    try:
        return retrieve(body)
    except CorpusError:
        raise HTTPException(503, 'Mevzuat kaynaklarının bütünlüğü doğrulanamadı. Kaynak araması yapılmadı.') from None
