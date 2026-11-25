import gzip
import json
import os
from uuid import uuid4

import pytest

from procurement_desktop.dataset_library import registry,storage


def payload(value='original'):
    return {'job':{'run_id':str(uuid4())},'value':value}


def test_empty_cache_does_not_create_a_key_and_completed_payload_round_trips(tmp_path):
    cache=storage.Cache(tmp_path/'saved')
    assert cache.read() is None and not (cache.folder/'.key').exists()
    original=payload();cache.write(original)
    assert cache.read()==original
    key=(cache.folder/'.key').read_bytes()
    assert len(key)==32
    raw=gzip.decompress(next(cache.folder.glob('*.json.gz')).read_bytes())
    assert key.hex().encode() not in raw


def test_changed_payload_with_recomputed_public_digest_is_not_authenticated(tmp_path):
    cache=storage.Cache(tmp_path);first=payload();second=payload('latest')
    cache.write(first);cache.write(second)
    first_path=tmp_path/(first['job']['run_id']+'.json.gz');latest=tmp_path/(second['job']['run_id']+'.json.gz')
    os.utime(first_path,ns=(1000000000,1000000000));os.utime(latest,ns=(2000000000,2000000000))
    envelope=json.loads(gzip.decompress(latest.read_bytes()))
    envelope['payload']['value']='forged';envelope['payload_sha256']=registry.digest(envelope['payload'])
    latest.write_bytes(gzip.compress(json.dumps(envelope).encode()))
    with pytest.raises(ValueError):cache.read()
    assert cache.read(first['job']['run_id']) == first
    assert first_path.exists() and latest.exists()  # No fallback or deletion.


def test_history_paginates_file_metadata_and_ignores_non_snapshots(tmp_path, monkeypatch):
    cache = storage.Cache(tmp_path)
    older, newer = payload('older'), payload('newer')
    for value, tick in ((older, 1), (newer, 2)):
        cache.write(value)
        path = tmp_path / (value['job']['run_id'] + '.json.gz')
        os.utime(path, ns=(tick * 10**9, tick * 10**9))
    (tmp_path / (str(uuid4()) + '.json.gz')).mkdir()
    (tmp_path / 'unrelated.json.gz').write_bytes(b'invalid')
    monkeypatch.setattr(cache, '_decode', lambda *args: pytest.fail('History must not read archive payloads'))
    assert cache.history(0, 1) == {
        'total': 2, 'offset': 0,
        'runs': [{'run_id': newer['job']['run_id'], 'saved_at': '1970-01-01T00:00:02+00:00'}],
    }
    assert cache.history(1, 1)['runs'][0]['run_id'] == older['job']['run_id']
    assert cache.history(2, 1)['runs'] == []


def test_missing_or_wrong_owner_key_cannot_reopen_the_snapshot(tmp_path):
    cache=storage.Cache(tmp_path);cache.write(payload());key=tmp_path/'.key'
    key.unlink()
    with pytest.raises(ValueError):cache.read()
    assert not key.exists()
    key.write_bytes(b'x'*32)
    with pytest.raises(ValueError):cache.read()


def test_snapshot_filename_cannot_reassign_a_signed_run(tmp_path):
    cache=storage.Cache(tmp_path);original=payload();cache.write(original)
    source=tmp_path/(original['job']['run_id']+'.json.gz')
    source.rename(tmp_path/(str(uuid4())+'.json.gz'))
    with pytest.raises(ValueError,match='identity'):cache.read()


@pytest.mark.parametrize('limit',['compressed','decompressed'])
def test_oversized_saved_content_is_refused_before_json_use(tmp_path,monkeypatch,limit):
    cache=storage.Cache(tmp_path);cache.write(payload('x'*1000))
    monkeypatch.setattr(storage,'MAX_COMPRESSED_BYTES' if limit=='compressed' else 'MAX_DECOMPRESSED_BYTES',16)
    with pytest.raises(ValueError,match='large'):cache.read()


def test_invalid_run_id_does_not_escape_the_cache_folder(tmp_path):
    cache=storage.Cache(tmp_path/'saved')
    with pytest.raises(ValueError):cache.write({'job':{'run_id':'../../elsewhere'}})
    with pytest.raises(ValueError):cache.read('../../elsewhere')
    assert cache.read(str(uuid4())) is None
    assert not list(tmp_path.rglob('*.json.gz'))


def test_release_rejects_private_cache_even_with_a_valid_manifest(tmp_path):
    from hashlib import sha256
    from zipfile import ZipFile
    from research_tools.verify_local_release import verify
    archive=tmp_path/'private.zip';secret=b'x'*32;relative='Dataset-Library/.key'
    with ZipFile(archive,'w') as z:
        z.writestr('Cerno/'+relative,secret)
        z.writestr('Cerno/manifest.json',json.dumps({'files':{relative:sha256(secret).hexdigest()}}))
    with pytest.raises(ValueError,match='user record'):verify(archive,tmp_path/'extracted')
    assert not (tmp_path/'extracted').exists()
