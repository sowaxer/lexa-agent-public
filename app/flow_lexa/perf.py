"""Medidor de rendimiento opcional. Actívalo con FLOW_LEXA_PERF=1.

Escribe en ~/.cache/flow-lexa/perf.log:
  PAGINA   tiempo de construir cada página
  BOTON    tiempo del callback de cada botón / clic
  LENTO    cualquier callback de GLib (timeout/idle/señal) que pase de 16 ms
  STALL    el hilo de GTK estuvo sin responder más de 16 ms (watchdog)

Sin la variable, todo es no-op: `medir` devuelve un contexto nulo compartido,
`instalar` y `instrumentar_clase` no hacen nada.
"""
import contextlib
import functools
import os
import threading
import time
from pathlib import Path

ACTIVO = os.environ.get("FLOW_LEXA_PERF", "").strip() == "1"
UMBRAL_MS = 16.0
_LOG = Path(os.path.expanduser("~/.cache/flow-lexa/perf.log"))
_lock = threading.Lock()
_instalado = False


def _escribir(tipo, nombre, ms):
    try:
        _LOG.parent.mkdir(parents=True, exist_ok=True)
        hilo = "gtk" if threading.current_thread() is threading.main_thread() else "bg"
        with _lock, open(_LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {tipo:<6} {ms:8.1f} ms  [{hilo}] {nombre}\n")
    except OSError:
        pass


_NULO = contextlib.nullcontext()


@contextlib.contextmanager
def _medir_real(nombre, tipo="PAGINA", siempre=True):
    t0 = time.perf_counter()
    try:
        yield
    finally:
        ms = (time.perf_counter() - t0) * 1000
        if siempre or ms > UMBRAL_MS:
            _escribir(tipo, nombre, ms)


def medir(nombre, tipo="PAGINA", siempre=True):
    """Uso: `with perf.medir("lexa"):`. Sin FLOW_LEXA_PERF no hace nada."""
    if not ACTIVO:
        return _NULO
    return _medir_real(nombre, tipo, siempre)


def _nombre(fn):
    f = getattr(fn, "func", fn)
    return getattr(f, "__qualname__", None) or getattr(f, "__name__", None) or repr(f)


def _envolver(fn, tipo, siempre):
    if getattr(fn, "_perf", False):
        return fn
    nombre = _nombre(fn)

    @functools.wraps(fn)
    def w(*a, **k):
        t0 = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            ms = (time.perf_counter() - t0) * 1000
            if siempre or ms > UMBRAL_MS:
                _escribir(tipo, nombre, ms)
    w._perf = True
    return w


def instrumentar_clase(cls, prefijos_pagina=("_pag_",), extra=("_ir", "_recargar", "_tick_")):
    """Mide construir páginas (_pag_*) y ciclos de navegación/refresco."""
    if not ACTIVO:
        return cls
    for nombre, fn in list(vars(cls).items()):
        if not callable(fn) or nombre.startswith("__"):
            continue
        if nombre.startswith(prefijos_pagina):
            setattr(cls, nombre, _envolver(fn, "PAGINA", True))
        elif nombre.startswith(extra):
            setattr(cls, nombre, _envolver(fn, "LENTO", False))
    return cls


def instalar():
    """Engancha GLib y botones (una vez) y arranca el watchdog del hilo GTK."""
    global _instalado
    if not ACTIVO or _instalado:
        return
    _instalado = True
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk

    for nombre in ("timeout_add", "timeout_add_seconds", "idle_add"):
        orig = getattr(GLib, nombre)

        def parche(*a, _orig=orig, **k):
            # La firma es (…, callback, *args) o (prio, callback…): envolvemos el primer callable.
            a = list(a)
            for i, x in enumerate(a):
                if callable(x):
                    a[i] = _envolver(x, "LENTO", False)
                    break
            return _orig(*a, **k)
        setattr(GLib, nombre, parche)

    def parchear_connect(cls, senales, siempre):
        orig = cls.connect

        def connect(self, senal, cb, *args, _orig=orig):
            if senal in senales and callable(cb):
                cb = _envolver(cb, "BOTON" if siempre else "LENTO", siempre)
            return _orig(self, senal, cb, *args)
        cls.connect = connect

    try:
        parchear_connect(Gtk.Button, ("clicked",), True)
        parchear_connect(Gtk.GestureClick, ("pressed", "released"), False)
        parchear_connect(Gtk.ListBox, ("row-activated", "row-selected"), False)
    except (TypeError, AttributeError):
        pass

    esperado = [time.perf_counter()]
    intervalo = 10

    def vigilar():
        ahora = time.perf_counter()
        retraso = (ahora - esperado[0]) * 1000 - intervalo
        if retraso > UMBRAL_MS:
            _escribir("STALL", "hilo GTK sin responder", retraso)
        esperado[0] = time.perf_counter()
        return True

    GLib.timeout_add(intervalo, vigilar)
