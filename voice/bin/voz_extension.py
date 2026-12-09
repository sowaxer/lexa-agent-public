"""Extensión local opcional: si existe `voz_local.py` junto a este archivo, Lexa le pide ganchos con nombre
(`gancho("nombre")`). Sin ese módulo cada gancho es None y la función simplemente no se ofrece.
Es el lugar para integraciones propias de una instalación (terminales, fuentes de correo o agenda de solo lectura…)."""
import os
import sys

_BIN = os.path.dirname(os.path.realpath(__file__))
if _BIN not in sys.path:
    sys.path.append(_BIN)

try:
    import voz_local  # type: ignore
except ImportError:
    voz_local = None


def gancho(nombre):
    """La función `nombre` de voz_local, o None si no hay extensión o no la define."""
    f = getattr(voz_local, nombre, None)
    return f if callable(f) else None
