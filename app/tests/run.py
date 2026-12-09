#!/usr/bin/env python3
"""Corre los tests sin pytest (datos falsos). Exit 0 si todos pasan."""
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["FLOW_LEXA_TEST"] = "1"
os.environ["FLOW_LEXA_IDIOMA"] = "es"  # la suite asume la interfaz en español
os.environ["QT_QPA_PLATFORM"] = "offscreen"  # sin ventanas reales
os.environ["FLOW_LEXA_FAKE_LLM"] = "1"
os.environ["LEXA_SIN_LLAVERO"] = "1"  # nunca el llavero real (los tests de cifrado usan uno falso)
os.environ["FLOW_LEXA_FAKE_ASR"] = "1"

import importlib  # noqa: E402
import inspect  # noqa: E402


def _descubrir():
    """Importa cada tests/test_*.py. Los que necesitan pytest o fixtures se saltean con aviso
    (los corre `pytest` en el CI)."""
    tests, saltados = [], []
    for f in sorted(Path(__file__).resolve().parent.glob("test_*.py")):
        try:
            mod = importlib.import_module(f"tests.{f.stem}")
        except ImportError as e:
            saltados.append(f"{f.stem}: no se pudo importar ({e}); corre con pytest")
            continue
        for n in dir(mod):
            fn = getattr(mod, n)
            if not (n.startswith("test_") and callable(fn)) or getattr(fn, "__module__", "") != mod.__name__:
                continue
            if inspect.signature(fn).parameters:
                saltados.append(f"{f.stem}.{n}: usa fixtures de pytest; corre con pytest")
                continue
            tests.append(fn)
    return tests, saltados


TESTS, SALTADOS = _descubrir()


def main():
    ok = 0
    fallos = []
    for aviso in SALTADOS:
        print(f"AVISO saltado: {aviso}")
    for fn in TESTS:
        # Como el fixture de conftest: lo que un test cambia (HOME, XDG_*, LEXA_BOT_*…) no pasa al siguiente.
        env, ruta, cwd = dict(os.environ), list(sys.path), os.getcwd()
        try:
            fn()
            ok += 1
            print(f"✅ {fn.__name__}")
        except Exception as e:
            fallos.append(fn.__name__)
            print(f"❌ {fn.__name__}: {e}")
            traceback.print_exc()
        finally:
            os.environ.clear()
            os.environ.update(env)
            sys.path[:] = ruta
            try:
                os.chdir(cwd)
            except OSError:
                pass
    print(f"{ok}/{len(TESTS)} tests")
    if fallos:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
