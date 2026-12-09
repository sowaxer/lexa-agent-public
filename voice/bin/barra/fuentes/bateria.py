"""Batería: sysfs (/sys/class/power_supply/BAT*) leído al arrancar y cuando `upower --monitor` avisa un cambio."""
import glob
import os

from . import Antirrebote, ProcesoVivo, existe


def parsear(capacity, status):
    """('57', 'Charging\\n') -> {'presente': True, 'pct': 57, 'cargando': True}."""
    try:
        pct = int(str(capacity).strip())
    except ValueError:
        return {"presente": False, "pct": 0, "cargando": False}
    return {"presente": True, "pct": max(0, min(100, pct)), "cargando": str(status).strip() in ("Charging", "Full")}


def _leer_archivo(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def leer(raiz="/sys/class/power_supply"):
    """Primera BAT* con capacity; sin batería (escritorio) -> presente False."""
    for d in sorted(glob.glob(os.path.join(raiz, "BAT*"))):
        cap = _leer_archivo(os.path.join(d, "capacity"))
        if cap.strip():
            return parsear(cap, _leer_archivo(os.path.join(d, "status")))
    return {"presente": False, "pct": 0, "cargando": False}


class Bateria:
    def __init__(self, emitir, raiz="/sys/class/power_supply"):
        self.emitir, self.raiz = emitir, raiz
        self._deb = Antirrebote(200, self._releer)
        self.proc = None

    def _releer(self):
        self.emitir("bateria", leer(self.raiz))

    def iniciar(self):
        self._releer()
        if leer(self.raiz)["presente"] and existe("upower"):
            # upower avisa de cada cambio (porcentaje, carga/descarga): sin consultas periódicas
            self.proc = ProcesoVivo(["upower", "--monitor"], lambda l: self._deb.disparar(), "upower")
            self.proc.start()

    def parar(self):
        if self.proc:
            self.proc.parar()
