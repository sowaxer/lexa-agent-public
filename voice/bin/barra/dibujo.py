"""Dibujo de la barra con Cairo puro (sin GTK): disposición (medidas), pintura y render a PNG.
La ventana GTK (app.py) y el modo `--prueba --png` usan exactamente esta misma función."""
import math
import os

import cairo

from . import colores as C, forma, iconos, medidas as M, texto
from .avisos.logica import ticker_dnd

ICONOS_BTN = {"buscar": "buscar"}


# ------------------------------------------------------------------ disposición (pura)
def icono_volumen(vol):
    if vol.get("mute") or vol.get("pct", 0) <= 0:
        return "volNo"
    return "volBajo" if vol["pct"] < 34 else "vol"


def textos_barra(est):
    """Textos que aparecen en la barra, en un solo lugar (para medir y dibujar)."""
    b = est["bateria"]
    return {
        "hora": est["hora"], "fecha": est["fecha"], "ram": est["ram"]["texto"],
        "bat": f"{int(b['pct'])}%" if b.get("presente") else "",
        "vol": f"{int(est['volumen']['pct'])}%",
    }


def _hay_app_vpn():
    import shutil
    return bool(shutil.which("protonvpn-app")) or os.environ.get("LEXA_BARRA_VPN_SIEMPRE") == "1"


def disposicion(est, medir):
    """Lista de piezas con su rectángulo (x, y, w, h) en px lógicos. medir(texto) -> ancho en px.
    Tipos: btn (menú), ws (celda de workspace), cap (fondo de la cápsula). Izquierda -> derecha."""
    t = textos_barra(est)
    cy = M.Y0 + M.BARRA_H / 2
    items = []

    def btn(id_, menu, x, w, h=M.BB_H, **kw):
        d = dict(id=id_, tipo="btn", menu=menu, x=x, y=cy - h / 2, w=w, h=h)
        d.update(kw)
        items.append(d)
        return x + w

    x = M.X0 + M.PAD
    x = btn("buscar", "buscar", x, M.BB_MIN, icono="buscar") + M.GAP_IZQ
    wt = medir(t["hora"])
    x = btn("hora", "hoy", x, 2 * M.BB_PAD + wt, texto=t["hora"]) + M.GAP_IZQ
    wf = medir(t["fecha"])
    x = btn("fecha", "calendario", x, 2 * M.BB_PAD + wf, texto=t["fecha"]) + M.GAP_IZQ + M.Si(2)
    ws = est["ws"]
    for i in range(1, ws["n"] + 1):
        w = M.WS_CELDA_ACT if i == ws["activo"] else M.WS_CELDA
        items.append(dict(id=f"ws{i}", tipo="ws", n=i, x=x, y=cy - M.BB_H / 2, w=w, h=M.BB_H,
                          activo=(i == ws["activo"]), ocupado=(i in ws["ocupados"])))
        x += w
    # --- derecha, de afuera hacia adentro
    xd = M.X1 - M.PAD
    xd -= M.BB_MIN
    items.append(dict(id="apagar", tipo="btn", menu="apagar", x=xd, y=cy - M.BB_H / 2, w=M.BB_MIN, h=M.BB_H, icono="apagar"))
    xd -= M.GAP_DER + M.BB_MIN
    items.append(dict(id="campana", tipo="btn", menu="avisos", x=xd, y=cy - M.BB_H / 2, w=M.BB_MIN, h=M.BB_H,
                      icono="luna" if est.get("dnd") else "campana", badge=est.get("avisos", 0) > 0 and not est.get("dnd")))
    # cápsula: se arma de izquierda a derecha y luego se corre para que termine en xd - gap
    bh = M.CAP_BOTON
    pc = M.Si(8)          # padding de los botones con texto dentro de la cápsula
    ic = M.ICONO_BARRA
    partes = []
    partes.append(("ram", "control", dict(icono="ram", texto=t["ram"]), 2 * pc + ic + M.BB_GAP + medir(t["ram"])))
    if est["bateria"].get("presente"):
        partes.append(("bat", "bateria", dict(bateria=True, texto=t["bat"]),
                       2 * pc + iconos.ancho_bateria(ic) + M.BB_GAP + medir(t["bat"])))
    partes.append(("wifi", "red", dict(icono="wifi" if est["wifi"]["conectado"] else "wifiNo"), M.CAP_BOTON))
    if _hay_app_vpn():     # el botón abre protonvpn-app: sin ella no se muestra
        partes.append(("vpn", "vpn", dict(icono="vpn", apagado=not est["vpn"]), M.CAP_BOTON))
    partes.append(("vol", "audio", dict(icono=icono_volumen(est["volumen"]), texto=t["vol"]),
                   2 * pc + ic + M.BB_GAP + medir(t["vol"])))
    ancho_cap = 2 * M.CAP_PAD + sum(p[3] for p in partes)
    xc = xd - M.GAP_DER - ancho_cap
    items.append(dict(id="cap", tipo="cap", x=xc, y=cy - (bh + 2 * M.CAP_PAD) / 2, w=ancho_cap, h=bh + 2 * M.CAP_PAD))
    xx = xc + M.CAP_PAD
    for id_, menu, kw, w in partes:
        items.append(dict(id=id_, tipo="btn", menu=menu, x=xx, y=cy - bh / 2, w=w, h=bh, **kw))
        xx += w
    # la fila de Lexa (Nudo, ticker, chip, Charla) termina antes de la cápsula: nunca se pisan
    _FIN_FILA[0] = fin_fila_para(xc)
    ch = rect_chip(est)
    if ch:
        items.append(dict(id="musica", tipo="btn", menu="musica", chip=True, x=ch[0], y=ch[1], w=ch[2], h=ch[3]))
    return items


