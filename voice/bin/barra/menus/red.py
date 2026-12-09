"""Menú Red y VPN (ancho 480, ancla = Wi-Fi/VPN): interruptor de Wi-Fi, redes cercanas (el escaneo ocurre solo con el
menú abierto) y las VPN configuradas. Fuente: nmcli. Conectar a una red protegida nueva necesita clave: se intenta con
`nmcli dev wifi connect` (funciona con redes ya guardadas o abiertas) y si falla queda para el gestor de red."""
from .. import colores as C, estado as E, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout

NOMBRE, ANCHO = "red", M.MENUS["red"][0]
MAX_REDES = 6


def fixture():
    return dict(E.cargar_fixture("red"), _aviso="")


def cargar(io=None):
    d = D.cargar_red()
    if d is None:
        D.anotar_fixture("red", "nmcli")
        return dict(fixture(), _aviso="Datos de ejemplo: falta nmcli")
    d["_aviso"] = ""
    return d


def nivel(senal):
    return "wifi" if senal >= 20 else "wifiNo"


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    redes = datos.get("redes") or []
    actual = next((r for r in redes if r["en_uso"]), None)
    L.cabecera("Red")
    L.fila("wifi_sw", "wifi" if datos.get("wifi_on") else "wifiNo", "Wi-Fi",
           (actual["ssid"] if actual else ("Sin conexión" if datos.get("wifi_on") else "Apagado")), tipo="sw",
           interruptor=bool(datos.get("wifi_on")), activo=bool(datos.get("wifi_on")))
    if datos.get("wifi_on"):
        L.grupo("Redes cercanas")
        if not redes:
            L.texto_libre("Buscando redes…", col=C.C3, lineas=1)
        for i, r in enumerate(redes[:MAX_REDES]):
            L.fila(f"red:{r['ssid']}", nivel(r["senal"]), r["ssid"], "Protegida" if r["seguridad"] else "Abierta",
                   f"{r['senal']}%", activo=r["en_uso"], check=r["en_uso"])
    vpns = datos.get("vpns") or []
    L.grupo("VPN")
    if not vpns:
        L.texto_libre("No hay VPN configuradas", col=C.C3, lineas=1)
    for v in vpns:
        L.fila(f"vpn:{v['nombre']}", "vpn", v["nombre"], "Conectada" if v["activa"] else "Desconectada", tipo="sw",
               interruptor=v["activa"], activo=v["activa"])
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 1)
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    i = accion["id"]
    if i == "wifi_sw":
        d["wifi_on"] = not d.get("wifi_on")
        io.run(["nmcli", "radio", "wifi", "on" if d["wifi_on"] else "off"])
    elif i.startswith("red:"):
        ssid = i[4:]
        r = next((x for x in d.get("redes", []) if x["ssid"] == ssid), None)
        if r and not r["en_uso"]:
            if io.run(["nmcli", "dev", "wifi", "connect", ssid], timeout=20):
                d["redes"] = [dict(x, en_uso=(x["ssid"] == ssid)) for x in d["redes"]]
    elif i.startswith("vpn:"):
        nombre = i[4:]
        d["vpns"] = [dict(v, activa=(not v["activa"]) if v["nombre"] == nombre else v["activa"]) for v in d.get("vpns", [])]
        nuevo = next(v for v in d["vpns"] if v["nombre"] == nombre)["activa"]
        if not io.run(["nmcli", "c", "up" if nuevo else "down", "id", nombre], timeout=20):
            d["vpns"] = list(datos.get("vpns", []))             # no pudo: vuelve al estado anterior
    return d
