"""Estado compartido de la burbuja de Lexa: $XDG_RUNTIME_DIR/voz/pildora.json (nuevo) y esfera.estado (viejo)."""
from __future__ import annotations

import json
import os
import time

MODOS = ("f12", "charla")
ESTADOS = ("apagada", "oido", "pausada", "escuchando", "pensando", "hablando", "listo")
CAMPOS = ("modo", "estado", "nivel_mic", "parcial", "palabras", "pasos", "paso", "escena", "datos", "subtitulo", "ts")
FRESCURA = 5.0  # segundos que vale pildora.json
# estados viejos de esfera.estado -> (estado nuevo, modo)
VIEJOS = {
    "reposo": ("oido", "charla"),
    "escuchando": ("escuchando", "charla"),
    "pensando": ("pensando", "charla"),
    "hablando": ("hablando", "charla"),
    "dictando": ("escuchando", "f12"),
    "listo": ("listo", "charla"),
}


def directorio():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz")


def ruta_pildora():
    return os.path.join(directorio(), "pildora.json")


def ruta_viejo():
    return os.path.join(directorio(), "esfera.estado")


def leer(ruta=None):
    """dict del JSON o None si no existe / está roto."""
    try:
        with open(ruta or ruta_pildora(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def publicar(**campos):
    """Mezcla los campos con lo ya publicado (None borra el campo) y escribe atómico: tmp + rename."""
    d = leer() or {}
    for k, v in campos.items():
        if v is None:
            d.pop(k, None)
        else:
            d[k] = v
    d["v"] = 1
    d["ts"] = campos.get("ts") or time.time()
    os.makedirs(directorio(), mode=0o700, exist_ok=True)
    ruta = ruta_pildora()
    tmp = f"{ruta}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, ruta)
    return d


def mapear_viejo(texto):
    est, modo = VIEJOS.get(str(texto or "").strip().lower(), ("oido", "charla"))
    return {"estado": est, "modo": modo, "origen": "esfera.estado"}


def estado_efectivo(ahora=None):
    """pildora.json si es reciente (<5 s); si no, esfera.estado mapeado; si no hay nada, oído abierto."""
    ahora = time.time() if ahora is None else ahora
    d = leer()
    if d:
        ts = d.get("ts")
        if not isinstance(ts, (int, float)):
            try:
                ts = os.path.getmtime(ruta_pildora())
            except OSError:
                ts = 0
        if 0 <= ahora - ts < FRESCURA and d.get("estado") in ESTADOS:
            d = dict(d)
            d["origen"] = "pildora.json"
            return d
    try:
        with open(ruta_viejo(), encoding="utf-8") as f:
            return mapear_viejo(f.read())
    except OSError:
        return mapear_viejo("reposo")


# ---------------------------------------------------------------- pausa de la charla
def ruta_pausa():
    return os.path.join(directorio(), "charla.pausa")


def esta_pausada():
    return os.path.exists(ruta_pausa())


def pausar():
    """Crea charla.pausa (modo 600). Idempotente."""
    os.makedirs(directorio(), mode=0o700, exist_ok=True)
    fd = os.open(ruta_pausa(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f"{time.time()}\n")
    return True


def seguir():
    """Borra charla.pausa. True si existía."""
    try:
        os.remove(ruta_pausa())
        return True
    except OSError:
        return False
