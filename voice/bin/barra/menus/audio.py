"""Menú Audio (ancho 480, ancla = volumen): deslizador de salida, silenciar, dispositivos de salida y entrada.
Fuente: wpctl (get-volume / status). Acciones: wpctl set-volume / set-mute / set-default."""
from .. import colores as C, estado as E, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout

Si = M.Si
NOMBRE, ANCHO = "audio", M.MENUS["audio"][0]
SINK, SOURCE = "@DEFAULT_AUDIO_SINK@", "@DEFAULT_AUDIO_SOURCE@"


def fixture():
    return dict(E.cargar_fixture("audio"), _aviso="")


def cargar(io=None):
    d = D.cargar_audio()
    if d is None:
        D.anotar_fixture("audio", "wpctl")
        return dict(fixture(), _aviso="Datos de ejemplo: falta wpctl")
    d["_aviso"] = ""
    return d


def _defecto(lista):
    return next((x for x in lista if x["defecto"]), lista[0] if lista else None)


def icono_vol(pct, mute):
    return "volNo" if mute or pct <= 0 else ("volBajo" if pct < 34 else "vol")


def _tipo(nombre):
    """(icono, texto secundario) a partir del nombre real del dispositivo."""
    n = (nombre or "").lower()
    if any(k in n for k in ("earpod", "airpod", "buds", "headphone", "auricular", "wh-", "headset", "bluez")):
        return "auri", "Auriculares" + (" · Bluetooth" if any(k in n for k in ("earpod", "airpod", "buds", "wh-", "bluez")) else "")
    if "hdmi" in n or "displayport" in n or "monitor" in n:
        return "pantalla", "HDMI"
    if "speaker" in n or "altavoz" in n or "parlante" in n or "internal" in n or "analog" in n:
        return "laptop", "Parlantes"
    return "vol", None


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    sal, ent = datos.get("salidas") or [], datos.get("entradas") or []
    s = _defecto(sal)
    L.cabecera("Salida")
    # estilo macOS: tarjeta de vidrio con el deslizador arriba y los dispositivos debajo (check blanco en el elegido)
    L.tarjeta_abrir(Si(8))
    if s:
        L.deslizador("vol", icono_vol(s["pct"], s["mute"]), 0 if s["mute"] else s["pct"], "silencio" if s["mute"] else None)
    else:
        L.vacio("Sin dispositivo de salida")
    if sal:
        L.y += Si(2)
    for x in sal:
        ic, sub = _tipo(x["nombre"])
        L.fila(f"sal:{x['id']}", ic, x["nombre"], sub, None, activo=x["defecto"], check=x["defecto"])
    L.tarjeta_cerrar()
    e = _defecto(ent)
    if e:
        L.sec_et("Entrada", e["nombre"], gap=Si(8))
        L.tarjeta_abrir(Si(8))
        L.deslizador("mic", "mic", 0 if e["mute"] else e["pct"], "silencio" if e["mute"] else None)
        otras = [x for x in ent if x is not e]
        if otras:
            L.y += Si(2)
        for x in otras:
            L.fila(f"ent:{x['id']}", "mic", x["nombre"], None, None, activo=False)
        L.tarjeta_cerrar()
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 1)
    return L.fin()


def _poner(lista, pred, **kw):
    return [dict(x, **kw) if pred(x) else x for x in lista]


def reducir(datos, accion, io):
    d = dict(datos)
    i, sal, ent = accion["id"], d.get("salidas", []), d.get("entradas", [])
    s, e = _defecto(sal), _defecto(ent)
    if i == "vol" and s and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["salidas"] = _poner(sal, lambda x: x is s, pct=v, mute=False)
        io.run(["wpctl", "set-volume", "-l", "1.0", SINK, f"{v}%"])
    elif i == "mute" and s:
        d["salidas"] = _poner(sal, lambda x: x is s, mute=not s["mute"])
        io.run(["wpctl", "set-mute", SINK, "toggle"])
    elif i == "mic" and e and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["entradas"] = _poner(ent, lambda x: x is e, pct=v, mute=False)
        io.run(["wpctl", "set-volume", "-l", "1.0", SOURCE, f"{v}%"])
    elif i.startswith("sal:"):
        n = int(i[4:])
        d["salidas"] = _poner(sal, lambda x: True, defecto=False)
        d["salidas"] = _poner(d["salidas"], lambda x: x["id"] == n, defecto=True)
        io.run(["wpctl", "set-default", str(n)])
    elif i.startswith("ent:"):
        n = int(i[4:])
        d["entradas"] = _poner(ent, lambda x: True, defecto=False)
        d["entradas"] = _poner(d["entradas"], lambda x: x["id"] == n, defecto=True)
        io.run(["wpctl", "set-default", str(n)])
    return d