AIRE_FILA = M.Si(12)          # 17: aire mínimo entre el botón Charla y la cápsula de estado
_FIN_FILA = [M.FILA_X + M.FILA_W]


def fin_fila_para(x_capsula):
    """Borde derecho de la fila de Lexa: el del diseño (1322) o, si la cápsula crece (RAM de 2 cifras, 100 %...),
    x de la cápsula menos 17 px."""
    return float(min(M.FILA_X + M.FILA_W, x_capsula - AIRE_FILA))


def fin_fila():
    """Último borde derecho calculado por disposicion() (lo usan el chip, el dibujo y el clic de Charla)."""
    return _FIN_FILA[0]


def rect_chip(est, cr=None):
    """(x, y, w, h) del chip de música dentro de la fila de Lexa, o None si no hay música. Va al final de la fila,
    después del ticker (el botón Oído está justo después del nombre)."""
    if not (est.get("musica") or {}).get("presente"):
        return None
    import voz_isla
    cr = cr or _scratch()
    f = datos_fila(est)
    _ULT[0] = f
    x = voz_isla.geom_grupo(cr, f, M.FILA_X, fin_fila() - M.FILA_X, M.CHIP_W)["chip_x"]
    return (x, M.Y0 + M.BARRA_H / 2 - M.CHIP_H / 2, M.CHIP_W, M.CHIP_H)


def alturas_eq(sonando, t):
    """Alto (0..1) de las 3 barras del ecualizador: laten con el reloj si suena; quietas a .25 si no."""
    if not sonando:
        return [.25, .25, .25]
    return [.3 + .7 * abs(math.sin(t * (4.2 + e * 1.7) + e)) for e in range(3)]


def dibujar_chip(cr, est, t):
    """Chip de música: carátula 28 (radio 7) + 3 barras lav 3x17. Vive dentro de la fila de Lexa (sin cápsula)."""
    ch = rect_chip(est, cr)
    if not ch:
        return
    from . import caratula
    m = est["musica"]
    x, y, w, h = ch
    cy = y + h / 2
    caratula.pintar(cr, x + M.CHIP_PAD_IZQ, cy - M.CHIP_TAPA / 2, M.CHIP_TAPA, M.CHIP_TAPA_R, m.get("tapa") or "", m.get("titulo", ""))
    ex = x + M.CHIP_PAD_IZQ + M.CHIP_TAPA + M.CHIP_GAP
    for i, f in enumerate(alturas_eq(bool(m.get("sonando")), t)):
        bh = M.CHIP_EQ_H * f
        _pastilla(cr, ex + i * (M.CHIP_EQ_W + M.CHIP_EQ_GAP), cy - bh / 2, M.CHIP_EQ_W, bh, M.CHIP_EQ_W / 2)
        cr.set_source_rgba(*C.TEXTO_C)
        cr.fill()


