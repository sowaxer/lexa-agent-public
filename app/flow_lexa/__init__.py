# Dashboard GTK4 de Lexa (notetaker de llamadas).
# La versión vive en un solo lugar: el archivo VERSION de la raíz del repo.
from pathlib import Path as _Path


def _leer_version():
    for base in (_Path(__file__).resolve().parent.parent, _Path(__file__).resolve().parent.parent.parent):
        try:
            v = (base / "VERSION").read_text(encoding="utf-8").strip().splitlines()[0].strip()
        except (OSError, IndexError):
            continue
        if v and all(p.isdigit() for p in v.split(".")):
            return v
    return "1.4.1"


__version__ = _leer_version()
