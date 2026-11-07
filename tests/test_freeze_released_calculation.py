"""Archive provenance and actual vendored replay, including future-host controls."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile, ZIP_DEFLATED

import pytest
from research_tools import freeze_released_calculation as tool

ROOT=Path(__file__).resolve().parents[1]
ENGINE='aeb257964b9801d67ec1f3941b67f85cab4d297c9c5386034bb24943c9ec26f6'
NORMALIZER='28f6ac97152f46318a67dc4bc79fcce52289974d14d90b1d67fa602c668caa00'
ARCHIVE=ROOT/'procurement_desktop/history/application-1.20.1.zip'
ARCHIVE_SHA='cc6c7ea4531aaf1b03edfac604d8ef021dce56f632b064fbb856437a1ead0921'


@pytest.fixture
def released(tmp_path,monkeypatch):
    monkeypatch.setattr(tool,'ROOT',tmp_path)
    release=tmp_path/'output/local-build/releases/sample';release.mkdir(parents=True)
    files={'procurement_desktop/__init__.py':b"VERSION = '1.19.0'\n",'procurement_legal/calculation.py':b'value = 1\n'}
    for name,raw in files.items():
        path=release/name;path.parent.mkdir(exist_ok=True);path.write_bytes(raw)
    manifest={k:sha256(v).hexdigest() for k,v in files.items()}
    (release/'manifest.json').write_text(json.dumps({'files':manifest}),encoding='utf8')
    monkeypatch.setattr(tool.subprocess,'run',lambda *a,**k:SimpleNamespace(stdout=json.dumps({'engine':'a'*64,'version':'1.19.0'})))
    return release,tmp_path/'output/test.zip',manifest


def save_manifest(release,manifest):
    (release/'manifest.json').write_text(json.dumps({'files':manifest}),encoding='utf8')


def test_default_is_deterministic_and_does_not_implicitly_add_a_dependency(released):
    release,destination,manifest=released
    ignored=release/'runtime/Lib/site-packages/snowballstemmer/__init__.py';ignored.parent.mkdir(parents=True);ignored.write_bytes(b'host = False\n')
    manifest[ignored.relative_to(release).as_posix()]=sha256(ignored.read_bytes()).hexdigest();save_manifest(release,manifest)
    result=tool.freeze(release,destination,'a'*64,date(2026,11,7))
    assert result['source_version']=='1.19.0' and 'normalizer' not in result
    with ZipFile(destination) as z:assert sorted(z.namelist())==sorted(k for k in manifest if k.startswith('procurement_'))
    assert tool.freeze(release,destination,'a'*64,date(2026,11,7),True)['archive_sha256']==result['archive_sha256']
    with pytest.raises(FileExistsError):tool.freeze(release,destination,'a'*64,date(2026,11,7))


@pytest.mark.parametrize('name',['.','/outside.py','procurement_legal/../outside.py','procurement_legal//x.py','procurement_legal\\x.py','C:/outside.py'])
def test_noncanonical_manifest_paths_fail_before_writing(released,name):
    release,destination,manifest=released;manifest[name]='a'*64;save_manifest(release,manifest)
    with pytest.raises(ValueError,match='member_path'):tool.freeze(release,destination,'a'*64,date(2026,11,7))
    assert not destination.exists()


def test_casefold_collision_cannot_overwrite_an_archive_member(released):
    release,destination,manifest=released
    original='procurement_legal/calculation.py';manifest['procurement_legal/CALCULATION.py']=manifest[original];save_manifest(release,manifest)
    with pytest.raises(ValueError,match='name_collision'):tool.freeze(release,destination,'a'*64,date(2026,11,7))


def test_size_limit_is_checked_before_loading_the_payload(released):
    release,destination,manifest=released;large=release/'procurement_legal/large.py'
    with large.open('wb') as stream:stream.truncate(tool.MAX_BYTES+1)
    manifest['procurement_legal/large.py']='a'*64;save_manifest(release,manifest)
    with pytest.raises(ValueError,match='archive_size'):tool.freeze(release,destination,'a'*64,date(2026,11,7))
    assert not destination.exists()


def test_destination_cannot_be_in_the_source_release(released):
    release,_,_=released
    with pytest.raises(ValueError,match='inside_release'):tool.freeze(release,release/'new.zip','a'*64,date(2026,11,7))


def test_opt_in_requires_the_dependency_and_an_explicit_identity(released):
    release,destination,_=released
    with pytest.raises(ValueError,match='expected_normalizer_required'):
        tool.freeze(release,destination,'a'*64,date(2026,11,7),include_turkish_search=True)
    with pytest.raises(ValueError,match='normalizer_incomplete'):
        tool.freeze(release,destination,'a'*64,date(2026,11,7),include_turkish_search=True,expected_normalizer=NORMALIZER)
    assert not destination.exists()


@pytest.fixture(scope='module')
def archive_bytes():
    raw=ARCHIVE.read_bytes();assert sha256(raw).hexdigest()==ARCHIVE_SHA
    return raw


def test_actual_archive_loads_its_own_code_and_metadata_ahead_of_future_host(archive_bytes):
    result=tool.verify_archived_normalizer(archive_bytes,NORMALIZER,ENGINE)
    assert result['normalizer_module']=='snowballstemmer/turkish_stemmer.py'
    assert result['version']=='3.1.1' and result['future_host_version']=='9.9.9'
    assert result['host_accelerator_disabled']
    assert result['rag_policy_sha256']=='51000c4d28ed39b84f089ed8b53196a3d2e27db5b60710eb98adb41bcc984982'
    assert result['model_calls']==0


@pytest.mark.parametrize('mutation',['version','native_wheel','license','identity'])
def test_normalizer_metadata_and_license_must_match_the_frozen_distribution(archive_bytes,mutation):
    with ZipFile(BytesIO(archive_bytes)) as source:files={n:source.read(n) for n in source.namelist()}
    dist='snowballstemmer-3.1.1.dist-info/'
    if mutation=='version':files[dist+'METADATA']=files[dist+'METADATA'].replace(b'Version: 3.1.1',b'Version: 3.2.0')
    if mutation=='native_wheel':files[dist+'WHEEL']=files[dist+'WHEEL'].replace(b'Root-Is-Purelib: true',b'Root-Is-Purelib: false')
    if mutation=='license':del files[dist+'licenses/COPYING']
    expected='a'*64 if mutation=='identity' else NORMALIZER
    with pytest.raises(ValueError,match='released_normalizer'):
        tool.normalizer_description(files,expected)


@pytest.mark.parametrize('mutation',['package_missing','metadata_missing','module_changed'])
def test_host_fallback_or_resigned_changed_library_cannot_pass_the_probe(archive_bytes,mutation):
    output=BytesIO()
    with ZipFile(BytesIO(archive_bytes)) as before,ZipFile(output,'w',ZIP_DEFLATED) as after:
        for entry in before.infolist():
            name=entry.filename
            if mutation=='package_missing' and name.startswith('snowballstemmer/'):continue
            if mutation=='metadata_missing' and name.startswith('snowballstemmer-3.1.1.dist-info/'):continue
            raw=before.read(name)
            if mutation=='module_changed' and name=='snowballstemmer/turkish_stemmer.py':raw+=b'\n'
            after.writestr(entry,raw)
    with pytest.raises(ValueError,match='normalizer_probe_failed'):
        tool.verify_archived_normalizer(output.getvalue(),NORMALIZER,ENGINE)


def test_real_seven_draft_snapshot_roundtrip_survives_incompatible_host():
    from research_tools.verify_released_rag_v2_history import verify
    result=verify(ROOT/'docs/benchmarks/procurement_rag_v2_acceptance_v1/full-flow/saved-case.json')
    assert result['passed'] and result['frozen_snapshot_unchanged'] and result['backup_restored_unchanged']
    assert result['coverage']['drafted']==7 and result['fresh_review_does_not_copy_drafts']
    assert result['host_version_is_simulated'] and result['new_model_calls']==0


def test_unknown_archive_is_rejected_before_loading_even_a_fixture(tmp_path,monkeypatch):
    from research_tools import verify_released_rag_v2_history as replay
    damaged=tmp_path/'damaged.zip';damaged.write_bytes(b'not a registered archive')
    monkeypatch.setattr(replay,'ARCHIVE',damaged)
    with pytest.raises(ValueError,match='unrecognized_released'):
        replay.verify(tmp_path/'missing-fixture.json')


def test_registered_history_routes_after_a_future_engine_change_without_host_normalizer(tmp_path,monkeypatch):
    from html import unescape
    from procurement_desktop import history
    from procurement_desktop.validation import validate_snapshot
    from procurement_desktop.report import printable
    from procurement_legal import analysis_identity
    from procurement_rag import retrieval_v2
    case=json.loads((ROOT/'docs/benchmarks/procurement_rag_v2_acceptance_v1/full-flow/saved-case.json').read_text(encoding='utf8'))
    monkeypatch.setattr(analysis_identity,'engine_fingerprint',lambda:'f'*64)
    monkeypatch.setattr(retrieval_v2,'TurkishStemmer',None)
    future=tmp_path/'future-optional';future.mkdir()
    (future/'Stemmer.py').write_text("raise RuntimeError('host_accelerator_must_not_load')\n",encoding='utf8')
    real_run=history.subprocess.run
    def run_with_future_accelerator(arguments,**kwargs):
        arguments=list(arguments);code=arguments.index('-c')+1
        arguments[code]='import sys;sys.path.insert(0,'+repr(str(future))+')\n'+arguments[code]
        return real_run(arguments,**kwargs)
    monkeypatch.setattr(history.subprocess,'run',run_with_future_accelerator)
    assert history.is_historical(case['snapshot']['result'])
    assert validate_snapshot(case['snapshot'])==case['snapshot']
    html,_=printable(case)
    assert '7 / 7 bulguda' in html
    for attempt in case['snapshot']['result']['rag_rationales']['attempts']:
        assert attempt['output']['case_summary'] in unescape(html)


def test_registered_v1201_archive_tampering_fails_before_replay(tmp_path,monkeypatch):
    from procurement_desktop import history
    damaged=tmp_path/'changed.zip';damaged.write_bytes(ARCHIVE.read_bytes()+b' ')
    monkeypatch.setattr(history,'RAG_V1201_ARCHIVE',damaged)
    with pytest.raises(ValueError,match='archive_integrity'):
        history.verified_archive((ENGINE,history.V7_CORPUS))


def test_registered_engine_cannot_borrow_its_archive_for_another_corpus():
    from copy import deepcopy
    from procurement_desktop import history
    case=json.loads((ROOT/'docs/benchmarks/procurement_rag_v2_acceptance_v1/full-flow/saved-case.json').read_text(encoding='utf8'))
    snapshot=deepcopy(case['snapshot']);snapshot['result']['source_verification']['registry_sha256']='0'*64
    with pytest.raises(ValueError,match='unsupported_historical_identity'):
        history.run_historical('validate',snapshot)
