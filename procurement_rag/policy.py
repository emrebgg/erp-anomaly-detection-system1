"""Explicit record-RAG versions; preserve every receipt's original policy."""
CURRENT_VERSION='procurement_rag_rationales_v3'


def for_version(version=None):
    if version in (None,CURRENT_VERSION):
        from . import rationales_v3
        return rationales_v3
    if version=='procurement_rag_rationales_v2':
        from . import rationales_v2
        return rationales_v2
    if version=='procurement_rag_rationales_v1':
        from . import rationales
        return rationales
    raise ValueError('unsupported_rag_policy')


def validate_bundle(bundle,result,corpus=None):
    if type(bundle) is not dict:raise ValueError('rag_bundle')
    return for_version(bundle.get('version','unsupported')).validate_bundle(bundle,result,corpus)
