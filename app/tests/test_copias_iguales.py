"""Los scripts que viven en voice/bin y dictation/bin deben ser idénticos (como voz_lock.py en test_lock.py)."""
import filecmp
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
COPIAS = ("voz-tarjeta", "voz-indicador", "voz_path.py", "voz_formato.py", "voz_portapapeles.py")


def _comparar(nombre):
    a = RAIZ / "voice" / "bin" / nombre
    b = RAIZ / "dictation" / "bin" / nombre
    assert a.is_file() and b.is_file(), f"falta {nombre}"
    assert filecmp.cmp(a, b, shallow=False), f"{nombre} difiere entre voice/bin y dictation/bin (copiá el de voice)"


def test_copias_iguales():
    for nombre in COPIAS:
        _comparar(nombre)
