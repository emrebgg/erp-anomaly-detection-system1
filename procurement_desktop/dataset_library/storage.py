"""Authenticated, durable local cache for completed dataset-library runs."""
import gzip
from datetime import datetime, timezone
from hashlib import sha256
import hmac
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile
from uuid import UUID
import zlib

from . import registry

ENVELOPE_FIELDS = frozenset(('version', 'payload', 'payload_sha256', 'hmac_sha256'))
MAX_COMPRESSED_BYTES = 128 * 1024 * 1024
MAX_DECOMPRESSED_BYTES = 256 * 1024 * 1024
KEY_BYTES = 32
KEY_NAME = '.key'
SNAPSHOT_NAME = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.json\.gz')
HEX_DIGEST = re.compile(r'[0-9a-f]{64}')


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate key')
        value[key] = item
    return value


def _reject_constant(_value):
    raise ValueError('non-finite number')


class Cache:
    def __init__(self, folder):
        try:
            self.folder = Path(folder).expanduser().resolve()
        except (OSError, RuntimeError):
            raise ValueError('cache folder invalid') from None

    def write(self, payload: dict) -> None:
        try:
            self._write(payload)
        except ValueError:
            raise
        except Exception:
            raise ValueError('cache write failed') from None

    def read(self, identity: str | None = None) -> dict | None:
        try:
            return self._read(identity)
        except ValueError:
            raise
        except Exception:
            raise ValueError('cache read failed') from None

    def _write(self, payload):
        identity = self._identity(payload)
        payload_sha256 = self._digest(payload)
        self._ensure_folder()
        key = self._key(create=True)
        packed = self._envelope(payload, payload_sha256, key)

        target = self.folder / f'{identity}.json.gz'
        self._target(target)
        descriptor, temporary = tempfile.mkstemp(dir=str(self.folder), prefix=f'.{identity}.', suffix='.tmp')
        try:
            stream = os.fdopen(descriptor, 'wb')
            descriptor = -1
            with stream:
                stream.write(packed)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            temporary = None
            self._sync_folder()
        finally:
            if descriptor != -1:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass

    def _read(self, identity):
        if identity is None:
            snapshot = self._latest()
        else:
            if SNAPSHOT_NAME.fullmatch(f'{identity}.json.gz') is None:
                raise ValueError('cache snapshot identity invalid')
            if not self._folder_exists():
                return None
            snapshot = self.folder / f'{identity}.json.gz'
            try:
                snapshot.lstat()
            except FileNotFoundError:
                return None
        if snapshot is None:
            return None
        key = self._key(create=False)
        path, info = self._regular(snapshot, 'cache snapshot invalid')
        if info.st_size > MAX_COMPRESSED_BYTES:
            raise ValueError('cache snapshot too large')
        try:
            with path.open('rb') as stream:
                packed = stream.read(MAX_COMPRESSED_BYTES + 1)
        except OSError:
            raise ValueError('cache read failed') from None
        if len(packed) > MAX_COMPRESSED_BYTES:
            raise ValueError('cache snapshot too large')
        payload=self._decode(packed,key)
        if snapshot.name!=self._identity(payload)+'.json.gz':
            raise ValueError('cache snapshot identity mismatch')
        return payload

    @staticmethod
    def _identity(payload):
        if type(payload) is not dict:
            raise ValueError('cache payload invalid')
        job = payload.get('job')
        if type(job) is not dict:
            raise ValueError('cache payload invalid')
        run_id = job.get('run_id')
        if not isinstance(run_id, str):
            raise ValueError('cache payload invalid')
        try:
            identity = str(UUID(run_id))
        except (AttributeError, TypeError, ValueError):
            raise ValueError('cache payload invalid') from None
        return identity

    @staticmethod
    def _digest(payload):
        try:
            return registry.digest(payload)
        except (TypeError, ValueError, RecursionError, UnicodeError):
            raise ValueError('cache payload invalid') from None

    @staticmethod
    def _envelope(payload, payload_sha256, key):
        signature = hmac.new(key, payload_sha256.encode('ascii'), sha256).hexdigest()
        envelope = {'version': 1, 'payload': payload,
                    'payload_sha256': payload_sha256, 'hmac_sha256': signature}
        try:
            raw = json.dumps(envelope, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                             allow_nan=False).encode('utf-8')
        except (TypeError, ValueError, RecursionError, UnicodeError):
            raise ValueError('cache payload invalid') from None
        if len(raw) > MAX_DECOMPRESSED_BYTES:
            raise ValueError('cache snapshot too large')
        try:
            packed = gzip.compress(raw, mtime=0)
        except (OSError, ValueError):
            raise ValueError('cache payload invalid') from None
        if len(packed) > MAX_COMPRESSED_BYTES:
            raise ValueError('cache snapshot too large')
        return packed

    def _decode(self, packed, key):
        if len(packed) > MAX_COMPRESSED_BYTES:
            raise ValueError('cache snapshot too large')
        try:
            with gzip.GzipFile(fileobj=BytesIO(packed), mode='rb') as stream:
                raw = stream.read(MAX_DECOMPRESSED_BYTES + 1)
        except (OSError, EOFError, ValueError, TypeError, zlib.error):
            raise ValueError('cache snapshot invalid') from None
        if len(raw) > MAX_DECOMPRESSED_BYTES:
            raise ValueError('cache snapshot too large')
        try:
            text = raw.decode('utf-8')
            envelope = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
        except (ValueError, TypeError, UnicodeError, RecursionError):
            raise ValueError('cache snapshot invalid') from None
        return self._verify(envelope, key)

    @staticmethod
    def _verify(envelope, key):
        if type(envelope) is not dict or set(envelope) != ENVELOPE_FIELDS:
            raise ValueError('cache snapshot invalid')
        if type(envelope['version']) is not int or envelope['version'] != 1:
            raise ValueError('cache snapshot invalid')
        payload = envelope['payload']
        if type(payload) is not dict:
            raise ValueError('cache snapshot invalid')
        payload_sha256 = envelope['payload_sha256']
        signature = envelope['hmac_sha256']
        if (type(payload_sha256) is not str or HEX_DIGEST.fullmatch(payload_sha256) is None
                or type(signature) is not str or HEX_DIGEST.fullmatch(signature) is None):
            raise ValueError('cache snapshot invalid')
        try:
            actual = registry.digest(payload)
        except (TypeError, ValueError, RecursionError, UnicodeError):
            raise ValueError('cache snapshot invalid') from None
        if not hmac.compare_digest(actual, payload_sha256):
            raise ValueError('cache snapshot invalid')
        expected = hmac.new(key, actual.encode('ascii'), sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError('cache snapshot invalid')
        return payload

    def _ensure_folder(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise ValueError('cache folder invalid') from None
        self._folder_exists()

    def _folder_exists(self):
        try:
            info = self.folder.stat()
        except FileNotFoundError:
            return False
        except OSError:
            raise ValueError('cache folder invalid') from None
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('cache folder invalid')
        if self.folder.resolve(strict=True)!=self.folder:
            raise ValueError('cache folder invalid')
        return True

    def _snapshots(self):
        if not self._folder_exists():
            return []
        try:
            candidates = []
            with os.scandir(self.folder) as entries:
                for entry in entries:
                    if SNAPSHOT_NAME.fullmatch(entry.name) is None:
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    except OSError:
                        raise ValueError('cache read failed') from None
                    candidates.append((entry.name, info))
        except FileNotFoundError:
            return []
        except OSError:
            raise ValueError('cache read failed') from None
        return candidates

    def _latest(self):
        candidates = self._snapshots()
        if not candidates:
            return None
        name, _ = max(candidates, key=lambda item: (item[1].st_mtime_ns, item[0]))
        return self.folder / name

    def history(self, offset, limit):
        # List file metadata only. Read and verify the signed payload on open.
        rows = [(name, info) for name, info in self._snapshots() if stat.S_ISREG(info.st_mode)]
        rows.sort(key=lambda item: (item[1].st_mtime_ns, item[0]), reverse=True)
        return {'total': len(rows), 'offset': offset, 'runs': [
            {'run_id': name.removesuffix('.json.gz'),
             'saved_at': datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()}
            for name, info in rows[offset:offset + limit]
        ]}

    def _key(self, create):
        path = self.folder / KEY_NAME
        try:
            path.lstat()
        except FileNotFoundError:
            if not create:
                raise ValueError('cache key invalid') from None
            if self._latest() is not None:
                raise ValueError('cache key invalid')
            return self._create_key(path)
        except OSError:
            raise ValueError('cache key invalid') from None
        return self._read_key(path)

    def _create_key(self, path):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
        try:
            descriptor = os.open(path, flags, 0o600)
        except FileExistsError:
            return self._read_key(path)
        except OSError:
            raise ValueError('cache key invalid') from None
        value = secrets.token_bytes(KEY_BYTES)
        try:
            stream = os.fdopen(descriptor, 'wb')
            descriptor = -1
            with stream:
                stream.write(value)
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            try:
                os.unlink(path)
            except OSError:
                pass
            raise ValueError('cache key invalid') from None
        finally:
            if descriptor != -1:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
        self._sync_folder()
        return value

    def _read_key(self, path):
        path, info = self._regular(path, 'cache key invalid')
        if info.st_size != KEY_BYTES:
            raise ValueError('cache key invalid')
        try:
            with path.open('rb') as stream:
                value = stream.read(KEY_BYTES + 1)
        except OSError:
            raise ValueError('cache key invalid') from None
        if len(value) != KEY_BYTES:
            raise ValueError('cache key invalid')
        return value

    def _regular(self, path, message):
        try:
            info = path.lstat()
        except (FileNotFoundError, NotADirectoryError, OSError):
            raise ValueError(message) from None
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(message)
        try:
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError):
            raise ValueError(message) from None
        if not self._inside(resolved):
            raise ValueError(message)
        try:
            final = resolved.lstat()
        except OSError:
            raise ValueError(message) from None
        if not stat.S_ISREG(final.st_mode):
            raise ValueError(message)
        return resolved, final

    def _target(self, path):
        try:
            info = path.lstat()
        except FileNotFoundError:
            if not self._inside(self.folder.resolve(strict=True)):
                raise ValueError('cache path invalid')
            return
        except (NotADirectoryError, OSError):
            raise ValueError('cache path invalid') from None
        if not stat.S_ISREG(info.st_mode) or not self._inside(path.resolve(strict=True)):
            raise ValueError('cache path invalid')

    def _inside(self, path):
        try:
            root = os.path.normcase(os.path.abspath(os.fspath(self.folder)))
            candidate = os.path.normcase(os.path.abspath(os.fspath(path)))
            return os.path.commonpath((root, candidate)) == root
        except (OSError, TypeError, ValueError):
            return False

    def _sync_folder(self):
        flags = os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0)
        try:
            descriptor = os.open(self.folder, flags)
        except OSError:
            return
        try:
            os.fsync(descriptor)
        except OSError:
            pass
        finally:
            try:
                os.close(descriptor)
            except OSError:
                pass
