"""FastAPI application: JSON endpoints under /api and, when built, the React interface at /.

Run with ``python -m uvicorn ledger_api.main:app --host 127.0.0.1 --port 8000``.
"""
from __future__ import annotations

import json
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Path as ApiPath, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ledger_benchmark.explain import FIELDS

from . import reviews
from .store import MAX_UPLOAD_BYTES, TIER_LABELS, ArtifactsMissing, Workspace
from .jobs import JobsBusy, UploadJobs, upload_result


class UploadByteLimit:
    """Bound the entire multipart body, including requests without Content-Length."""
    def __init__(self, app, jobs):
        self.app = app
        self.jobs = jobs

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope.get('method') != 'POST' or scope.get('path') not in ('/api/uploads', '/api/upload-jobs'):
            return await self.app(scope, receive, send)
        limit = 2 * MAX_UPLOAD_BYTES + 1024 * 1024  # current + optional history, each independently bounded
        headers = dict(scope.get('headers', []))
        try:
            declared = int(headers.get(b'content-length', b'0'))
        except ValueError:
            return await JSONResponse(status_code=400, content={'detail': 'Geçersiz Content-Length.'})(scope, receive, send)
        if declared > limit:
            return await JSONResponse(status_code=413, content={'detail': 'Dosya en fazla 40 MiB olabilir.'})(scope, receive, send)
        size = 0

        async def bounded_receive():
            nonlocal size
            message = await receive()
            size += len(message.get('body', b''))
            if size > limit:
                raise HTTPException(413, 'Dosya en fazla 40 MiB olabilir.')
            return message

        try:
            reservation = self.jobs.reserve()
        except JobsBusy as exc:
            return await JSONResponse(status_code=429, content={'detail': str(exc)},
                                      headers={'Retry-After': '2'})(scope, receive, send)
        scope.setdefault('state', {})['upload_reservation'] = reservation
        try:
            await self.app(scope, bounded_receive, send)
        finally:
            if not reservation.transferred:
                reservation.release()


class ReviewIn(BaseModel):
    verdict: str = Field(pattern='^(anomaly|normal|uncertain)$')
    note: str = Field(default='', max_length=2000)
    reviewer: str = Field(default='', max_length=120)


class ExpertAnnotationIn(BaseModel):
    expectedbinding: dict
    reviewer_id: str = Field(min_length=1, max_length=240)
    label: str = Field(pattern='^(anomaly|normal|uncertain|unassessable)$')
    note: str = Field(default='', max_length=4000)


class ExpertAdjudicationIn(BaseModel):
    expectedbinding: dict
    adjudicator_id: str = Field(min_length=1, max_length=240)
    label: str = Field(pattern='^(anomaly|normal|uncertain|unassessable)$')
    protocol_note: str = Field(min_length=1, max_length=4000)


