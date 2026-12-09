"""Centro de control (ancho 508, ancla = RAM), calcado del v4: 4 tiles (Wi-Fi con el nombre de la red, Bluetooth con el
dispositivo conectado, No molestar, Modo clase), deslizadores Pantalla (brightnessctl) y Sonido (wpctl, con la salida
de audio a la derecha), fila Luz nocturna (hyprsunset; si no está instalado la fila no aparece) y bloque Sistema con
barras de RAM, CPU y temperatura (leídas de /proc y /sys, sin subprocesos). Pie 'Fuente de datos'.
Una fuente que falta deja su tile sin zona ('No disponible') o directamente oculta su fila: nunca un aviso suelto."""
from .. import colores as C, estado as E, iconos, medidas as M, widgets as W
from ..fuentes import menus as D
from .audio import SINK, icono_vol
from .base import Layout

NOMBRE, ANCHO = "control", M.MENUS["control"][0]
Si = M.Si
BRILLO_MIN = 5          # nunca dejar la pantalla en negro desde el deslizador
LUZ_CMD = ["hyprsunset", "-t", "4500"]
TILE_H = Si(52)         # 73: padding 10 + círculo 32 + 10 (v4 .tile)


def fixture():
    return dict(E.cargar_fixture("control"), _aviso="")


def cargar(io=None, dnd=False):
    d = D.cargar_control(dnd)
    faltan = [k for k in ("brillo", "bt", "clase", "luz", "wifi") if d[k] is None]
    d["_aviso"] = ""                 # lo que falta se oculta o queda 'No disponible' en su tile (no hay texto suelto)
    if faltan:
        D.anotar_fixture("control", faltan)
    return d


def _gib(v):
    return f"{v:.1f}".replace(".", ",") if v is not None else "–"


def medidas_sistema(s):
    """[(etiqueta, fracción, texto)] para RAM / CPU / Temp. (solo las que hay)."""
    s = s or {}
    out = []
    if s.get("ram_usada") is not None and s.get("ram_total"):
        tot = s["ram_total"]
        out.append(("RAM", s["ram_usada"] / tot, f"{_gib(s['ram_usada'])} / {int(round(tot)) if abs(tot - round(tot)) < .15 else _gib(tot)} GiB"))
    if s.get("cpu") is not None:
        out.append(("CPU", s["cpu"] / 100.0, f"{s['cpu']} %"))
    if s.get("temp") is not None:
        out.append(("Temp.", min(1.0, s["temp"] / 100.0), f"{s['temp']} °C"))
    return out


CARD_R = Si(18)
CARD_PAD = Si(12)


