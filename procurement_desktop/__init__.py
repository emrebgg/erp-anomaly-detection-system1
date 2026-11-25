"""Single-computer procurement review application."""
VERSION = '1.20.6'


def installation_id(root):
    from hashlib import sha256
    import os
    return sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()


def build_id(root):
    from hashlib import sha256
    paths = sorted([*root.glob('procurement_desktop/*.py'), *root.glob('procurement_legal/*.py'), *root.glob('procurement_rag/*.py'), *root.glob('procurement_process/*.py'),
                    *root.glob('procurement_desktop/dataset_library/*.py'), root/'procurement_desktop/datasets/library/catalog.json',
                    *root.glob('procurement_desktop/datasets/live-invoices/*'),
                    root/'invoice_benchmark/features.py', root/'invoice_benchmark/pair_features_v2.py',
                    *root.glob('procurement_grounding/*.py'), *root.glob('procurement_reasoning/*.py'), *root.glob('procurement_tender/*.py'), root/'procurement_tender/source_registry.json', root/'procurement_legal/corpus/registry.json',
                    root/'procurement_legal/corpus_v5/registry.json',
                    root/'procurement_legal/corpus_v6/registry.json',
                    root/'procurement_legal/corpus_v7/registry.json',
                    root/'procurement_desktop/history/application-1.4.3.zip', root/'procurement_desktop/history/application-1.5.0.zip',
                    root/'procurement_desktop/history/application-1.7.0.zip',
                    root/'procurement_desktop/history/application-1.7.1.zip',
                    root/'procurement_desktop/history/application-1.9.0.zip',
                    root/'procurement_desktop/history/application-1.9.1.zip',
                    root/'procurement_desktop/history/application-1.9.2.zip',
                    root/'procurement_desktop/history/application-1.9.3.zip',
                    root/'procurement_desktop/history/application-1.9.4.zip',
                    root/'procurement_desktop/history/application-1.10.0.zip',
                    root/'procurement_desktop/history/application-1.11.0.zip',
                    root/'procurement_desktop/history/application-1.11.1.zip',
                    root/'procurement_desktop/history/application-1.12.0.zip',
                    root/'procurement_desktop/history/application-1.12.1.zip',
                    root/'procurement_desktop/history/application-1.13.0.zip',
                    root/'procurement_desktop/history/application-1.14.0.zip',
                    root/'procurement_desktop/history/application-1.19.0.zip',
                    root/'procurement_desktop/history/application-1.20.1.zip',
                    root/'procurement_desktop/history/application-1.20.3-rag-v3.zip',
                    root/'procurement_desktop/history/application-1.20.3-before-process-guard.zip',
                    *root.glob('procurement_budget/*.py'), root/'procurement_budget/source_registry.json',
                    *root.glob('procurement_budget/corpus/*'),
                    *root.glob('procurement_contract/*.py'), *root.glob('procurement_contract/corpus/*'), root/'procurement_contract/source_registry.json',
                    *root.glob('procurement_payment/*.py'),
                    root/'procurement_desktop/datasets/bpi2019_sample.json',
                    root/'web/dist/index.html'])
    h = sha256()
    for path in paths:
        h.update(str(path.relative_to(root)).replace('\\', '/').encode())
        try: h.update(path.read_bytes())
        except FileNotFoundError: h.update(b'[missing]')
    return h.hexdigest()
