"""Verify the 1.20.1 standalone receipt patch without contacting a model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from procurement_rag.service import retrieve_sources, NORMALIZER_SHA256
from procurement_rag.retrieval import RetrievalRequest
from procurement_rag.rationales_v2 import policy_hash


def verify(folder):
    folder=Path(folder).resolve();manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in manifest.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('normalizer_proof_changed: '+name)
    def read(name):return json.loads((folder/name).read_text(encoding='utf8'))
    for name in ('rag-normalizer-identity-contract.json','rag-normalizer-package-verification.json','rag-normalizer-package-comparison.json','rag-normalizer-package-compatibility.json','source-search/summary.json','large-review-summary.json'):
        assert read(name)['passed'],name
    for name in ('source-search/limit-paraphrase.json','source-search/mevzuat-kaynak-arama.json'):
        receipt=read(name);assert receipt['normalizer_sha256']==NORMALIZER_SHA256
        assert receipt==retrieve_sources(RetrievalRequest.model_validate(receipt['request']))
    seal=read('rag-normalizer-package-seal.json');verified=read('rag-normalizer-package-verification.json')
    assert seal['sha256']==verified['archive_sha256'] and seal['files']==verified['verified_members']
    assert not verified['user_database_shipped']
    assert read('source-search/summary.json')['normalizer_bytes_verified']
    assert read('rag-normalizer-package-comparison.json')['calculation_and_rag_policy_sources_unchanged']
    assert policy_hash()=='51000c4d28ed39b84f089ed8b53196a3d2e27db5b60710eb98adb41bcc984982'
    review=read('review.json');assert review['status']=='completed' and review['model']=='opencode/deepseek-v4.1-flash-free'
    return {'passed':True,'files_verified':len(manifest),'standalone_receipts_recomputed':2,'frozen_model_policy_unchanged':True,
        'new_model_calls':0,'expert_validated':False,'legal_validation':False}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);print(json.dumps(verify(p.parse_args().folder),ensure_ascii=False))
