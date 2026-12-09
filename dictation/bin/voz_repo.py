#!/usr/bin/env python3
"""Dónde está el clone de lexa-agent (dueño único de esa búsqueda).

Copia idéntica en dictation/bin y voice/bin (dictation se instala solo); app/tests/test_lock.py las compara.
Orden: LEXA_AGENT_ROOT, VOZ_REPO (cada uno y su padre), relativo a este script (bin/ → módulo → repo),
~/.config/voz/repo (lo deja install.sh), ~/lexa-agent.
CLI (para bash): voz_repo.py app|servicio|service|raiz  → imprime la ruta o sale con 1.
"""
import os
import sys
from pathlib import Path


def raiz_guardada():
    try:
        r = (Path.home() / ".config" / "voz" / "repo").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return Path(r) if r else None


def raices():
    """Carpetas candidatas del repo, en orden y sin repetir."""
    c = []
    for k in ("LEXA_AGENT_ROOT", "VOZ_REPO"):
        raw = os.environ.get(k)
        if raw:
            p = Path(raw).expanduser().resolve()
            c += [p, p.parent]  # VOZ_REPO=.../voice → lexa-agent
    c.append(Path(__file__).resolve().parent.parent.parent)
    c += [raiz_guardada(), Path.home() / "lexa-agent"]
    vistos, out = set(), []
    for r in c:
        if r and r not in vistos:
            vistos.add(r)
            out.append(r)
    return out


def _buscar(sub, marca):
    for r in raices():
        if (r / sub / marca).is_file():
            return r / sub
    return None


def dir_servicio(marca="lexa_bot/gasto.py"):
    # "service" since 1.7.0; "servicio" = clones and installs from before the rename.
    return _buscar("service", marca) or _buscar("servicio", marca)


def dir_app(marca="flow_lexa/diccionario.py"):
    d = _buscar("app", marca)
    if d is None:
        extra = Path.home() / ".local" / "share" / "flow-lexa-app"
        d = extra if (extra / marca).is_file() else None
    return d


if __name__ == "__main__":
    f = {"app": dir_app, "servicio": dir_servicio, "service": dir_servicio, "raiz": lambda: (dir_app() or Path()).parent}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    d = f() if f else None
    if not d or str(d) == ".":
        sys.exit(1)
    print(d)
