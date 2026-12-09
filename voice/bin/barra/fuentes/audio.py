"""Volumen: wpctl get-volume una vez y luego solo cuando `pactl subscribe` avisa de sink/source/server."""
import re

from . import Antirrebote, ProcesoVivo, correr, existe

SINK = "@DEFAULT_AUDIO_SINK@"
_VOL = re.compile(r"Volume:\s*([0-9.]+)(.*)")
_EVENTO = re.compile(r"Event '(\w+)' on ([\w-]+)")


def parsear_volumen(salida):
    """'Volume: 0.70 [MUTED]' -> {'pct': 70, 'mute': True}; None si no se entiende."""
    m = _VOL.search(salida or "")
    if not m:
        return None
    return {"pct": int(round(float(m.group(1)) * 100)), "mute": "MUTED" in m.group(2)}


def evento_relevante(linea):
    """True para eventos de pactl sobre sink, source o server (los que mueven volumen / dispositivo por defecto)."""
    m = _EVENTO.search(linea or "")
    return bool(m) and m.group(2) in ("sink", "source", "server")


def leer():
    return parsear_volumen(correr(["wpctl", "get-volume", SINK]))


class Audio:
    def __init__(self, emitir):
        self.emitir = emitir
        self._deb = Antirrebote(50, self._releer)
        self.proc = None

    def _releer(self):
        v = leer()
        if v:
            self.emitir("volumen", v)

    def iniciar(self):
        self._releer()
        if existe("pactl"):
            self.proc = ProcesoVivo(["pactl", "subscribe"], lambda l: self._deb.disparar() if evento_relevante(l) else None, "pactl")
            self.proc.start()

    def parar(self):
        if self.proc:
            self.proc.parar()
