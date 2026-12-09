"""Estado compartido de la barra (un dict con candado) y carga de fixtures. Sin GTK."""
import copy
import json
import os
import threading

RUTA_FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

# reloj fijo del modo prueba: jueves 5 nov 2026, 10:54
RELOJ_PRUEBA = (2026, 11, 5, 10, 54, 3)    # año, mes, día, hora, min, weekday (0=lunes)
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

BASE = {
    "hora": "--:--", "fecha": "",
    "ws": {"n": 5, "activo": 1, "ocupados": []},
    "ram": {"gib": 0.0, "texto": "-- GiB"},
    "bateria": {"presente": False, "pct": 0, "cargando": False},
    "wifi": {"conectado": False, "ssid": "", "senal": 0},
    "vpn": False,
    "volumen": {"pct": 0, "mute": False},
    "avisos": 0, "no_leidos": 0, "silenciados": 0, "dnd": False,
    "menu": None, "menu_confirma": None, "panel": {"w": 0, "h": 0, "cx": 960, "menu": None}, "prueba": False,
    "ticker": [], "musica": {"presente": False},
}


def cargar_fixture(nombre="estado"):
    with open(os.path.join(RUTA_FIXTURES, nombre + ".json"), encoding="utf-8") as f:
        return json.load(f)


class Estado:
    """dict con candado: las fuentes (hilos) escriben, el dibujo y el socket leen una copia."""

    def __init__(self, inicial=None):
        self._l = threading.Lock()
        self._d = copy.deepcopy(BASE)
        if inicial:
            self._mezclar(self._d, inicial)
        self.version = 0

    @staticmethod
    def _mezclar(dst, src):
        for k, v in src.items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                Estado._mezclar(dst[k], v)
            else:
                dst[k] = copy.deepcopy(v)

    def poner(self, clave, valor):
        """Cambia una clave de primer nivel; devuelve True si cambió algo (para repintar solo si hace falta)."""
        with self._l:
            if self._d.get(clave) == valor:
                return False
            self._d[clave] = copy.deepcopy(valor)
            self.version += 1
            return True

    def copia(self):
        with self._l:
            return copy.deepcopy(self._d)


def fecha_hora(t):
    """(hora 'HH:MM', fecha 'jue 5 nov') desde una tupla (año, mes, día, h, min, wday)."""
    a, mes, d, h, mi, wd = t
    return f"{h:02d}:{mi:02d}", f"{DIAS[wd]} {d} {MESES[mes - 1]}"