def pieza_en(items, x, y):
    """La pieza clicable (btn) bajo (x, y), o None. Los ws devuelven su celda (clic = ir al workspace)."""
    for it in reversed(items):
        if it["tipo"] in ("btn", "ws") and it["x"] <= x < it["x"] + it["w"] and it["y"] <= y < it["y"] + it["h"]:
            return it
    return None


def centro_x(it):
    return it["x"] + it["w"] / 2


# ------------------------------------------------------------------ pintura
def _pastilla(cr, x, y, w, h, r=None):
    r = h / 2 if r is None else min(r, h / 2, w / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def _pintar_pieza(cr, it, est, ui):
    cy = it["y"] + it["h"] / 2
    if it["tipo"] == "cap":
        return                                    # 2026-11-13: sin cápsula gris detrás de RAM/batería/wifi/volumen (el espacio se conserva)
        _pastilla(cr, it["x"], it["y"], it["w"], it["h"])
        cr.set_source_rgba(*C.CAPSULA)
        cr.fill_preserve()
        cr.clip_preserve()
        cr.set_source_rgba(*C.CAPSULA_BORDE)
        cr.set_line_width(2)
        cr.stroke()
        cr.reset_clip()
        return
    if it["tipo"] == "ws":
        if it["activo"]:
            col, w = C.WS_ACTIVO, M.WS_ACT_W
        else:
            col, w = (C.WS_LLENO if it["ocupado"] else C.WS_VACIO), M.WS_PUNTO
        x = it["x"] + (it["w"] - w) / 2
        _pastilla(cr, x, cy - M.WS_PUNTO / 2, w, M.WS_PUNTO)
        cr.set_source_rgba(*col)
        cr.fill()
        return
    esc = ui.get("escala")
    if esc and esc[0] == it["id"] and esc[1] != 1.0:        # feedback al pulsar: el botón se achica a 0,97 y vuelve
        cr.translate(it["x"] + it["w"] / 2, cy)
        cr.scale(esc[1], esc[1])
        cr.translate(-(it["x"] + it["w"] / 2), -cy)
    # btn: fondo por estado (menú abierto > presionado > hover)
    if est.get("menu") == it.get("menu") and it.get("menu"):
        fondo = C.SEL
    elif ui.get("presionado") == it["id"]:
        fondo = C.PRESS
    elif ui.get("hover") == it["id"]:
        fondo = C.HOVER
    else:
        fondo = None
    if fondo:
        _pastilla(cr, it["x"], it["y"], it["w"], it["h"])
        cr.set_source_rgba(*fondo)
        cr.fill()
    if it.get("chip"):
        return                              # la tapa y el eq se dibujan en la capa viva (dibujar_chip)
    col = C.TEXTO_BARRA if not it.get("apagado") else C.C3
    ic, x = M.ICONO_BARRA, it["x"]
    solo_icono = "texto" not in it
    if it.get("bateria"):
        b = est["bateria"]
        pad = (it["w"] - iconos.ancho_bateria(ic) - M.BB_GAP - texto.medir(cr, it["texto"], M.T_BARRA, 500, False, True)) / 2
        rell = C.OK if b.get("cargando") else (C.PELIGRO if b["pct"] <= 15 else None)
        iconos.dibujar_bateria(cr, x + pad, cy - ic / 2, ic, b["pct"], col, rell)
        texto.dibujar_centrado(cr, it["texto"], x + pad + iconos.ancho_bateria(ic) + M.BB_GAP, cy, M.T_BARRA, col, 500, False, True)
        return
    if it.get("icono"):
        if solo_icono:
            ix = x + (it["w"] - ic) / 2
        else:
            wt = texto.medir(cr, it["texto"], M.T_BARRA, 500, False, True)
            pad = (it["w"] - ic - M.BB_GAP - wt) / 2
            ix = x + pad
        iconos.dibujar(cr, it["icono"], ix, cy - ic / 2, ic, col, trazo=1.3)
        if not solo_icono:
            texto.dibujar_centrado(cr, it["texto"], ix + ic + M.BB_GAP, cy, M.T_BARRA, col, 500, False, True)
    elif not solo_icono:
        texto.dibujar_centrado(cr, it["texto"], x + M.BB_PAD, cy, M.T_BARRA, col, 500, False, True)
    if it.get("badge"):
        bx = it["x"] + it["w"] - M.BADGE_OFF - M.BADGE / 2
        by = it["y"] + M.BADGE_OFF + M.BADGE / 2 - M.Si(2)
        cr.arc(bx, by, M.BADGE / 2 + M.BADGE_BORDE, 0, 2 * math.pi)
        cr.set_source_rgba(*C.VIDRIO_PRUEBA)
        cr.fill()
        cr.arc(bx, by, M.BADGE / 2, 0, 2 * math.pi)
        cr.set_source_rgba(*C.ROJO_APPLE)
        cr.fill()


_ULT = [None]       # último datos_fila: lo usa vozlexa.rect_boton para ubicar el botón en el grupo centrado


def datos_fila(est):
    """Estado para voz_isla.dibujar_fila: Nudo + Lexa Agent + ticker + botón charla (motor existente)."""
    tk = est.get("ticker") or []
    dnd = ticker_dnd(est)
    if dnd:
        tk = [dnd]                  # con No molestar el ticker solo dice cuántos avisos se guardaron
    datos = {}
    if tk:
        datos["proximo_evento"] = tk[0]
        if len(tk) > 1:
            datos["ventana_activa"] = tk[1]
    estado, charla = est.get("estado_lexa", "apagada"), est.get("charla", "off")
    if est.get("oido"):                 # el oído prendido se refleja en el Nudo (respira) y en el punto; el botón Charla es solo del modo charla
        if estado == "apagada":
            estado = "oido"
    return {"estado": estado, "charla": charla, "datos": datos,
            "nivel_mic": est.get("nivel_mic", 0.0),
            "capsula_lexa": (est.get("panel") or {}).get("h", 0) > 1, "oido": bool(est.get("oido")),
            "hay_texto": bool(tk) or bool(est.get("linea_isla") or est.get("ticker_fijo")),
            "chip_w": M.CHIP_W if (est.get("musica") or {}).get("presente") else 0}


# lo que cambia a cada rato y NO afecta a la capa estática (vidrio, botones): no invalida su caché
VOLATIL = ("ticker", "panel", "voz", "estado_lexa", "charla", "ticker_fijo", "linea_isla", "nivel_mic", "musica", "oido")


class _TickerFijo:
    """Con la voz activa el centro de la barra dice una sola cosa (el `tk` de la escena del v4), sin rotar.
    voz_isla.dibujar_fila arma su texto con _textos_rotativos: se reemplaza solo mientras se dibuja la fila."""

    def __init__(self, texto):
        self.texto = texto

    def __enter__(self):
        import voz_isla
        self.mod, self.orig = voz_isla, voz_isla._textos_rotativos
        if self.texto:
            voz_isla._textos_rotativos = lambda estado: [self.texto]

    def __exit__(self, *a):
        self.mod._textos_rotativos = self.orig


class _ReservaChip:
    """El chip de música ocupa el final del ticker: se acota el ancho de cada texto del ticker para que termine (con
    elipsis) antes de `limite` (x absoluta). Reemplaza solo mientras se dibuja la fila el _ticker_item de voz_isla."""

    def __init__(self, limite):
        self.limite = limite

    def __enter__(self):
        import voz_isla
        self.mod, self.orig = voz_isla, voz_isla._ticker_item
        if self.limite is not None:
            orig, lim = self.orig, self.limite
            voz_isla._ticker_item = lambda cr, s, x, base, ancho, alfa: orig(cr, s, x, base, min(ancho, lim - x), alfa)

    def __exit__(self, *a):
        self.mod._ticker_item = self.orig


class Barra:
    """Pinta la barra. Cachea (ImageSurface) todo lo estático (sombra, vidrio, botones) y repinta cada
    cuadro solo la fila de Lexa (Nudo girando, ticker). Funciona sobre cualquier cairo.Context."""

    def __init__(self, prueba=False):
        self.prueba = prueba
        self._capa = None
        self._clave = None
        self._pz, self._pz_ck = None, None      # capa de piezas (botones, cápsula, workspaces), aparte de la forma del panel
        self._alto, self._alto_sucio = M.SUPERFICIE_H, 0
        self._sombra = None     # (pw, ph, cx) de la última sombra calculada
        self._sombra_sf = None  # sombra ya compuesta a tamaño completo para self._sombra_k (evita reescalar la máscara en cada cuadro)
        self._sombra_k = None
        self._items_clave, self._items = None, None    # disposición de la barra: no depende de la forma del panel
        self._fin_clave, self._fin = None, M.FILA_X + M.FILA_W

    def items(self, est, cr=None):
        cr = cr or _scratch()
        return disposicion(est, lambda s: texto.medir(cr, s, M.T_BARRA, 500, False, True))

    def _sombra_compuesta(self, sp):
        """Sombra completa (sin recorte) para la forma de reposo `sp`, cacheada: el `mask` bilineal sobre toda la superficie
        costaba ~19 ms por cuadro y se repetía en cada cuadro de la animación del panel."""
        if self._sombra_k != sp:
            sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, M.SUPERFICIE_W, M.SUPERFICIE_H)
            forma.pintar_sombra(cairo.Context(sf), *sp)
            self._sombra_sf, self._sombra_k = sf, sp
        return self._sombra_sf

    def _capa_pieza(self, est, est_sin, ui, cr_medida):
        """Capa con solo las piezas de la barra (botones, cápsula, workspaces): no depende de la forma del panel, así que
        no se repinta mientras el panel se anima (antes se rehacía entera, 1920 x 1014, en cada cuadro)."""
        # hay_texto mueve el chip de música (su fondo de hover / menú abierto vive en esta capa) aunque ticker sea volátil
        ck = repr((bool((est.get("musica") or {}).get("presente")), datos_fila(est)["hay_texto"], sorted(est_sin.items(), key=lambda kv: kv[0]), sorted(ui.items())))
        if ck != self._items_clave or self._pz is None:
            self._items, self._items_clave = self.items(est, cr_medida), ck
            self._pz = cairo.ImageSurface(cairo.FORMAT_ARGB32, M.SUPERFICIE_W, M.ALTO_PIEZAS)
            cr = cairo.Context(self._pz)
            for it in self._items:
                if it["id"] == ui.get("_aparte"):      # el botón pulsado se pinta en la capa viva (escala por cuadro)
                    continue
                cr.save()
                _pintar_pieza(cr, it, est, ui)
                cr.restore()
            self._pz_ck = ck
        return self._pz

    def _capa_estatica(self, est, ui, pw, ph, cx, animando):
        if animando and self._sombra:
            sp = self._sombra
        else:
            sp = (round(pw), round(ph), round(cx))
            self._sombra = sp
        est_sin = {k: v for k, v in est.items() if k not in VOLATIL}
        clave = repr((bool((est.get("musica") or {}).get("presente")), datos_fila(est)["hay_texto"], sorted(est_sin.items(), key=lambda kv: kv[0]), sorted(ui.items()), round(pw, 1), round(ph, 1), round(cx, 1), sp))
        if clave != self._clave:
            if self._capa is None:
                self._capa = cairo.ImageSurface(cairo.FORMAT_ARGB32, M.SUPERFICIE_W, M.SUPERFICIE_H)
            sf = self._capa
            cr = cairo.Context(sf)
            # solo se rehacen las filas que pueden tener sombra o vidrio (barra + panel + sombra); lo de abajo queda transparente
            hr = min(M.SUPERFICIE_H, -(-int(M.YB + max(ph, sp[1]) + M.SOMBRA_H + 4) // 32) * 32)
            hlimpio = max(hr, self._alto_sucio)
            cr.save()
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.rectangle(0, 0, M.SUPERFICIE_W, hlimpio)
            cr.fill()
            cr.restore()
            self._alto_sucio = hr
            self._alto = hr
            # la sombra solo va FUERA de la forma: así no oscurece el vidrio ni el desenfoque de Hyprland
            cr.save()
            forma.camino(cr, pw, ph, cx)      # (camino empieza un trazado nuevo: el rectángulo va después)
            cr.rectangle(0, 0, M.SUPERFICIE_W, hr)
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.clip()
            cr.set_source_surface(self._sombra_compuesta(sp), 0, 0)
            cr.paint()
            cr.restore()
            forma.pintar_vidrio(cr, pw, ph, cx, self.prueba)
            # las piezas van en su propia capa (cambia solo con est/ui, no con la forma del panel)
            cr.set_source_surface(self._capa_pieza(est, est_sin, ui, cr), 0, 0)
            cr.rectangle(0, 0, M.SUPERFICIE_W, M.ALTO_PIEZAS)
            cr.fill()
            self._clave = clave
        return self._capa

    def dibujar(self, cr, est, t=0.0, ui=None, pw=M.PW0, ph=0.0, cx=M.CX, animando=False, contenido=None):
        """Un cuadro completo sobre cr (superficie 1920 x 1014, fondo transparente). `contenido(cr, cx, pw, ph)`
        pinta lo que va dentro del panel (avisos, menús) encima del vidrio."""
        import voz_isla
        ui = ui or {}
        esc = ui.get("escala")
        pulsado = esc is not None and esc[1] != 1.0
        if "escala" in ui:
            # la escala cambia en cada cuadro del pulso: fuera de la clave de las capas (si no, se rehacían enteras en cada
            # cuadro, justo mientras se abre el menú); el botón pulsado se saca de la capa y se pinta aparte, abajo
            ui = {k: v for k, v in ui.items() if k != "escala"}
            if pulsado:
                ui["_aparte"] = esc[0]
        capa = self._capa_estatica(est, ui, pw, ph, cx, animando)
        if self._fin_clave != self._clave:              # capa cacheada: el fin de la fila es el de esa disposición
            self._fin_clave, self._fin = self._clave, fin_fila()
        _FIN_FILA[0] = self._fin
        cr.save()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(capa, 0, 0)
        cr.rectangle(0, 0, M.SUPERFICIE_W, self._alto)      # el resto de la capa está vacío
        cr.fill()
        cr.restore()
        if pulsado:
            it = next((i for i in (self._items or ()) if i["id"] == esc[0]), None)
            if it is not None:
                cr.save()
                _pintar_pieza(cr, it, est, dict(ui, escala=esc))
                cr.restore()
        _ULT[0] = datos_fila(est)
        ch = rect_chip(est, cr)
        with _TickerFijo(est.get("linea_isla") or est.get("ticker_fijo")), _ReservaChip(ch[0] - voz_isla.S(12) if ch else None):
            voz_isla.dibujar_fila(cr, datos_fila(est), t, ox=M.FILA_X, oy=M.Y0, ancho=fin_fila() - M.FILA_X, alto=M.BARRA_H)
        if ch:
            dibujar_chip(cr, est, t)
        if contenido is not None and ph >= 1:
            contenido(cr, cx, pw, ph)


_SCRATCH = []


def _scratch():
    if not _SCRATCH:
        _SCRATCH.append(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8)))
    return _SCRATCH[0]


def render_png(ruta, est, t=1.0, ui=None, pw=M.PW0, ph=0.0, cx=M.CX, prueba=True, alto=None, contenido=None):
    """Renderiza la barra a PNG con cairo puro. Devuelve la superficie. Sin GTK, sin pantalla."""
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, M.SUPERFICIE_W, alto or M.SUPERFICIE_H)
    cr = cairo.Context(sf)
    Barra(prueba).dibujar(cr, est, t, ui, pw, ph, cx, contenido=contenido)
    sf.write_to_png(ruta)
    return sf