def _toggle(cr, x, y, w, h, icono, titulo, sub, on, deshab, hover, foco, compacto=False, fondo=True):
    """Interruptor estilo Centro de Control de macOS: círculo (blanco si está encendido), título y estado."""
    if fondo:
        W.tarjeta(cr, x, y, w, h, CARD_R)
    if hover and not deshab:
        W.rect_redondo(cr, x, y, w, h, CARD_R if fondo else Si(12), C.HOVER)
    d = Si(30) if compacto else Si(34)
    xi = x + (Si(10) if compacto else Si(8))
    cy = y + h / 2
    W.circulo(cr, xi + d / 2, cy, d / 2, C.con_alfa((1, 1, 1), .38) if on else C.con_alfa((1, 1, 1), .13))
    s = Si(15) if compacto else Si(16)
    iconos.dibujar(cr, icono, xi + (d - s) / 2, cy - s / 2, s, C.TEXTO_C if not deshab else C.C3)
    xt = xi + d + Si(9)
    ancho = x + w - xt - Si(8)
    th = W.medir(cr, titulo, W.T_TILE, 500)[1]
    sh = W.medir(cr, sub, W.T_TILE_SUB, 400)[1] if sub else 0
    y0 = cy - (th + sh + Si(1)) / 2
    W.texto(cr, titulo, xt, y0, W.T_TILE, C.C3 if deshab else C.TEXTO_C, 500, ancho)
    if sub:
        W.texto(cr, sub, xt, y0 + th + Si(1), W.T_TILE_SUB, C.C3, 400, ancho)
    if foco:
        W.anillo_foco(cr, x, y, w, h, CARD_R if fondo else Si(12))


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    vol = datos.get("vol") or {"pct": 0, "mute": False}
    xi, wi = L.xi, L.wi

    def t(id_, icono, titulo, clave, sub_on, sub_off):
        v = datos.get(clave)
        return {"id": id_, "icono": icono, "titulo": titulo, "on": bool(v), "deshab": v is None,
                "sub": "No disponible" if v is None else (sub_on if v else sub_off)}
    wifi = t("wifi", "wifi", "Wi-Fi", "wifi", datos.get("red") or "Activado", "Apagado")
    bt = t("bt", "bt", "Bluetooth", "bt", datos.get("bt_disp") or "Activado", "Apagado")
    dnd = t("dnd", "luna", "No molestar", "dnd", "Activado", "Apagado")
    clase = t("clase", "clase", "Modo clase", "clase", "Sin voz", "Apagado")

    # --- fila 1: tarjeta con Wi-Fi y Bluetooth (izquierda) + dos mosaicos (derecha)
    gap = Si(8)
    wl = int(wi * .57)
    wr = wi - wl - gap
    fila = Si(46)
    hl = 2 * fila + Si(8)
    hr = (hl - gap) / 2
    y = L.y
    for k, tt in enumerate((wifi, bt)):
        if not tt["deshab"]:
            L.zona(tt["id"], "tile", (xi + Si(4), y + Si(4) + k * fila, wl - Si(8), fila))
    for k, tt in enumerate((dnd, clase)):
        if not tt["deshab"]:
            L.zona(tt["id"], "tile", (xi + wl + gap, y + k * (hr + gap), wr, hr))

    def fn1(cr_, m, ui, y):
        W.tarjeta(cr_, xi, y, wl, hl, CARD_R)
        for k, tt in enumerate((wifi, bt)):
            _toggle(cr_, xi + Si(4), y + Si(4) + k * fila, wl - Si(8), fila, tt["icono"], tt["titulo"], tt["sub"], tt["on"],
                    tt["deshab"], ui.get("hover") == tt["id"], ui.get("foco") == tt["id"], fondo=False)
        cr_.rectangle(xi + Si(50), y + hl / 2, wl - Si(66), 1)          # filete fino entre Wi-Fi y Bluetooth
        cr_.set_source_rgba(*C.FILETE)
        cr_.fill()
        for k, tt in enumerate((dnd, clase)):
            _toggle(cr_, xi + wl + gap, y + k * (hr + gap), wr, hr, tt["icono"], tt["titulo"], tt["sub"], tt["on"],
                    tt["deshab"], ui.get("hover") == tt["id"], ui.get("foco") == tt["id"], compacto=True)
    L.bloque(hl, fn1, gap=gap)

    # --- tarjetas con deslizador (Pantalla, Sonido)
    def tarjeta_desl(id_, titulo, der, icono, pct):
        h = CARD_PAD + Si(14) + Si(8) + W.DESL_H + CARD_PAD
        y = L.y
        L.zona(id_, "desl", (xi + CARD_PAD, y + CARD_PAD + Si(14) + Si(8), wi - 2 * CARD_PAD, W.DESL_H), valor=pct)

        def fn(cr_, m, ui, y):
            W.tarjeta(cr_, xi, y, wi, h, CARD_R)
            W.texto(cr_, titulo, xi + CARD_PAD + Si(4), y + CARD_PAD, W.T_SEC_ET, C.C2, 600, wi)
            if der:
                W.texto_der(cr_, der, xi + wi - CARD_PAD - Si(4), y + CARD_PAD, W.T_SEC_ET, C.C3, 500)
            W.desl(cr_, xi + CARD_PAD, y + CARD_PAD + Si(14) + Si(8), wi - 2 * CARD_PAD, pct / 100.0, icono, W.DESL_H,
                   ui.get("foco") == id_, ui.get("hover") == id_)
        L.bloque(h, fn, gap=gap)
    if datos.get("brillo") is not None:
        tarjeta_desl("brillo", "Pantalla", None, "sol", datos["brillo"])
    tarjeta_desl("vol", "Sonido", datos.get("salida") or None,
                 "volBajo" if not vol["mute"] else icono_vol(0, True), 0 if vol["mute"] else vol["pct"])

    # --- luz nocturna
    if datos.get("luz") is not None:
        luz = bool(datos["luz"])
        hz = Si(52)
        y = L.y
        L.zona("luz", "tile", (xi, y, wi, hz))
        L.bloque(hz, lambda cr_, m, ui, y: _toggle(cr_, xi, y, wi, hz, "sol", "Luz nocturna", "4500 K" if luz else "Apagada", luz,
                                                   False, ui.get("hover") == "luz", ui.get("foco") == "luz"), gap=gap)

    # --- sistema
    ms = medidas_sistema(datos.get("sistema"))
    if ms:
        mh = max(Si(6), W.medir(L.cr, "RAM", Si(12), 400)[1])
        h = CARD_PAD * 2 + Si(14) + Si(8) + len(ms) * mh + (len(ms) - 1) * Si(8)

        def fn_s(cr_, m, ui, y):
            W.tarjeta(cr_, xi, y, wi, h, CARD_R)
            W.texto(cr_, "Sistema", xi + CARD_PAD + Si(4), y + CARD_PAD, W.T_SEC_ET, C.C2, 600, wi)
            nom = (datos.get("sistema") or {}).get("nombre")
            if nom:
                W.texto_der(cr_, nom, xi + wi - CARD_PAD - Si(4), y + CARD_PAD, W.T_SEC_ET, C.C3, 500)
            yy = y + CARD_PAD + Si(14) + Si(8)
            for et, fr, val in ms:
                W.medidor(cr_, xi + CARD_PAD + Si(4), yy, wi - 2 * CARD_PAD - Si(8), et, fr, val)
                yy += mh + Si(8)
        L.bloque(h, fn_s)
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    i = accion["id"]
    if i == "wifi" and d.get("wifi") is not None:
        d["wifi"] = not d["wifi"]
        io.run(["nmcli", "radio", "wifi", "on" if d["wifi"] else "off"])
    elif i == "bt" and d.get("bt") is not None:
        d["bt"] = not d["bt"]
        io.run(["bluetoothctl", "power", "on" if d["bt"] else "off"])
    elif i == "dnd":
        d["dnd"] = not d.get("dnd")
        io.dnd(d["dnd"])
    elif i == "clase" and d.get("clase") is not None:
        d["clase"] = not d["clase"]
        p = io.script("voz-modo-clase")
        if p:
            io.run([p, "on" if d["clase"] else "off"], timeout=10)
    elif i == "luz" and d.get("luz") is not None:
        d["luz"] = not d["luz"]
        if d["luz"]:
            io.lanzar(LUZ_CMD)
        else:
            io.run(["pkill", "-x", "hyprsunset"])
    elif i == "mute":
        v = dict(d.get("vol") or {"pct": 0})
        v["mute"] = not v.get("mute")
        d["vol"] = v
        io.run(["wpctl", "set-mute", SINK, "toggle"])
    elif i == "brillo" and "valor" in accion and d.get("brillo") is not None:
        d["brillo"] = max(BRILLO_MIN, min(100, int(accion["valor"])))
        io.run(["brightnessctl", "set", f"{d['brillo']}%"])
    elif i == "vol" and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["vol"] = {"pct": v, "mute": False}
        io.run(["wpctl", "set-volume", "-l", "1.0", SINK, f"{v}%"])
    return d
