"""Lock + escritura atómica única para archivos que escriben varios procesos (historial, diccionario, config).
Solo stdlib. La copia de bloqueo()/escribir_unico() en app/flow_lexa/io_atomico.py tiene que ser IDÉNTICA
(la app se instala aparte; app/tests/test_lock.py las compara)."""
import contextlib
import fcntl
import os
import tempfile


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
