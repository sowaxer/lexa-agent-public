"""Escritura atómica (tmp único + replace), lock entre procesos y backup .bak.
bloqueo()/escribir_unico() son copia IDÉNTICA de dictation/bin/voz_lock.py (test_lock.py las compara)."""
import contextlib
import fcntl
import os
import tempfile
import shutil
from pathlib import Path

from flow_lexa.paths import exigir_escritura_ok


@contextlib.contextmanager
def bloqueo(path):
    """flock exclusivo sobre path.lock (el directorio tiene que existir). No reentrante: no anidar sobre el mismo path."""
    fd = os.open(f"{path}.lock", os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def escribir_unico(path, texto, modo=0o600):
    """tmp único en el mismo directorio (mkstemp) + fsync + os.replace: dos escritores nunca comparten tmp."""
    path = os.fspath(path)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, modo)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def escribir_atomico(path, texto, backup=False, modo=0o600):
    """Escribe texto completo. Si backup y el archivo existe, copia a path.bak antes.
    No toma lock (en carpetas del vault no queremos .lock): quien lee-modifica-escribe usa `with bloqueo(path)` alrededor."""
    path = Path(path)
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if backup and path.exists():
        shutil.copy2(path, str(path) + ".bak")
    # El padre no se toca (Diario/, Inbox/ de Obsidian); el archivo nace con el modo final.
    escribir_unico(path, texto, modo)
