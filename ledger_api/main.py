"""FastAPI application: JSON endpoints under /api and, when built, the React interface at /.

Run with ``python -m uvicorn ledger_api.main:app --host 127.0.0.1 --port 8000``.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ledger_benchmark.explain import FIELDS

from . import reviews
from .store import ALARM_TIERS, TIER_LABELS, ArtifactsMissing, Workspace


class ReviewIn(BaseModel):
    verdict: str = Field(pattern='^(anomaly|normal|uncertain)$')
    note: str = Field(default='', max_length=2000)
    reviewer: str = Field(default='', max_length=120)


def create_app(root: Path | None = None, reviews_path: Path | None = None) -> FastAPI:
    root = Path(root or os.environ.get('LEDGER_ROOT') or Path(__file__).resolve().parents[1])
    workspace = Workspace(root, reviews_path)
    app = FastAPI(title='ERP muhasebe fişleri · System 1', docs_url='/api/docs', openapi_url='/api/openapi.json')
    app.state.workspace = workspace

    @app.exception_handler(ArtifactsMissing)
    async def artifacts_missing(_, exc: ArtifactsMissing):
        return JSONResponse(status_code=503, content={'detail': str(exc)})

    def dataset_or_404(key: str):
        try:
            return workspace.dataset(key)
        except KeyError:
            raise HTTPException(404, 'Veri kümesi bulunamadı; yüklenen dosyalar sunucu yeniden başlayınca silinir.') from None

    @app.get('/api/health')
    def health():
        return {'status': 'ok'}

    @app.get('/api/meta')
    def meta():
        return workspace.meta()

    @app.get('/api/datasets/{key}/summary')
    def summary(key: str):
        dataset_or_404(key)
        return workspace.summary(key)

    @app.get('/api/datasets/{key}/entries')
    def entries(key: str, tier: str = 'alarm', review: str = 'any', q: str = '', sort: str = '-score',
                page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200)):
        dataset_or_404(key)
        return workspace.entries(key, tier=tier, review=review, query=q, sort=sort, page=page, page_size=page_size)

    @app.get('/api/datasets/{key}/export.csv')
    def export(key: str, tier: str = 'alarm'):
        dataset_or_404(key)
        rows = workspace.entries(key, tier=tier, page=1, page_size=200)
        items = list(rows['items'])
        for page in range(2, (rows['total'] - 1) // 200 + 2):
            items.extend(workspace.entries(key, tier=tier, page=page, page_size=200)['items'])
        frame = pd.DataFrame(items, columns=['entry_id', 'score', 'tier_label', 'detector_label', 'user', 'entered',
                                             'document_date', 'gross', 'line_count', 'ref', 'text', 'review'])
        return Response(frame.to_csv(index=False, sep=';').encode('utf-8-sig'), media_type='text/csv',
                        headers={'Content-Disposition': f'attachment; filename="inceleme_kuyrugu_{tier}.csv"'})

    def entry_or_404(key: str, entry_id: str, evidence: bool = False):
        dataset_or_404(key)
        try:
            return workspace.evidence(key, entry_id) if evidence else workspace.entry(key, entry_id)
        except KeyError:
            raise HTTPException(404, 'Fiş bu veri kümesinde bulunamadı.') from None

    @app.get('/api/datasets/{key}/entries/{entry_id}')
    def entry(key: str, entry_id: str):
        return entry_or_404(key, entry_id)

    @app.get('/api/datasets/{key}/entries/{entry_id}/evidence')
    def evidence(key: str, entry_id: str):
        packet = entry_or_404(key, entry_id, evidence=True)
        return Response(json.dumps(packet, ensure_ascii=False, indent=2).encode('utf-8'), media_type='application/json',
                        headers={'Content-Disposition': f'attachment; filename="kanit_paketi_{entry_id}.json"'})

    @app.put('/api/datasets/{key}/entries/{entry_id}/review')
    def put_review(key: str, entry_id: str, body: ReviewIn):
        entry_or_404(key, entry_id)
        return reviews.save(workspace.reviews_path, key, entry_id, body.verdict, body.note, body.reviewer)

    @app.delete('/api/datasets/{key}/entries/{entry_id}/review', status_code=204)
    def delete_review(key: str, entry_id: str):
        entry_or_404(key, entry_id)
        reviews.delete(workspace.reviews_path, key, entry_id)

    @app.post('/api/uploads')
    async def upload(file: UploadFile = File(...), as_of: str = Form('')):
        content = await file.read()
        if not content:
            raise HTTPException(400, 'Dosya boş.')
        try:
            dataset = workspace.add_upload(file.filename or 'yuklenen.csv', content, as_of or None)
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(400, str(exc)) from exc
        table = workspace.table(dataset)
        return {'key': dataset.key, 'name': dataset.name, 'entries': int(len(table)),
                'alarms': int(table.tier.isin(ALARM_TIERS).sum()), 'audit_as_of': dataset.audit_as_of,
                'warnings': list(dataset.warnings)}

    @app.get('/api/evaluation')
    def evaluation(tier: str = 'medium'):
        if tier not in TIER_LABELS:
            raise HTTPException(400, 'Bilinmeyen risk seviyesi.')
        return workspace.evaluation(tier)

    @app.get('/api/files/template.csv')
    def template():
        content = pd.DataFrame(columns=[*FIELDS, 'text']).to_csv(index=False, sep=';').encode('utf-8-sig')
        return Response(content, media_type='text/csv', headers={'Content-Disposition': 'attachment; filename="fis_sablonu.csv"'})

    @app.get('/api/files/{name}')
    def artifact_file(name: str):
        workspace.ensure()
        known = {'example.csv': (workspace.output / 'etiketsiz_ornek.csv', 'text/csv', 'ornek_fisler.csv'),
                 'report.md': (workspace.output / 'report.md', 'text/markdown', 'deney_raporu.md'),
                 'handoff.md': (root / 'outputs' / 'HOCA_PROTOTIP_RAPORU.md', 'text/markdown', 'prototip_raporu.md')}
        if name not in known or not known[name][0].is_file():
            raise HTTPException(404, 'Dosya bulunamadı.')
        path, media_type, filename = known[name]
        return FileResponse(path, media_type=media_type, filename=filename)

    dist = root / 'web' / 'dist'
    if (dist / 'index.html').is_file():
        app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

        @app.get('/{path:path}', include_in_schema=False)
        def interface(path: str):
            if path.startswith('api/'):
                raise HTTPException(404, 'Bilinmeyen uç nokta.')
            candidate = dist / path
            if path and candidate.is_file() and dist in candidate.resolve().parents:
                return FileResponse(candidate)
            return FileResponse(dist / 'index.html')

    return app


app = create_app()
