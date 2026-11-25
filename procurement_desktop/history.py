"""Pinned historical calculations remain verifiable after current rules change."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from hashlib import sha256

ARCHIVE = Path(__file__).with_name('history') / 'application-1.4.3.zip'
ARCHIVE_SHA256 = '41a5cea732957c42ff8702c5d5e33b06cdf9d04494a7153eab3e7d20677e75f9'
LEGACY_ENGINE = '397b213392a2dcbabbaeee85c5049b6992e5e4c726207a859294328f5b30147f'
LEGACY_CORPUS = '88249d5e694c1257c6559f708313125711720327d0bbcbda8e1dcb0e4113dc12'
V5_ENGINE = '29f34f11c69cef1f90febaebc8ba77f1b6f195649bc740cdb4674d849c3d614a'
V5_CORPUS = 'd7b45d290616d219bd10a042320d58ff4231bfa2b0d76ac78738ab650fbf941c'
V5_ARCHIVE = Path(__file__).with_name('history') / 'application-1.5.0.zip'
V5_ARCHIVE_SHA256 = '481bd868ed5efadd6d6bdfd9687efdeb5d1dcde960cf1d51b15e459e26307b21'
V6_ENGINE = 'b5d089b8a64504db62ea567167453f115096804fd4838ecdd441fff35536c489'
V6_CORPUS = '56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f'
V6_ARCHIVE = Path(__file__).with_name('history') / 'application-1.7.0.zip'
V6_ARCHIVE_SHA256 = 'acf09f62cc5ac4b54d2404e3e4ac469e4578029c7b3fad09b3dc4e27425a3342'
V6_PATCH_ENGINE = '71a22e43cd03488c4a4cc2f7fd61c02fd577a635916ab65b7dd926c320d2e1aa'
V6_PATCH_ARCHIVE = Path(__file__).with_name('history') / 'application-1.7.1.zip'
V6_PATCH_ARCHIVE_SHA256 = '6e1d0c62247c69f187c82fb019d80f90f32072b6f9e597c1f771e1ac63f5382e'
BUDGET_V1_ENGINE = '67c9521cba8478b8b5eb3f9f1b2e50eb2a0bfc24095e42e32571d59e8cd213f5'
BUDGET_V1_ARCHIVE = Path(__file__).with_name('history') / 'application-1.9.0.zip'
BUDGET_V1_ARCHIVE_SHA256 = '5642fd90ffa717105c64e9b2e4775330893c88a58608353f2ab96fa2f6880fe1'
INTAKE_LEGACY_ENGINE = '29125275750ee9010a97aa11accf4b9562c4d6930512fbcdf8badf124b91bdd8'
INTAKE_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.9.1.zip'
INTAKE_LEGACY_ARCHIVE_SHA256 = '51e0d1e02579cbd34f5da1cb96e7659fe2c4058917d485abce39bcddcbe3d88f'
LINKAGE_LEGACY_ENGINE = 'f8aee266e6c9eebdacaf4ea0a9397f228a1e25818dc75039c4bb7b970c4d1d50'
LINKAGE_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.9.2.zip'
LINKAGE_LEGACY_ARCHIVE_SHA256 = '465a9e25f581dc5324703af58fd7ba4753fdfac292f127612befbb5855a2734c'
SCOPE_LEGACY_ENGINE = '035a42075c559cc4f2ed9088869f5678bee486c9aaf827c991c58479e17ad66b'
SCOPE_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.9.3.zip'
SCOPE_LEGACY_ARCHIVE_SHA256 = '075ec034d8494d71a20ab31dd01326f621b5bbf00be3a140c3ad1b89d2e66a46'
DRAFT_LEGACY_ENGINE = '9fd2ec625bdf7dcd7f1d849a85e3863d1145ef0a93499d9322ea0672882e7836'
DRAFT_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.9.4.zip'
DRAFT_LEGACY_ARCHIVE_SHA256 = '023082904ec67ae1852572d57ca1795526aa5965b0406ea997ea314840db1fc0'
PROVISION_LEGACY_ENGINE = 'c48403e0388503b690a56d00e8e1b963613a3c76b8c01152c1b69c46b5dc5b30'
PROVISION_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.10.0.zip'
PROVISION_LEGACY_ARCHIVE_SHA256 = '19aedfbe691d9001f47b826559863b357557a156bedf724179f3d71d334c7289'
PROVISION_V2_LEGACY_ENGINE = '6af5843860c914c7dac473734dfbb08fb565b1d6cd98d5255a21f9b55990aefe'
PROVISION_V2_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.11.0.zip'
PROVISION_V2_LEGACY_ARCHIVE_SHA256 = '8137e37aa90520183cc86feb82c90d65f1980fec38158dbd7f311d5da060bd64'
RUNTIME_LEGACY_ENGINE = 'c2e3a7a4c9f43a63ac783cccea1dceaacd5ba3aa67493d973f13432c1838f0b0'
RUNTIME_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.11.1.zip'
RUNTIME_LEGACY_ARCHIVE_SHA256 = '47f5f326883e4339e9b6fa5eb1eb5917ed9344d7781a52caf44311752e3a0cdc'
GEMMA_LEGACY_ENGINE = '65f5fa96005ad973a8eced4a0b7763df3bd823469e98981c34cdb86f671ac0b8'
GEMMA_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.12.0.zip'
GEMMA_LEGACY_ARCHIVE_SHA256 = '8c35cbf6317c28209d72c8a2497c914b20441cf134f1bf37e0c3c834df9ee487'
CONDITION_INTAKE_LEGACY_ENGINE = 'caf0ad106c77598ffc3cb0b74b3d59a7aaec363e440360559856785c9d034c96'
CONDITION_INTAKE_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.12.1.zip'
CONDITION_INTAKE_LEGACY_ARCHIVE_SHA256 = '9daed9ea53ba88213f36c2dd70e7857c24c4ff4a6b4ada46db03cb08b4dd606c'
COMMITTEE_LEGACY_ENGINE = '0088ab43b3d62342d4bc7790d724c950435e52c029d8ae11125c5a9b93cf8e87'
COMMITTEE_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.13.0.zip'
COMMITTEE_LEGACY_ARCHIVE_SHA256 = '073668c0b58cbf2c6558627bb7154d16da03aece79b2c4e83fc11b2ca91c5361'
V7_CORPUS = 'a5877c318713fdb1ebff7fd938ea55ff5c0f8bfea551489d37283ebf292f3ea9'
COMMITTEE_V1_LEGACY_ENGINE = 'd38d2ffd24ad53cda9d3b0d90378dfd2c54b66e8ad1ab32dd4936c532471e675'
COMMITTEE_V1_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.14.0.zip'
COMMITTEE_V1_LEGACY_ARCHIVE_SHA256 = '9d7040f09e3e4bfa17050059182d943047015013f25d1a3d8ba3aac7fb2b98db'
IDENTITIES = {(LEGACY_ENGINE, LEGACY_CORPUS), (V5_ENGINE, V5_CORPUS), (V6_ENGINE, V6_CORPUS), (V6_PATCH_ENGINE, V6_CORPUS), (BUDGET_V1_ENGINE, V6_CORPUS), (INTAKE_LEGACY_ENGINE, V6_CORPUS), (LINKAGE_LEGACY_ENGINE, V6_CORPUS), (SCOPE_LEGACY_ENGINE, V6_CORPUS), (DRAFT_LEGACY_ENGINE, V6_CORPUS), (PROVISION_LEGACY_ENGINE, V6_CORPUS), (PROVISION_V2_LEGACY_ENGINE, V6_CORPUS), (RUNTIME_LEGACY_ENGINE, V6_CORPUS), (GEMMA_LEGACY_ENGINE, V6_CORPUS), (CONDITION_INTAKE_LEGACY_ENGINE, V6_CORPUS)}
IDENTITIES.add((COMMITTEE_LEGACY_ENGINE, V6_CORPUS))
IDENTITIES.add((COMMITTEE_V1_LEGACY_ENGINE, V7_CORPUS))
RAG_PROCESS_V119_ENGINE = 'b360390fb4bcec7c421df5c5c7f4be942f198b3c0d80528a63498b0b567cd44e'
RAG_PROCESS_V119_ARCHIVE = Path(__file__).with_name('history') / 'application-1.19.0.zip'
RAG_PROCESS_V119_ARCHIVE_SHA256 = '1f0612e20c94a65a383dda7cfc171a44748f6fc58fa32da60010093ec261f5c2'
IDENTITIES.add((RAG_PROCESS_V119_ENGINE, V7_CORPUS))
RAG_V1201_ENGINE = 'aeb257964b9801d67ec1f3941b67f85cab4d297c9c5386034bb24943c9ec26f6'
RAG_V1201_ARCHIVE = Path(__file__).with_name('history') / 'application-1.20.1.zip'
RAG_V1201_ARCHIVE_SHA256 = 'cc6c7ea4531aaf1b03edfac604d8ef021dce56f632b064fbb856437a1ead0921'
IDENTITIES.add((RAG_V1201_ENGINE, V7_CORPUS))
RAG_V3_AUDIT_ENGINE = 'eeadaa4614def142a5b71f569136db80bc6dc3876399a55195015f9751664331'
RAG_V3_AUDIT_ARCHIVE = Path(__file__).with_name('history') / 'application-1.20.3-rag-v3.zip'
RAG_V3_AUDIT_ARCHIVE_SHA256 = '3ae5c1cafbd7e3d5a8900dbaa178de49785ca59ca771ba61a35f6b97700df140'
IDENTITIES.add((RAG_V3_AUDIT_ENGINE, V7_CORPUS))
PROCESS_GUARD_LEGACY_ENGINE = 'a7158c8d19422916c201308b35b25084fd162c4ee2a34d01052eb89fb1a1ee45'
PROCESS_GUARD_LEGACY_ARCHIVE = Path(__file__).with_name('history') / 'application-1.20.3-before-process-guard.zip'
PROCESS_GUARD_LEGACY_ARCHIVE_SHA256 = '9ee3e3eb558551ddeaf1ea285a8538c953a294929145b14f4b2da4ce11ad737f'
IDENTITIES.add((PROCESS_GUARD_LEGACY_ENGINE, V7_CORPUS))

RUNNER = '''
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
if (Path(sys.argv[1])/'snowballstemmer').is_dir():
    # Its initializer opportunistically imports an external C accelerator.
    # Historical v2 always uses the archived pure-Python Turkish class.
    sys.modules['Stemmer']=None
request = json.load(sys.stdin)
try:
    if request['action'] in ('validate', 'validate_many'):
        from procurement_desktop.validation import validate_snapshot
        from procurement_desktop.store import validate_saved_result
        from procurement_legal.corpus import Corpus
        corpus = Corpus()
        snapshots = request['value'] if request['action'] == 'validate_many' else [request['value']]
        for snapshot in snapshots:
            validate_snapshot(snapshot, corpus)
            validate_saved_result(snapshot['result'])
        result = None
    elif request['action'] == 'report':
        from procurement_desktop.report import printable
        result = printable(request['value'])
    elif request['action'] in ('research_grounding', 'research_llm', 'research_evaluation', 'research_study'):
        from pathlib import Path
        root = Path(request['value']['root']).resolve()
        sys.path.append(str(root))
        if request['action'] == 'research_grounding':
            import procurement_grounding
            procurement_grounding.__path__.append(str(root / 'procurement_grounding'))
            from procurement_grounding.study import verify
            result = verify(root / 'docs/benchmarks/procurement_grounding_v1')
        elif request['action'] == 'research_llm':
            from procurement_llm_study.pipeline import verify
            result = verify(root / 'docs/benchmarks/procurement_llm_v1')
        elif request['action'] == 'research_evaluation':
            from procurement_legal import evaluation
            evaluation.CASES = root / 'procurement_legal/evaluation_cases'
            result = evaluation.verified_report(root / 'docs/benchmarks/procurement_legal_v4_scenarios.json')
            result = {k: result[k] for k in ('version', 'cases', 'code_sha256', 'registry_sha256')}
        else:
            from procurement_legal import study
            study.ROOT = root
            study.DIRECTORY = root / 'docs/benchmarks/procurement_study_v1'
            result = study.summary()
    else:
        raise ValueError('unsupported_action')
    print(json.dumps({'ok': True, 'result': result}, ensure_ascii=True, allow_nan=False))
except Exception as exc:
    print(json.dumps({'ok': False, 'error': type(exc).__name__}))
'''


def _identity(result):
    if type(result) is not dict or type(result.get('source_verification')) is not dict:
        return None
    values = result.get('engine_sha256'), result['source_verification'].get('registry_sha256')
    if any(type(value) is not str for value in values):
        return None
    return values


def is_historical(result):
    from procurement_legal.analysis_identity import engine_fingerprint
    from procurement_legal.corpus import TRUSTED_REGISTRY_SHA256
    identity = _identity(result)
    return identity in IDENTITIES and identity != (engine_fingerprint(), TRUSTED_REGISTRY_SHA256)


def run_historical(action, value):
    if type(value) is not dict:
        raise ValueError('unsupported_historical_identity')
    snapshot = value if action == 'validate' else value.get('snapshot')
    result = snapshot.get('result') if type(snapshot) is dict else None
    if _identity(result) not in IDENTITIES:
        raise ValueError('unsupported_historical_identity')
    return _execute(action, value)


def verify_grounding_history(root):
    return verify_research_history('grounding', root)


def validate_historical_batch(snapshots):
    if not snapshots:
        return
    groups = {}
    for snapshot in snapshots:
        result = snapshot.get('result') if type(snapshot) is dict else None
        identity = _identity(result)
        if identity not in IDENTITIES:
            raise ValueError('unsupported_historical_identity')
        groups.setdefault(identity, []).append(snapshot)
    for group in groups.values():
        _execute('validate_many', group)


def verify_research_history(kind, root):
    if kind not in ('grounding', 'llm', 'evaluation', 'study'):
        raise ValueError('unsupported_historical_research')
    return _execute('research_' + kind, {'root': str(Path(root).resolve())})


def _execute(action, value):
    if action.startswith('research_'):
        identity = (LEGACY_ENGINE, LEGACY_CORPUS)
    elif action == 'validate_many':
        identity = _identity(value[0]['result'])
        if any(_identity(s['result']) != identity for s in value):
            raise ValueError('historical_batch_identity')
    else:
        snapshot = value if action == 'validate' else value['snapshot']
        identity = _identity(snapshot['result'])
    raw = verified_archive() if identity == (LEGACY_ENGINE, LEGACY_CORPUS) else verified_archive(identity)
    with TemporaryDirectory(prefix='procurement-history-') as temporary:
        root = Path(temporary).resolve()
        with ZipFile(BytesIO(raw)) as archive:
            members = archive.infolist()
            if len({m.filename for m in members}) != len(members) or sum(m.file_size for m in members) > 32 * 1024 * 1024:
                raise ValueError('historical_archive_shape')
            if any(not (root / m.filename).resolve().is_relative_to(root) for m in members):
                raise ValueError('historical_archive_path')
            archive.extractall(root)
        try:
            response = subprocess.run([sys.executable, '-I', '-c', RUNNER, str(root)],
                                      input=json.dumps({'action': action, 'value': value}, ensure_ascii=True, allow_nan=False),
                                      capture_output=True, encoding='ascii', cwd=root, timeout=45,
                                      creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            decoded = json.loads(response.stdout)
        except (subprocess.TimeoutExpired, UnicodeError, ValueError) as exc:
            raise ValueError('historical_verifier_unavailable') from exc
        if response.returncode or decoded.get('ok') is not True:
            raise ValueError('historical_snapshot_invalid')
        return decoded['result']


def verified_archive(identity=None):
    if identity is None or identity == (LEGACY_ENGINE, LEGACY_CORPUS):
        path, checksum = ARCHIVE, ARCHIVE_SHA256
    elif identity == (V5_ENGINE, V5_CORPUS):
        path, checksum = V5_ARCHIVE, V5_ARCHIVE_SHA256
    elif identity == (V6_ENGINE, V6_CORPUS):
        path, checksum = V6_ARCHIVE, V6_ARCHIVE_SHA256
    elif identity == (V6_PATCH_ENGINE, V6_CORPUS):
        path, checksum = V6_PATCH_ARCHIVE, V6_PATCH_ARCHIVE_SHA256
    elif identity == (BUDGET_V1_ENGINE, V6_CORPUS):
        path, checksum = BUDGET_V1_ARCHIVE, BUDGET_V1_ARCHIVE_SHA256
    elif identity == (INTAKE_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = INTAKE_LEGACY_ARCHIVE, INTAKE_LEGACY_ARCHIVE_SHA256
    elif identity == (LINKAGE_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = LINKAGE_LEGACY_ARCHIVE, LINKAGE_LEGACY_ARCHIVE_SHA256
    elif identity == (SCOPE_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = SCOPE_LEGACY_ARCHIVE, SCOPE_LEGACY_ARCHIVE_SHA256
    elif identity == (DRAFT_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = DRAFT_LEGACY_ARCHIVE, DRAFT_LEGACY_ARCHIVE_SHA256
    elif identity == (PROVISION_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = PROVISION_LEGACY_ARCHIVE, PROVISION_LEGACY_ARCHIVE_SHA256
    elif identity == (PROVISION_V2_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = PROVISION_V2_LEGACY_ARCHIVE, PROVISION_V2_LEGACY_ARCHIVE_SHA256
    elif identity == (RUNTIME_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = RUNTIME_LEGACY_ARCHIVE, RUNTIME_LEGACY_ARCHIVE_SHA256
    elif identity == (GEMMA_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = GEMMA_LEGACY_ARCHIVE, GEMMA_LEGACY_ARCHIVE_SHA256
    elif identity == (CONDITION_INTAKE_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = CONDITION_INTAKE_LEGACY_ARCHIVE, CONDITION_INTAKE_LEGACY_ARCHIVE_SHA256
    elif identity == (COMMITTEE_LEGACY_ENGINE, V6_CORPUS):
        path, checksum = COMMITTEE_LEGACY_ARCHIVE, COMMITTEE_LEGACY_ARCHIVE_SHA256
    elif identity == (COMMITTEE_V1_LEGACY_ENGINE, V7_CORPUS):
        path, checksum = COMMITTEE_V1_LEGACY_ARCHIVE, COMMITTEE_V1_LEGACY_ARCHIVE_SHA256
    elif identity == (RAG_PROCESS_V119_ENGINE, V7_CORPUS):
        path, checksum = RAG_PROCESS_V119_ARCHIVE, RAG_PROCESS_V119_ARCHIVE_SHA256
    elif identity == (RAG_V1201_ENGINE, V7_CORPUS):
        path, checksum = RAG_V1201_ARCHIVE, RAG_V1201_ARCHIVE_SHA256
    elif identity == (RAG_V3_AUDIT_ENGINE, V7_CORPUS):
        path, checksum = RAG_V3_AUDIT_ARCHIVE, RAG_V3_AUDIT_ARCHIVE_SHA256
    elif identity == (PROCESS_GUARD_LEGACY_ENGINE, V7_CORPUS):
        path, checksum = PROCESS_GUARD_LEGACY_ARCHIVE, PROCESS_GUARD_LEGACY_ARCHIVE_SHA256
    else:
        raise ValueError('unsupported_historical_identity')
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError('historical_archive_unavailable') from exc
    if sha256(raw).hexdigest() != checksum:
        raise ValueError('historical_archive_integrity')
    return raw
