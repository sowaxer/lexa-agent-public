"""Red: Wi-Fi y VPN. `nmcli monitor` (proceso vivo); cada línea relee el estado con antirrebote de 300 ms."""
import re

from . import Antirrebote, ProcesoVivo, correr, existe

TIPOS_VPN = {"vpn", "wireguard", "tun", "tap"}


def partir_terse(linea):
    """Línea 'terse' de nmcli: campos separados por ':' con '\\:' escapado."""
    return [c.replace("\\:", ":").replace("\\\\", "\\") for c in re.split(r"(?<!\\):", linea)]


def parsear_activas(salida):
    """Salida de `nmcli -t -f TYPE,STATE,NAME c show --active` -> {'wifi': bool, 'ssid': str, 'vpn': bool, 'cable': bool}."""
    r = {"wifi": False, "ssid": "", "vpn": False, "cable": False}
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) < 3:
            continue
        tipo, estado, nombre = c[0], c[1], c[2]
        if estado and estado != "activated":
            continue
        t = tipo.replace("802-11-wireless", "wifi").replace("802-3-ethernet", "cable")
        if t == "wifi":
            r["wifi"], r["ssid"] = True, nombre
        elif t == "cable":
            r["cable"] = True
        elif t in TIPOS_VPN:
            r["vpn"] = True
    return r


def parsear_senal(salida):
    """Salida de `nmcli -t -f IN-USE,SSID,SIGNAL dev wifi list --rescan no` -> señal (0..100) de la red en uso."""
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) >= 3 and c[0].strip() == "*":
            try:
                return int(c[2])
            except ValueError:
                return 0
    return 0


def linea_relevante(linea):
    """Cualquier línea de `nmcli monitor` que hable de conexión/dispositivo cambia algo; el ruido va fuera."""
    l = (linea or "").lower()
    return any(p in l for p in ("connected", "disconnected", "unavailable", "activated", "deactivated",
                                "using connection", "is now", "connectivity", "vpn", "wireguard"))


class Red:
    def __init__(self, emitir):
        self.emitir = emitir
        self._deb = Antirrebote(300, self._releer)
        self.proc = None

    def _releer(self):
        a = parsear_activas(correr(["nmcli", "-t", "-f", "TYPE,STATE,NAME", "c", "show", "--active"]))
        senal = parsear_senal(correr(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"])) if a["wifi"] else 0
        self.emitir("wifi", {"conectado": a["wifi"] or a["cable"], "ssid": a["ssid"], "senal": senal})
        self.emitir("vpn", a["vpn"])

    def iniciar(self):
        if not existe("nmcli"):
            return
        self._releer()
        self.proc = ProcesoVivo(["nmcli", "monitor"], lambda l: self._deb.disparar() if linea_relevante(l) else None, "nmcli")
        self.proc.start()

    def parar(self):
        if self.proc:
            self.proc.parar()
