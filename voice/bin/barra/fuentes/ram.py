"""RAM en uso desde /proc/meminfo (lectura de archivo, sin subproceso). Cada 10 s: la única lectura periódica."""
import threading

INTERVALO_S = 10


def parsear_meminfo(texto):
    """MemTotal - MemAvailable en GiB (float) o None si falta algo."""
    v = {}
    for linea in texto.splitlines():
        k, _, resto = linea.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            try:
                v[k] = int(resto.split()[0])     # kB
            except (ValueError, IndexError):
                return None
    if len(v) < 2:
        return None
    return (v["MemTotal"] - v["MemAvailable"]) / 1048576.0


def formatear(gib):
    return f"{gib:.1f} GiB"


def leer(ruta="/proc/meminfo"):
    try:
        with open(ruta, encoding="utf-8") as f:
            g = parsear_meminfo(f.read())
    except OSError:
        return None
    return None if g is None else {"gib": round(g, 2), "texto": formatear(g)}


class Ram(threading.Thread):
    def __init__(self, emitir, intervalo=INTERVALO_S):
        super().__init__(daemon=True, name="ram")
        self.emitir, self.intervalo, self._p = emitir, intervalo, threading.Event()

    def run(self):
        while not self._p.is_set():
            v = leer()
            if v:
                self.emitir("ram", v)
            self._p.wait(self.intervalo)

    def parar(self):
        self._p.set()