def create_app(root: Path | None = None, reviews_path: Path | None = None) -> FastAPI:
    root = Path(root or os.environ.get('LEDGER_ROOT') or Path(__file__).resolve().parents[1])
    workspace = Workspace(root, reviews_path or (Path(os.environ['LEDGER_REVIEWS_PATH']) if os.environ.get('LEDGER_REVIEWS_PATH') else None))
    jobs = UploadJobs(workspace)

    @asynccontextmanager
    async def lifespan(_):
        yield
        await run_in_threadpool(jobs.close)

    app = FastAPI(title='ERP muhasebe fişleri · System 1', docs_url='/api/docs', openapi_url='/api/openapi.json', lifespan=lifespan)
    @app.get('/api/client-profile')
    def client_profile():
        return {'mode':'research','version':1}
    from .review_mode import ReviewOnlyGuard, review_only_enabled
    from .invoice_controls import InvoiceJSONLimit, router as invoice_controls_router
    review_only = review_only_enabled()
    app.add_middleware(ReviewOnlyGuard, enabled=review_only)
    app.add_middleware(UploadByteLimit, jobs=jobs)
    app.add_middleware(InvoiceJSONLimit)
    app.include_router(invoice_controls_router)
    from general_benchmark.service import router as research_router
    app.include_router(research_router(root))
    from payables_pilot.service import router as payables_router
    app.include_router(payables_router(root))
    from payables_model.service import router as payables_model_router
    app.include_router(payables_model_router(root))
    from payables_model_v2.service import router as payables_model_v2_router
    app.include_router(payables_model_v2_router(root))
    from payables_model_v3.service import router as payables_model_v3_router
    app.include_router(payables_model_v3_router(root))
    from payables_system2.service import router as payables_system2_router
    app.include_router(payables_system2_router(root))
    from payables_system2_v2.service import router as payables_system2_v2_router
    app.include_router(payables_system2_v2_router(root))
    from payables_system2_v3.service import router as payables_system2_v3_router
    app.include_router(payables_system2_v3_router(root))
    from payables_system2_controlled.service import router as payables_system2_controlled_router
    app.include_router(payables_system2_controlled_router(root))
    from procurement_legal.service import router as procurement_legal_router
    app.include_router(procurement_legal_router)
    from procurement_rag.service import router as procurement_rag_router
    app.include_router(procurement_rag_router)
    from repeat_specialist.service import router as repeat_specialist_router
    app.include_router(repeat_specialist_router(root))
    from procurement_grounding.service import router as procurement_grounding_router
    app.include_router(procurement_grounding_router(root))
    app.state.workspace = workspace
    app.state.upload_jobs = jobs
    real_lock = threading.Lock()
    real_service = None
    sales_lock = threading.Lock()
    sales_service = None
    sales_invoice_lock = threading.Lock()
    sales_invoice_services = {}
    invoice_benchmark_lock = threading.Lock()
    invoice_benchmark_services = {}
    sequence_lock = threading.Lock()
    sequence_service = None
    broad_lock = threading.Lock()
    broad_service = None
    recognition_lock = threading.Lock()
    recognition_services = {}
    expert_sample_lock = threading.Lock()
    expert_samples_service = None
    labeled_erp_lock = threading.Lock()
    labeled_erp_services = {}
    erpsim_context_lock = threading.Lock()
    erpsim_context_services = {}
    grouped_erpsim_lock = threading.Lock()
    grouped_erpsim_services = {}
    payment_lock = threading.Lock()
    payment_services = {}
    ieee_lock = threading.Lock()
    ieee_services = {}

    @app.exception_handler(ArtifactsMissing)
    async def artifacts_missing(_, exc: ArtifactsMissing):
        return JSONResponse(status_code=503, content={'detail': str(exc)})

    @app.exception_handler(ValueError)
    async def invalid_request(_, exc: ValueError):
        return JSONResponse(status_code=400, content={'detail': str(exc)})

    def dataset_or_404(key: str):
        try:
            return workspace.dataset(key)
        except KeyError:
            raise HTTPException(404, 'Veri kümesi bulunamadı.') from None

    @app.get('/api/health')
    def health():
        return {'status': 'ok'}

    @app.get('/api/expert-review/mode')
    def expert_review_mode():
        return {'review_only': review_only}

    @app.get('/api/anomaly-coverage')
    def anomaly_coverage():
        from anomaly_recognition.coverage import capability_scope
        return capability_scope()

    def sales_data():
        nonlocal sales_service
        try:
            with sales_lock:
                if sales_service is None:
                    from salt_audit.service import SalesAuditService
                    sales_service = SalesAuditService(root)
            sales_service.assert_unchanged()
            return sales_service
        except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
            raise HTTPException(503, 'Gerçek SAP satış analizi hazır değil veya bütünlük doğrulanamadı. '
                                'python -m salt_audit.pipeline komutunu çalıştırın. ' + str(exc)) from exc

    def sales_invoice_data(version: str):
        try:
            with sales_invoice_lock:
                if version not in sales_invoice_services:
                    from sales_invoices.service import SalesInvoiceService
                    sales_invoice_services[version] = SalesInvoiceService(root, version=version)
                service = sales_invoice_services[version]
            service.assert_unchanged()
            return service
        except Exception as exc:
            raise HTTPException(503, 'Satış faturası analizi hazır değil veya bütünlük doğrulanamadı. '
                                'python -m sales_invoices.pipeline komutunu çalıştırın. ' + str(exc)) from exc

    @app.get('/api/sales-invoices/report')
    def sales_invoice_report(version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        return sales_invoice_data(version).metadata()

    @app.get('/api/sales-invoices/candidates')
    def sales_invoice_candidates(version: str = Query('v2', pattern='^(v1|v2|v3)$'),
                                 partition: str = Query('test', pattern='^(all|train|calibration|test)$'),
                                 channel: str = Query('all', pattern='^(all|statistical|structural|product_context|data_quality|company_context|price_context)$'),
                                 q: str = Query('', max_length=200), page: int = Query(1, ge=1),
                                 page_size: int = Query(25, ge=1, le=100)):
        return sales_invoice_data(version).candidates(partition, channel, q, page, page_size)

    @app.get('/api/sales-invoices/documents/{invoice_id}/evidence')
    def sales_invoice_evidence(invoice_id: str, version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        from sales_invoices.service import InvoiceNotFound
        try:
            return sales_invoice_data(version).evidence(invoice_id)
        except InvoiceNotFound:
            raise HTTPException(404, 'Satış faturası bulunamadı.') from None

    @app.get('/api/sales-invoices/documents/{invoice_id}/lines.csv')
    def sales_invoice_lines_csv(invoice_id: str, version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        from sales_invoices.service import InvoiceNotFound
        try:
            payload = sales_invoice_data(version).lines_csv(invoice_id)
        except InvoiceNotFound:
            raise HTTPException(404, 'Satış faturası bulunamadı.') from None
        return Response(payload, media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="sales-invoice-{quote(invoice_id)}-lines.csv"'})

    @app.get('/api/sales-invoices/export.csv')
    def sales_invoice_export(version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        payload = sales_invoice_data(version).export_csv()
        return Response(payload, media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': 'attachment; filename="sales-invoices.csv"'})

    @app.get('/api/sales-invoices/review-sample')
    def sales_invoice_review_sample(version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        return sales_invoice_data(version).review_sample()

    @app.get('/api/sales-invoices/review-template.csv')
    def sales_invoice_review_template(version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        payload = sales_invoice_data(version).review_template_csv()
        return Response(payload, media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': 'attachment; filename="sales-invoice-review-template.csv"'})

    @app.get('/api/sales-invoices/review-sample/{invoice_id}/evidence')
    def sales_invoice_review_evidence(invoice_id: str, version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        from sales_invoices.service import InvoiceNotFound
        try:
            return sales_invoice_data(version).review_evidence(invoice_id)
        except InvoiceNotFound:
            raise HTTPException(404, 'Bu fatura kör inceleme örnekleminde bulunamadı.') from None

    @app.get('/api/sales-invoices/controlled-report')
    def sales_invoice_controlled_report(version: str = Query('v2', pattern='^(v1|v2|v3)$')):
        service = sales_invoice_data(version)
        service.assert_unchanged()
        return service.controlled_report

    def invoice_benchmark_data(version='v1'):
        try:
            with invoice_benchmark_lock:
                if version not in invoice_benchmark_services:
                    if version == 'v3':
                        from invoice_benchmark.augmentation_service_v3 import AugmentedInvoiceService
                        invoice_benchmark_services[version] = AugmentedInvoiceService(root)
                    elif version == 'v2':
                        from invoice_benchmark.pair_service_v2 import InvoicePairBenchmarkService
                        invoice_benchmark_services[version] = InvoicePairBenchmarkService(root)
                    else:
                        from invoice_benchmark.service import InvoiceBenchmarkService
                        invoice_benchmark_services[version] = InvoiceBenchmarkService(root)
                return invoice_benchmark_services[version]
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, 'Etiketli fatura deneyi hazırlanamadı; invoice_benchmark.pipeline, controls_pipeline ve controls_pipeline_v2; V2 için pair_pipeline_v2, V3 için augmentation_pipeline_v3 çıktılarını doğrulayın. ' + str(exc)) from exc

    @app.get('/api/invoice-benchmark/report')
    def invoice_benchmark_report(version: str = Query('v1', pattern='^(v1|v2|v3)$')):
        try:
            return invoice_benchmark_data(version).metadata()
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, 'Etiketli fatura kanıtı doğrulanamadı: ' + str(exc)) from exc

    @app.get('/api/invoice-benchmark/cases')
    def invoice_benchmark_cases(outcome: str = Query('all', pattern='^(all|tp|fp|fn|tn)$'),
                                q: str = Query('', max_length=200), page: int = Query(1, ge=1),
                                page_size: int = Query(20, ge=1, le=100), version: str = Query('v1', pattern='^(v1|v2|v3)$'),
                                topology: str = Query('all', pattern='^(all|T1_vendor_injection|T2_invoice_cycling|T3_payment_term_manipulation|T4_shell_supplier_ring|T5_wire_redirection)$')):
        try:
            reader = invoice_benchmark_data(version)
            return reader.cases(outcome, q, page, page_size) if topology == 'all' else reader.cases(outcome, q, page, page_size, topology=topology)
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, 'Etiketli fatura kanıtı doğrulanamadı: ' + str(exc)) from exc

    @app.get('/api/invoice-benchmark/cases/{transaction_id}')
    def invoice_benchmark_evidence(transaction_id: str, version: str = Query('v1', pattern='^(v1|v2|v3)$')):
        from invoice_benchmark.service import InvoiceCaseNotFound
        try:
            return invoice_benchmark_data(version).evidence(transaction_id)
        except InvoiceCaseNotFound:
            raise HTTPException(404, 'Seçilen değerlendirmede etiketli işlem bulunamadı.') from None
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, 'Etiketli fatura kanıtı doğrulanamadı: ' + str(exc)) from exc

    @app.get('/api/invoice-benchmark/model-explanation/{transaction_id}')
    def invoice_model_explanation(transaction_id: str, version: str = Query('v3', pattern='^v3$')):
        from invoice_benchmark.active_explanation_v3 import read_explanation
        from invoice_benchmark.service import InvoiceCaseNotFound
        try:
            return read_explanation(invoice_benchmark_data(version), transaction_id)
        except InvoiceCaseNotFound:
            raise HTTPException(404, 'Seçilen değerlendirmede etiketli işlem bulunamadı.') from None
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, 'Fatura model katkıları doğrulanamadı: ' + str(exc)) from exc

    @app.get('/api/invoice-benchmark/controls')
    def invoice_benchmark_controls(version: str = Query('v1', pattern='^(v1|v2|v3)$')):
        try:
            return invoice_benchmark_data(version).control_cases()
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, 'Temel fatura kanıtı doğrulanamadı: ' + str(exc)) from exc

    def sequence_data():
        nonlocal sequence_service
        real_data()  # verify the original BPI publisher release and baseline provenance
        try:
            with sequence_lock:
                if sequence_service is None:
                    from procurement.sequence_service import SequenceReviewService
                    sequence_service = SequenceReviewService(root)
            sequence_service.assert_unchanged()
            return sequence_service
        except (FileNotFoundError, ValueError, KeyError, OSError, RuntimeError) as exc:
            raise HTTPException(503, 'Ek süreç analizi hazır değil veya bütünlüğü doğrulanamadı. '
                                'python -m procurement.sequence --output outputs/bpi2019_sequence_v2 komutunu çalıştırın. ' + str(exc)) from exc

    def broad_data():
        nonlocal broad_service
        real_data()
        try:
            with broad_lock:
                if broad_service is None:
                    from procurement.broad_service import BroadReview
                    broad_service = BroadReview(root, real_data)
            broad_service.assert_unchanged()
            return broad_service
        except (FileNotFoundError, ValueError, KeyError, OSError, RuntimeError) as exc:
            raise HTTPException(503, 'Yerel süreç analizi hazır değil veya bütünlüğü doğrulanamadı. '
                                'python -m procurement.broad_pipeline_v3 komutunu çalıştırın. ' + str(exc)) from exc

    @app.get('/api/real-data/broad-report')
    def broad_report():
        return broad_data().report

    @app.get('/api/real-data/broad-candidates')
    def broad_candidates(q: str = Query('', max_length=200), page: int = Query(1, ge=1),
                         page_size: int = Query(20, ge=1, le=100),
                         signal: str = Query('all', pattern='^(all|sequence|timing|ood|multiple)$')):
        return broad_data().candidates(q, page, page_size, signal)

    @app.get('/api/real-data/broad-cases/{case_id}')
    def broad_case(case_id: str):
        from procurement.broad_service import BroadCaseNotFound
        try:
            return broad_data().case(case_id)
        except BroadCaseNotFound:
            raise HTTPException(404, 'Vaka kaynak görüntüsünde bulunamadı.') from None

    @app.get('/api/real-data/broad-cases/{case_id}/events.csv')
    def broad_events_csv(case_id: str):
        from procurement.broad_service import BroadCaseNotFound
        try:
            payload = broad_data().events_csv(case_id)
        except BroadCaseNotFound:
            raise HTTPException(404, 'Vaka kaynak görüntüsünde bulunamadı.') from None
        return Response(payload, media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="bpi-{quote(case_id)}-events.csv"'})

    def recognition_data(domain: str):
        try:
            with recognition_lock:
                service = recognition_services.get(domain)
                if service is None:
                    from .recognition import TypedRecognition
                    # Typed source checks operate directly on the verified
                    # normalized publisher snapshot; they do not depend on the
                    # separate sequence-ranking model being installed.
                    source_provider = sales_data if domain == 'sales' else real_data
                    service = TypedRecognition(root, domain, source_provider)
                    recognition_services[domain] = service
            service.assert_unchanged()
            return service
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(503, f'Türlendirilmiş {domain} analizi hazır değil veya bütünlüğü doğrulanamadı: {exc}') from exc

    @app.get('/api/real-data/sequence-report')
    def sequence_report():
        report = sequence_data().report()
        comparison = report['baseline_queue_comparison']
        return {**report, 'queue_comparison': {
            'baseline': comparison['baseline_review_queue_cases'],
            'new_union': comparison['new_sequence_cohort_union_cases'],
            'overlap': comparison['overlap_cases'],
            'new_only': comparison['new_candidates_not_in_baseline_queue'],
            'baseline_only': comparison['baseline_candidates_not_in_new_union']}}

    @app.get('/api/real-data/sequence-candidates')
    def sequence_candidates(q: str = Query('', max_length=200), page: int = Query(1, ge=1),
                            page_size: int = Query(20, ge=1, le=100)):
        return sequence_data().candidates(q, page, page_size)

    @app.get('/api/real-data/sequence-candidates/{case_id}/evidence')
    def sequence_evidence(case_id: str):
        from procurement.sequence_service import SequenceCandidateNotFound
        try:
            return sequence_data().evidence(case_id)
        except SequenceCandidateNotFound:
            raise HTTPException(404, 'Vaka ek süreç kuyruğunda bulunamadı.') from None

    @app.get('/api/real-data/recognition-report')
    def procurement_recognition_report():
        return recognition_data('procurement').report_payload()

    @app.get('/api/real-data/recognition-examples')
    def procurement_recognition_examples():
        return recognition_data('procurement').examples()

    @app.get('/api/real-data/recognition-source-findings')
    def procurement_recognition_source_findings(q: str = Query('', max_length=200),
                                                page: int = Query(1, ge=1),
                                                page_size: int = Query(25, ge=1, le=100),
                                                status: str = Query('observed_deviation', pattern='^(all|observed_deviation|review_signal)$')):
        try:
            return recognition_data('procurement').source_findings(q, page, page_size, status)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get('/api/real-data/recognition-examples/{example_id}')
    def procurement_recognition_example(example_id: str):
        from .recognition import RecognitionEntityNotFound
        try:
            return recognition_data('procurement').example(example_id)
        except RecognitionEntityNotFound:
            raise HTTPException(404, 'Kontrollü örnek bulunamadı.') from None

    @app.get('/api/real-data/cases/{case_id}/recognition')
    def procurement_recognition(case_id: str):
        from .recognition import RecognitionEntityNotFound
        try:
            return recognition_data('procurement').evaluate_procurement_case(case_id)
        except RecognitionEntityNotFound:
            raise HTTPException(404, 'Vaka kaynak görüntüsünde bulunamadı.') from None

    @app.get('/api/sales-real/meta')
    def sales_meta():
        return sales_data().meta()

    @app.get('/api/sales-real/candidates')
    def sales_candidates(channel: str = 'all', q: str = Query('', max_length=200),
                         page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)):
        return sales_data().candidates(channel, q, page, page_size)

    @app.get('/api/sales-real/documents/{document_id}/evidence')
    def sales_evidence(document_id: str):
        from salt_audit.service import SalesDocumentNotFound
        try:
            return sales_data().evidence(document_id)
        except SalesDocumentNotFound:
            raise HTTPException(404, 'Sipariş bu analizde bulunamadı.') from None

    @app.get('/api/sales-real/review-sample')
    def sales_sample():
        return sales_data().review_sample()

    @app.get('/api/sales-real/review-sample/{document_id}/evidence')
    def sales_sample_evidence(document_id: str):
        from salt_audit.service import SalesDocumentNotFound
        try:
            return sales_data().sample_evidence(document_id)
        except SalesDocumentNotFound:
            raise HTTPException(404, 'Sipariş bağımsız uzman örnekleminde bulunamadı.') from None

    @app.get('/api/sales-real/recognition-report')
    def sales_recognition_report():
        return recognition_data('sales').report_payload()

    @app.get('/api/sales-real/recognition-examples')
    def sales_recognition_examples():
        return recognition_data('sales').examples()

    @app.get('/api/sales-real/recognition-examples/{example_id}')
    def sales_recognition_example(example_id: str):
        from .recognition import RecognitionEntityNotFound
        try:
            return recognition_data('sales').example(example_id)
        except RecognitionEntityNotFound:
            raise HTTPException(404, 'Kontrollü örnek bulunamadı.') from None

    @app.get('/api/sales-real/documents/{document_id}/recognition')
    def sales_recognition(document_id: str):
        from .recognition import RecognitionEntityNotFound
        try:
            return recognition_data('sales').evaluate_sales_order(document_id)
        except RecognitionEntityNotFound:
            raise HTTPException(404, 'Sipariş SALT kaynak görüntüsünde bulunamadı.') from None

    @app.get('/api/sales-real/export.csv')
    def sales_export(channel: str = 'all', q: str = Query('', max_length=200)):
        return Response(sales_data().export_csv(channel, q), media_type='text/csv',
                        headers={'Content-Disposition': 'attachment; filename="gercek_satis_adaylari.csv"'})

    @app.get('/api/sales-real/report.md')
    def sales_report():
        return FileResponse(sales_data().output_dir / 'report.md', media_type='text/markdown', filename='gercek_satis_raporu.md')

    @app.get('/api/sales-real/files/{name}')
    def sales_research_file(name: str):
        known = {'sample.csv': ('expert_review_sample.csv', 'text/csv'),
                 'protocol.json': ('expert_review_protocol.json', 'application/json'),
                 'manifest.json': ('run_manifest.json', 'application/json')}
        if name not in known:
            raise HTTPException(404, 'Bilinmeyen araştırma dosyası.')
        filename, media_type = known[name]
        return FileResponse(sales_data().output_dir / filename, media_type=media_type, filename=filename)

    @app.get('/api/readiness')
    def readiness():
        workspace.ensure()
        return {'status': 'ready', 'model': workspace.model_info(), 'system2_used': False,
                'persistent_analyses': True, 'external_history_isolated_by_default': True}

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
    def export(key: str, tier: str = 'alarm', review: str = 'any', q: str = '', sort: str = '-score'):
        dataset_or_404(key)
        filters = {'tier': tier, 'review': review, 'query': q, 'sort': sort, 'page_size': 200}
        rows = workspace.entries(key, page=1, **filters)
        items = list(rows['items'])
        for page in range(2, (rows['total'] - 1) // 200 + 2):
            items.extend(workspace.entries(key, page=page, **filters)['items'])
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
                        headers={'Content-Disposition': f"attachment; filename*=UTF-8''{quote('kanit_paketi_' + entry_id + '.json', safe='')}"})

    @app.put('/api/datasets/{key}/entries/{entry_id}/review')
    def put_review(key: str, entry_id: str, body: ReviewIn):
        entry_or_404(key, entry_id)
        return reviews.save(workspace.reviews_path, workspace.review_scope(key), entry_id, body.verdict, body.note, body.reviewer)

    @app.delete('/api/datasets/{key}/entries/{entry_id}/review', status_code=204)
    def delete_review(key: str, entry_id: str, reviewer: str = Query('', max_length=120)):
        entry_or_404(key, entry_id)
        reviews.delete(workspace.reviews_path, workspace.review_scope(key), entry_id, reviewer)

    @app.get('/api/datasets/{key}/entries/{entry_id}/review-history')
    def review_history(key: str, entry_id: str):
        entry_or_404(key, entry_id)
        return {'items': reviews.history(workspace.reviews_path, workspace.review_scope(key), entry_id)}

    async def upload_content(file):
        pieces, size = [], 0
        try:
            while piece := await file.read(1024 * 1024):
                size += len(piece)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, 'Dosya en fazla 40 MiB olabilir.')
                pieces.append(piece)
        finally:
            await file.close()
        if not size:
            raise HTTPException(400, 'Dosya boş.')
        return b''.join(pieces)

    @app.post('/api/uploads')
    async def upload(file: UploadFile = File(...), as_of: str = Form(''),
                     company_id: str = Form('external', max_length=120), history_scope: str = Form('isolated'),
                     history_file: UploadFile | None = File(None)):
        content = await upload_content(file)
        history_content = await upload_content(history_file) if history_file is not None else None
        try:
            dataset = await run_in_threadpool(workspace.add_upload, file.filename or 'yuklenen.csv', content,
                                              as_of or None, company_id, history_scope, history_content=history_content)
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(400, str(exc)) from exc
        return upload_result(workspace, dataset)

    @app.post('/api/upload-jobs', status_code=202)
    async def upload_job(request: Request, file: UploadFile = File(...), as_of: str = Form(''),
                         company_id: str = Form('external', max_length=120), history_scope: str = Form('isolated'),
                         history_file: UploadFile | None = File(None)):
        content = await upload_content(file)
        history_content = await upload_content(history_file) if history_file is not None else None
        try:
            return jobs.submit(file.filename or 'yuklenen.csv', content, as_of or None, company_id, history_scope, history_content,
                               reservation=request.state.upload_reservation)
        except JobsBusy as exc:
            raise HTTPException(429, str(exc), headers={'Retry-After': '2'}) from exc

    @app.get('/api/upload-jobs/{job_id}')
    def upload_job_status(job_id: str):
        try:
            return jobs.get(job_id)
        except KeyError:
            raise HTTPException(404, 'Yükleme işi bulunamadı.') from None

    def real_data():
        nonlocal real_service
        with real_lock:
            from procurement.real_data_service import RealDataReview
            try:
                if real_service is None:
                    real_service = RealDataReview(root)
                real_service.assert_unchanged()
            except (OSError, ValueError, KeyError) as exc:
                raise HTTPException(503, f'Gerçek veri deneyi hazır değil veya değişmiş: {exc}. python bpi2019.py ve python real_data_review.py çalıştırın.') from exc
        return real_service

    def labeled_erp_data(version=None):
        try:
            key = version or 'active'
            with labeled_erp_lock:
                if key not in labeled_erp_services:
                    from labeled_erp.service import active_review, LabeledReview
                    labeled_erp_services[key] = active_review(root) if version is None else LabeledReview(root, version=version)
            service = labeled_erp_services[key]
            service.assert_unchanged()
            return service
        except HTTPException:
            raise
        except (ImportError, OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, f'Etiketli SAP deneyi hazır değil veya bütünlüğü doğrulanamadı: {exc}') from exc

    @app.get('/api/labeled-erp/report')
    def labeled_erp_report(version: str | None = Query(None, pattern='^(v1|v2)$')):
        return labeled_erp_data(version).report_payload()

    @app.get('/api/labeled-erp/diagnostics')
    def labeled_erp_diagnostics(version: str | None = Query(None, pattern='^(v1|v2)$')):
        try:
            from labeled_erp.diagnostic_service import read_diagnostics
            service = labeled_erp_data(version)
            report = service.report_payload()
            if report.get('version') == 'sap_ides_context_v2':
                return {'parent_analysis_id': report['analysis_id'], 'scope_note': 'Post-test diagnostics of development results.',
                        'tables': [table['post_test_diagnostics'] for table in report['tables']]}
            return read_diagnostics(root, service.output, report)
        except (ImportError, OSError, ValueError, KeyError, RuntimeError, StopIteration) as exc:
            raise HTTPException(503, f'Etiketli SAP hata incelemesi hazır değil veya değişmiş: {exc}') from exc

    @app.get('/api/labeled-erp/examples')
    def labeled_erp_examples(table: str = Query('accounting', pattern='^(accounting|changes)$'),
                              outcome: str = Query('fn', pattern='^(tp|fp|fn|tn)$'),
                              page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                              version: str | None = Query(None, pattern='^(v1|v2)$')):
        return labeled_erp_data(version).examples(table, outcome, page, page_size)

    @app.get('/api/labeled-erp/evidence/{table}/{row_id}')
    def labeled_erp_evidence(table: str, row_id: str, version: str | None = Query(None, pattern='^(v1|v2)$')):
        if table not in ('accounting', 'changes'):
            raise HTTPException(404, 'Etiketli SAP tablosu bulunamadı.')
        try:
            from labeled_erp.service import LabeledRowNotFound
        except ImportError as exc:
            raise HTTPException(503, f'Etiketli SAP deneyi hazır değil veya bütünlüğü doğrulanamadı: {exc}') from exc
        try:
            return labeled_erp_data(version).evidence(table, row_id)
        except LabeledRowNotFound:
            raise HTTPException(404, 'Kayıt etiketli SAP kaynağında bulunamadı.') from None
        except KeyError:
            raise HTTPException(404, 'Kayıt etiketli SAP kaynağında bulunamadı.') from None

    def erpsim_context_data(version=None):
        version_key = version or 'v1'
        try:
            with erpsim_context_lock:
                service = erpsim_context_services.get(version_key)
                if service is None:
                    from erpsim_context.service import ErpsimReview
                    # Keep the historical one-argument construction for v1
                    # callers and test doubles; newer studies are explicit opt-ins.
                    service = ErpsimReview(root) if version_key == 'v1' else ErpsimReview(root, version_key)
                    erpsim_context_services[version_key] = service
            return service
        except (ImportError, OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, f'ERPsim deneyi hazır değil veya bütünlüğü doğrulanamadı: {exc}') from exc

    def erpsim_context_result(service, method, *args):
        # Public review methods verify all hashes immediately before serving.
        # Avoid a second full lineage hash in the cache lookup above.
        try:
            return getattr(service, method)(*args)
        except (ImportError, OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(503, f'ERPsim deneyi hazır değil veya bütünlüğü doğrulanamadı: {exc}') from exc

    def erpsim_context_model(service, model):
        try:
            return service.inspect_model(model)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get('/api/erpsim-context/report')
    def erpsim_context_report(version: str | None = Query(None, pattern='^(v1|v2|v3|v4|v5)$')):
        return erpsim_context_result(erpsim_context_data(version), 'report_payload')

    @app.get('/api/erpsim-context/examples')
    def erpsim_context_examples(outcome: str = Query('fn', pattern='^(tp|fp|fn|tn)$'),
                               page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                               model: str = Query('selected', pattern='^(selected|[A-Za-z0-9_]{1,80})$'),
                               version: str | None = Query(None, pattern='^(v1|v2|v3|v4|v5)$')):
        service = erpsim_context_data(version)
        name = erpsim_context_model(service, model)
        return erpsim_context_result(service, 'examples', outcome, page, page_size, name)

    @app.get('/api/erpsim-context/evidence/{document_id}')
    def erpsim_context_evidence(document_id: str,
                               model: str = Query('selected', pattern='^(selected|[A-Za-z0-9_]{1,80})$'),
                               version: str | None = Query(None, pattern='^(v1|v2|v3|v4|v5)$')):
        from erpsim_context.service import DocumentNotFound
        service = erpsim_context_data(version)
        name = erpsim_context_model(service, model)
        try:
            return erpsim_context_result(service, 'evidence', document_id, name)
        except DocumentNotFound:
            raise HTTPException(404, 'Belge etiketli ERPsim değerlendirmesinde bulunamadı.') from None

    def grouped_erpsim_result(method, *args):
        try:
            from erpsim_context.grouped_service_v6 import GroupedDocumentNotFound
        except ImportError as exc:
            raise HTTPException(503, f'Grup ayrımlı ERPsim bağımlılıkları hazır değil: {exc}') from exc
        try:
            with grouped_erpsim_lock:
                service = grouped_erpsim_services.get('v6')
                if service is None:
                    from erpsim_context.grouped_service_v6 import GroupedReview
                    service = GroupedReview(root)
                    grouped_erpsim_services['v6'] = service
            return getattr(service, method)(*args)
        except GroupedDocumentNotFound:
            raise HTTPException(404, 'Belge grup ayrımlı ERPsim değerlendirmesinde bulunamadı.') from None
        except (ImportError, OSError, ValueError, KeyError, RuntimeError, AssertionError) as exc:
            raise HTTPException(503, f'Grup ayrımlı ERPsim deneyi hazır değil veya değişmiş: {exc}') from exc

    @app.get('/api/erpsim-grouped/report')
    def grouped_erpsim_report():
        return grouped_erpsim_result('report_payload')

    @app.get('/api/erpsim-grouped/examples')
    def grouped_erpsim_examples(outcome: str = Query('fn', pattern='^(tp|fp|fn|tn)$'),
                               page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                               model: str = Query('selected', pattern='^(selected|source_cb_sqrt|relation_cb_sqrt|relation_cb_balanced|relation_lgb_balanced)$')):
        return grouped_erpsim_result('examples', outcome, page, page_size, model)

    @app.get('/api/erpsim-grouped/evidence/{document_id}')
    def grouped_erpsim_evidence(document_id: str,
                               model: str = Query('selected', pattern='^(selected|source_cb_sqrt|relation_cb_sqrt|relation_cb_balanced|relation_lgb_balanced)$')):
        return grouped_erpsim_result('evidence', document_id, model)

    def payment_result(method, *args):
        try:
            from payment_benchmark.service import PaymentReview, CardRowNotFound
        except ImportError as exc:
            raise HTTPException(503, f'Kart karşılaştırması bağımlılıkları hazır değil: {exc}') from exc
        try:
            with payment_lock:
                service = payment_services.get('v1')
                if service is None:
                    service = PaymentReview(root)
                    payment_services['v1'] = service
            return getattr(service, method)(*args)
        except CardRowNotFound:
            raise HTTPException(404, 'İşlem kart karşılaştırması test döneminde bulunamadı.') from None
        except (ImportError, OSError, ValueError, KeyError, RuntimeError, AssertionError) as exc:
            raise HTTPException(503, f'Kart karşılaştırması hazır değil veya değişmiş: {exc}') from exc

    payment_pattern = '^(selected|doc_source_cb_nan_sqrt|doc_source_cb_nan_balanced|doc_source_cb_nan_none|doc_source_lgb_native_balanced|doc_source_xgb_onehot_none)$'

    @app.get('/api/card-payments/report')
    def payment_report():
        return payment_result('report_payload')

    @app.get('/api/card-payments/examples')
    def payment_examples(outcome: str = Query('fn', pattern='^(all|tp|fp|fn|tn)$'),
                         page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50),
                         model: str = Query('selected', pattern=payment_pattern)):
        return payment_result('examples', outcome, page, page_size, model)

    @app.get('/api/card-payments/evidence/{row_id}')
    def payment_evidence(row_id: int = ApiPath(ge=0), model: str = Query('selected', pattern=payment_pattern)):
        return payment_result('evidence', row_id, model)

    def ieee_result(method, *args, version='v1'):
        try:
            from ieee_benchmark.service import IeeeReview, IeeeRowNotFound
            if version == 'v2':
                from ieee_benchmark.service_v2 import IeeeContextReview as IeeeReview
        except ImportError as exc:
            raise HTTPException(503, f'IEEE işlem deneyi bağımlılıkları hazır değil: {exc}') from exc
        try:
            with ieee_lock:
                service = ieee_services.get(version)
                if service is None:
                    service = IeeeReview(root)
                    ieee_services[version] = service
            return getattr(service, method)(*args)
        except IeeeRowNotFound:
            raise HTTPException(404, 'İşlem IEEE zaman testinde bulunamadı.') from None
        except (ImportError, OSError, ValueError, KeyError, RuntimeError, AssertionError) as exc:
            raise HTTPException(503, f'IEEE işlem deneyi hazır değil veya değişmiş: {exc}') from exc

    ieee_mode_pattern = '^(precision90|balanced80|recall90)$'
    ieee_model_pattern = '^(selected|catboost_baseline_gpu|catboost_sqrt_gpu|catboost_balanced_gpu|lightgbm_weight10|lightgbm_balanced|mean_all|max_all)$'

    @app.get('/api/ieee/report')
    def ieee_report(version: str = Query('v1', pattern='^(v1|v2)$')):
        return ieee_result('report_payload', version=version)

    @app.get('/api/ieee/examples')
    def ieee_examples(outcome: str = Query('fn', pattern='^(tp|fp|fn|tn)$'),
                      page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50),
                      mode: str = Query('balanced80', pattern=ieee_mode_pattern),
                      model: str = Query('selected', pattern=ieee_model_pattern),
                      version: str = Query('v1', pattern='^(v1|v2)$')):
        return ieee_result('examples', outcome, page, page_size, mode, model, version=version)

    @app.get('/api/ieee/evidence/{row_id}')
    def ieee_evidence(row_id: int = ApiPath(ge=0), mode: str = Query('balanced80', pattern=ieee_mode_pattern),
                      model: str = Query('selected', pattern=ieee_model_pattern),
                      version: str = Query('v1', pattern='^(v1|v2)$')):
        return ieee_result('evidence', row_id, mode, model, version=version)

    def expert_procurement_source():
        # A new sample is bound to the new detector. Earlier samples/labels stay
        # in their original immutable registries; corruption never falls back.
        present = any((root / 'outputs' / name).exists() for name in ('bpi_broad_v3', 'bpi_broad_v2'))
        return broad_data() if present else real_data()

    def expert_samples():
        nonlocal expert_samples_service
        with expert_sample_lock:
            if expert_samples_service is None:
                from .expert_review import ExpertReviewStore
                from .expert_source import FrozenExpertSamples
                expert_samples_service = FrozenExpertSamples(
                    root, sales_data, expert_procurement_source,
                    ExpertReviewStore(root / 'outputs' / 'expert_annotations.sqlite'))
        return expert_samples_service

    def expert_call(function, *args, **kwargs):
        from .expert_source import ExpertSampleUnavailable
        try:
            return function(*args, **kwargs)
        except ExpertSampleUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(404, str(exc).strip("'")) from exc
        except ValueError as exc:
            if 'stale or mismatched' in str(exc):
                raise HTTPException(409, str(exc)) from exc
            raise

    @app.get('/api/expert-review/{domain}/sample')
    def expert_sample(domain: str):
        return expert_call(expert_samples().sample, domain)

    @app.get('/api/expert-review/{domain}/sample/{entity_id}/evidence')
    def expert_sample_evidence(domain: str, entity_id: str,
                               sample_id: str = Query(..., min_length=64, max_length=64),
                               source_analysis_id: str = Query(..., max_length=240),
                               detector_analysis_id: str = Query(..., max_length=240),
                               protocol_version: str = Query(..., max_length=240),
                               sample_sha256: str = Query(..., min_length=64, max_length=64)):
        binding = {'sample_id': sample_id, 'source_analysis_id': source_analysis_id, 'detector_analysis_id': detector_analysis_id,
                   'protocol_version': protocol_version, 'sample_sha256': sample_sha256}
        return expert_call(expert_samples().evidence, domain, entity_id, binding)

    @app.put('/api/expert-review/{domain}/sample/{entity_id}/annotations')
    def expert_annotation(domain: str, entity_id: str, body: ExpertAnnotationIn):
        return expert_call(expert_samples().annotate, domain, entity_id, body.model_dump())

    @app.post('/api/expert-review/{domain}/sample/{entity_id}/adjudication')
    def expert_adjudication(domain: str, entity_id: str, body: ExpertAdjudicationIn):
        return expert_call(expert_samples().adjudicate, domain, entity_id, body.model_dump())

    @app.get('/api/expert-review/{domain}/sample/{entity_id}/history')
    def expert_history(domain: str, entity_id: str,
                       sample_id: str = Query(..., min_length=64, max_length=64),
                       source_analysis_id: str = Query(..., max_length=240),
                       detector_analysis_id: str = Query(..., max_length=240),
                       protocol_version: str = Query(..., max_length=240),
                       sample_sha256: str = Query(..., min_length=64, max_length=64)):
        binding = {'sample_id': sample_id, 'source_analysis_id': source_analysis_id, 'detector_analysis_id': detector_analysis_id,
                   'protocol_version': protocol_version, 'sample_sha256': sample_sha256}
        return expert_call(expert_samples().history, domain, entity_id, binding)

    @app.get('/api/expert-review/{domain}/sample/metrics')
    def expert_metrics(domain: str,
                       sample_id: str = Query(..., min_length=64, max_length=64),
                       source_analysis_id: str = Query(..., max_length=240),
                       detector_analysis_id: str = Query(..., max_length=240),
                       protocol_version: str = Query(..., max_length=240),
                       sample_sha256: str = Query(..., min_length=64, max_length=64)):
        binding = {'sample_id': sample_id, 'source_analysis_id': source_analysis_id, 'detector_analysis_id': detector_analysis_id,
                   'protocol_version': protocol_version, 'sample_sha256': sample_sha256}
        return expert_call(expert_samples().metrics, domain, binding)

    @app.get('/api/real-data')
    def real_summary():
        return real_data().summary()

    @app.get('/api/real-data/candidates')
    def real_candidates(q: str = '', channel: str = 'all', page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)):
        return real_data().candidates(q, channel, page, page_size)

    @app.get('/api/real-data/candidates/{case_id}/evidence')
    def real_evidence(case_id: str):
        from procurement.real_data_service import ReviewCaseNotFound
        try:
            packet = real_data().evidence(case_id)
        except ReviewCaseNotFound:
            raise HTTPException(404, 'İnceleme adayı bulunamadı.') from None
        scope = 'bpi2019-' + real_data().analysis_manifest['analysis_id']
        packet['expert_review'] = reviews.for_dataset(workspace.reviews_path, scope).get(case_id)
        return packet

    @app.put('/api/real-data/candidates/{case_id}/review')
    def put_real_review(case_id: str, body: ReviewIn):
        real_evidence(case_id)
        scope = 'bpi2019-' + real_data().analysis_manifest['analysis_id']
        return reviews.save(workspace.reviews_path, scope, case_id, body.verdict, body.note, body.reviewer)

    @app.get('/api/real-data/candidates/{case_id}/review-history')
    def real_review_history(case_id: str):
        real_evidence(case_id)
        scope = 'bpi2019-' + real_data().analysis_manifest['analysis_id']
        return {'items': reviews.history(workspace.reviews_path, scope, case_id)}

    @app.delete('/api/real-data/candidates/{case_id}/review', status_code=204)
    def delete_real_review(case_id: str, reviewer: str = Query('', max_length=120)):
        real_evidence(case_id)
        scope = 'bpi2019-' + real_data().analysis_manifest['analysis_id']
        reviews.delete(workspace.reviews_path, scope, case_id, reviewer)

    @app.get('/api/real-data/review-sample')
    def real_review_sample():
        service = real_data()
        frame = pd.read_csv(service.output_dir / 'expert_review_sample.csv', dtype={'case_id': str, 'purchase_document': str})
        frame = frame.sort_values('case_id', kind='stable')
        return {'analysis_id': service.analysis_manifest['analysis_id'], 'total': len(frame),
                'items': [{'case_id': str(row.case_id), 'purchase_document': str(row.purchase_document),
                           'process_category': str(row.item_category)} for row in frame.itertuples()]}

    @app.get('/api/real-data/review-sample/{case_id}/evidence')
    def real_sample_evidence(case_id: str):
        from procurement.real_data_service import ReviewCaseNotFound
        try:
            return real_data().sample_evidence(case_id)
        except ReviewCaseNotFound:
            raise HTTPException(404, 'Vaka bağımsız uzman örnekleminde bulunamadı.') from None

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
        if name == 'real-data-report.md':
            target = root / 'REAL_DATA_VALIDATION.md'
            if not target.is_file():
                raise HTTPException(404, 'Dosya bulunamadı.')
            return FileResponse(target, media_type='text/markdown', filename='gercek_veri_raporu.md')
        real_files = {'real-data-expert-sample.csv': ('expert_review_sample.csv', 'text/csv'),
                      'real-data-expert-protocol.json': ('expert_review_protocol.json', 'application/json'),
                      'real-data-manifest.json': ('analysis_manifest.json', 'application/json')}
        if name in real_files:
            filename, media_type = real_files[name]
            return FileResponse(real_data().output_dir / filename, media_type=media_type, filename=filename)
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
