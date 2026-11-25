"""One serving process per data folder, regardless of the selected port."""
from contextlib import contextmanager
import os
from pathlib import Path


@contextmanager
def single_instance(folder):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    # Keep the file after releasing the OS lock. Unlinking it allows two
    # processes to lock different inodes under the same filename.
    with (folder / '.instance.lock').open('a+b') as stream:
        if os.fstat(stream.fileno()).st_size == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError('Bu veri klasörünü kullanan uygulama zaten açık. Önce açık uygulamayı kapatın veya ayrı bir veri klasörü seçin.') from None
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
