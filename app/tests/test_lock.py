"""Lock + escritura única (punto 19): escritores concurrentes no pierden líneas; borrar del historial por fecha+texto."""
import inspect
import json
import multiprocessing
import os
import sys
import tempfile
from pathlib import Path

from tests.test_fase1 import entorno_falso

RAIZ = Path(__file__).resolve().parents[2]
BIN_DICTA = str(RAIZ / "dictation" / "bin")


def _trabajador(ruta, prefijo, n):
    from flow_lexa.io_atomico import bloqueo, escribir_unico
    for k in range(n):
        with bloqueo(ruta):
            try:
                lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
            except OSError:
                lineas = []
            lineas.append(f"{prefijo}-{k}")
            escribir_unico(ruta, "\n".join(lineas) + "\n")


def test_dos_procesos_no_pierden_lineas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        ruta = str(Path(tmp) / "compartido.txt")
        ctx = multiprocessing.get_context("fork")
        ps = [ctx.Process(target=_trabajador, args=(ruta, p, 40)) for p in ("a", "b", "c")]
        for p in ps:
            p.start()
        for p in ps:
            p.join(60)
            assert p.exitcode == 0
        lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
        esperadas = {f"{p}-{k}" for p in "abc" for k in range(40)}
        assert len(lineas) == 120 and set(lineas) == esperadas
        assert [f for f in os.listdir(tmp) if f.endswith(".tmp")] == []


def test_copia_identica_de_voz_lock():
    sys.path.insert(0, BIN_DICTA)
    try:
        import voz_lock
    finally:
        sys.path.remove(BIN_DICTA)
    from flow_lexa import io_atomico
    for nombre in ("bloqueo", "escribir_unico"):
        a = inspect.getsource(getattr(voz_lock, nombre).__wrapped__ if nombre == "bloqueo" else voz_lock.escribir_unico)
        b = inspect.getsource(getattr(io_atomico, nombre).__wrapped__ if nombre == "bloqueo" else io_atomico.escribir_unico)
        assert a == b, nombre


def test_voz_repo_copia_identica_en_dicta_y_voz_lexa():
    raiz = os.path.dirname(os.path.dirname(BIN_DICTA))
    a = open(os.path.join(BIN_DICTA, "voz_repo.py"), encoding="utf-8").read()
    b = open(os.path.join(raiz, "voice", "bin", "voz_repo.py"), encoding="utf-8").read()
    assert a == b


def test_borrar_historial_con_entrada_nueva_en_el_medio():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        filas = [
            {"fecha": "2026-10-22T10:00:00-04:00", "app": "kitty", "texto": "uno"},
            {"fecha": "2026-10-23T11:00:00-04:00", "app": "kitty", "texto": "dos"},
            {"fecha": "2026-10-24T12:00:00-04:00", "app": "kitty", "texto": "tres"},
        ]
        p["hist"].write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
        from flow_lexa import historial
        elegida = [e for e in historial.leer() if e["texto"] == "dos"][0]  # la UI la tiene con su _i viejo
        # mientras tanto el dictado reescribe: recorta la más vieja (corre los índices)
        nuevas = filas[1:] + [{"fecha": "2026-10-25T09:00:00-04:00", "app": "kitty", "texto": "cuatro"}]
        p["hist"].write_text("".join(json.dumps(f) + "\n" for f in nuevas), encoding="utf-8")
        assert historial.borrar(elegida) is True
        assert [e["texto"] for e in historial.leer()] == ["cuatro", "tres"]
        assert historial.borrar(elegida) is False  # ya no está: no borra otra
