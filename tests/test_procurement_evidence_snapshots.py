"""Historical bytes stay verifiable as working source documents evolve."""
from hashlib import sha256
import json
from pathlib import Path
import pytest
from research_tools.procurement_evidence import capture_index, verify_index


def setup(root, sources=True):
    phase=root/'output/review';phase.mkdir(parents=True)
    artifact=phase/'result.json';artifact.write_bytes(b'{"result":"original"}')
    files=[artifact]
    if sources:
        source=root/'docs/requirements.md';source.parent.mkdir();source.write_bytes(b'original requirement\r\n');files.append(source)
    rows=[{'path':p.relative_to(root).as_posix(),'sha256':sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in files]
    (phase/'evidence-index.json').write_text(json.dumps({'files':rows}),encoding='utf-8')
    return phase,rows


def test_working_document_can_evolve_without_rewriting_historical_index(tmp_path):
    phase,_=setup(tmp_path);index=(phase/'evidence-index.json').read_bytes()
    assert capture_index(tmp_path,phase)['source_snapshots']==1
    (tmp_path/'docs/requirements.md').write_bytes(b'new requirements')
    value=verify_index(tmp_path,phase)
    assert value['passed'] and value['working_source_drift']==['docs/requirements.md']
    assert (phase/'source-snapshots/docs/requirements.md').read_bytes()==b'original requirement\r\n'
    assert (phase/'evidence-index.json').read_bytes()==index
    assert value['source_authentication_claimed'] is False


def test_exact_recovery_preserves_current_source_and_survives_recovery_file_removal(tmp_path):
    phase,_=setup(tmp_path);current=tmp_path/'docs/requirements.md';old=current.read_bytes();current.write_bytes(b'new')
    recovery=tmp_path/'recovered.md';recovery.write_bytes(old)
    result=capture_index(tmp_path,phase,{'docs/requirements.md':'recovered.md'})
    assert result['passed'] and current.read_bytes()==b'new'
    manifest=json.loads((phase/'source-snapshots.json').read_text())
    assert manifest['snapshots'][0]['origin']=='recovery_verified_against_original_index'
    recovery.unlink()
    assert verify_index(tmp_path,phase)['passed']


def test_wrong_recovery_cannot_change_expected_hash_or_create_snapshots(tmp_path):
    phase,_=setup(tmp_path);(tmp_path/'docs/requirements.md').write_bytes(b'new');(tmp_path/'wrong.md').write_bytes(b'not original')
    original=(phase/'evidence-index.json').read_bytes()
    with pytest.raises(ValueError,match='recovery_hash_mismatch'):capture_index(tmp_path,phase,{'docs/requirements.md':'wrong.md'})
    assert not (phase/'source-snapshots').exists() and not (phase/'source-snapshots.json').exists()
    assert (phase/'evidence-index.json').read_bytes()==original


def test_owned_result_tampering_is_not_resolved_from_an_alternate_file(tmp_path):
    phase,_=setup(tmp_path);p=phase/'result.json';(tmp_path/'old.json').write_bytes(p.read_bytes());p.write_bytes(b'changed')
    with pytest.raises(ValueError,match='indexed_bytes_unavailable'):
        capture_index(tmp_path,phase,{'output/review/result.json':'old.json'})
    assert not (phase/'source-snapshots.json').exists()


def test_snapshot_tampering_fails_even_when_current_working_source_still_matches(tmp_path):
    phase,_=setup(tmp_path);capture_index(tmp_path,phase)
    (phase/'source-snapshots/docs/requirements.md').write_bytes(b'changed')
    with pytest.raises(ValueError,match='snapshot_integrity_failed'):verify_index(tmp_path,phase)
    with pytest.raises(ValueError,match='snapshot_integrity_failed'):capture_index(tmp_path,phase)


def test_published_index_is_not_silently_rebased(tmp_path):
    phase,_=setup(tmp_path);capture_index(tmp_path,phase)
    p=phase/'evidence-index.json';p.write_bytes(p.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='snapshot_manifest_mismatch'):capture_index(tmp_path,phase)


def test_owned_output_change_fails_after_capture(tmp_path):
    phase,_=setup(tmp_path);capture_index(tmp_path,phase);(phase/'result.json').write_bytes(b'new')
    with pytest.raises(ValueError,match='artifact_integrity_failed'):verify_index(tmp_path,phase)


def test_capture_is_idempotent_after_current_source_changes(tmp_path):
    phase,_=setup(tmp_path);capture_index(tmp_path,phase);p=phase/'source-snapshots.json';original=p.read_bytes()
    (tmp_path/'docs/requirements.md').write_bytes(b'new')
    assert capture_index(tmp_path,phase)['working_source_drift']==['docs/requirements.md']
    assert p.read_bytes()==original


def test_output_only_index_stays_verifiable_without_copying_artifacts(tmp_path):
    phase,_=setup(tmp_path,False);v=capture_index(tmp_path,phase)
    assert v['source_snapshots']==0 and v['indexed_files']==1
    assert not (phase/'source-snapshots').exists()


@pytest.mark.parametrize('change',['duplicate','negative_size','boolean_size','bad_hash','outside_path','absolute_path'])
def test_invalid_index_cannot_create_a_manifest(tmp_path,change):
    phase,rows=setup(tmp_path)
    if change=='duplicate':rows.append(rows[0])
    elif change=='negative_size':rows[0]['bytes']=-1
    elif change=='boolean_size':rows[0]['bytes']=True
    elif change=='bad_hash':rows[0]['sha256']='not-a-hash'
    elif change=='outside_path':rows[0]['path']='../outside'
    else:rows[0]['path']=str((phase/'result.json').resolve())
    (phase/'evidence-index.json').write_text(json.dumps({'files':rows}),encoding='utf-8')
    with pytest.raises(ValueError):capture_index(tmp_path,phase)
    assert not (phase/'source-snapshots.json').exists()


@pytest.mark.parametrize('change',['missing','wrong_hash','outside_phase','outside_workspace','duplicate'])
def test_snapshot_manifest_cannot_hide_missing_or_redirected_evidence(tmp_path,change):
    phase,_=setup(tmp_path);capture_index(tmp_path,phase);p=phase/'source-snapshots.json';m=json.loads(p.read_text())
    if change=='missing':m['snapshots']=[]
    elif change=='wrong_hash':m['snapshots'][0]['sha256']='0'*64
    elif change=='outside_phase':m['snapshots'][0]['snapshot_path']='docs/requirements.md'
    elif change=='outside_workspace':m['snapshots'][0]['snapshot_path']='../elsewhere'
    else:m['snapshots'].append(m['snapshots'][0])
    p.write_text(json.dumps(m),encoding='utf-8')
    with pytest.raises(ValueError):verify_index(tmp_path,phase)
