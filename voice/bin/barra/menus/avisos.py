"""Menú Avisos (historial): una tarjeta por app al estilo macOS (hasta 3 avisos cada una), borrar el grupo con su x, "Borrar todo" y el interruptor de No molestar. Cairo puro: la ventana solo llama a construir() / dibujar()
y a zona_en(). Ancho 536 (v4: 380 × K); el alto lo mide el layout (tope 875 con scroll dentro)."""
import math
import time

from .. import apps_indice as AI, colores as C, estado as E, iconos, medidas as M, widgets as W
from ..avisos import historial as H, vista as V

Si = M.Si
ANCHO = Si(380)                 # 536
PAD_X, PAD_ARRIBA, PAD_ABAJO, GAP = Si(16), Si(14), Si(16), Si(12)      # 23, 20, 23, 17
FILA_H, FILA_R, FILA_ICONO = Si(40), Si(10), Si(28)                      # 56, 14, 40
SW_W, SW_H, SW_PERILLA = Si(38), Si(22), Si(18)                          # 54, 31, 25
BTN_CHICO = Si(28)                                                       # 40
CARD_R, CARD_PAD, CARD_ICONO, CARD_GAP = Si(14), Si(10), Si(34), Si(6)               # tarjeta estilo macOS
DESLIZ = 24                                                              # px que se corre al borrar
VACIO_H = Si(70)
T_TIT, T_SEC, T_HORA, T_GRUPO, T_HDR = Si(14), Si(13), Si(12), Si(12), Si(15)    # 20, 18, 17, 17, 21


def hora_fila(e, ahora):
    t = time.localtime(e["ts"])
    n = time.localtime(ahora)
    if (t.tm_year, t.tm_yday) == (n.tm_year, n.tm_yday) or (n.tm_yday - t.tm_yday == 1 and t.tm_year == n.tm_year):
        return f"{t.tm_hour:02d}:{t.tm_min:02d}"
    return f"{t.tm_mday} {E.MESES[t.tm_mon - 1]}"


class Menu:
    def __init__(self, pw, ph, ctx):
        self.pw, self.ph, self.c = pw, ph, ctx

    @property
    def scroll_max(self):
        return max(0, self.c["total"] - self.c["vis"])

    def zonas(self, cx=M.CX, scroll=0):
        """Zonas en pantalla, de la más a la menos prioritaria: borrar_todo, dnd, borrar (por fila), fila."""
        ox, oy = cx - self.pw / 2, M.YB
        z = []
        for tipo, clave in (("borrar_todo", "borrar_todo"), ("dnd", "dnd_zona")):
            r = self.c.get(clave)
            if r:
                z.append({"tipo": tipo, "id": None, "rect": (ox + r[0], oy + r[1], r[2], r[3])})
        top, bot = self.c["y_lista"], self.c["y_lista"] + self.c["vis"]
        s = min(max(0, scroll), self.scroll_max)
        for f in self.c["filas"]:
            y = f["y"] - s
            if y + f["h"] <= top or y >= bot:
                continue
            cy0, cy1 = max(y, top), min(y + f["h"], bot)
            bx = self.pw - PAD_X - CARD_PAD - Si(26)
            hy1 = min(cy1, y + CARD_PAD + Si(28))                       # la x del grupo vive en el encabezado de la tarjeta
            if hy1 > cy0:
                z.append({"tipo": "borrar_grupo", "id": f["e"]["id"], "ids": f["ids"], "rect": (ox + bx, oy + cy0, Si(26), hy1 - cy0)})
            z.append({"tipo": "fila", "id": f["e"]["id"], "ids": f["ids"], "rect": (ox + PAD_X, oy + cy0, self.pw - 2 * PAD_X, cy1 - cy0)})
        return z

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        pw = self.pw if pw is None else pw
        ph = self.ph if ph is None else ph
        c = self.c
        cr.save()
        cr.rectangle(cx - pw / 2, M.YB, pw, ph)
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        V._con_entrada(cr, prog, 0, lambda: _cabecera(cr, self, ui))
        V._con_entrada(cr, prog, 1, lambda: _fila_dnd(cr, self))
        # lista con scroll dentro de su ventana
        cr.save()
        cr.rectangle(0, c["y_lista"], self.pw, c["vis"])
        cr.clip()
        s = min(max(0, ui.get("scroll", 0)), self.scroll_max)
        if not c["filas"] and not c["grupos"]:
            V._con_entrada(cr, prog, 2, lambda: _vacio(cr, self))
        for g in c["grupos"]:
            gy = g["y"] - s
            V._con_entrada(cr, prog, 2, lambda g=g, gy=gy: V._poner_t(cr, g["nombre"], PAD_X + Si(4), gy, T_GRUPO, C.C3, 600, self.pw))
        for i, f in enumerate(c["filas"]):
            y = f["y"] - s
            if y + f["h"] < c["y_lista"] or y > c["y_lista"] + c["vis"]:
                continue
            borr = max([ui.get("borrando", {}).get(i, 0.0) for i in f["ids"]] or [0.0])
            V._con_entrada(cr, prog, 3 + min(i, 6), lambda f=f, y=y, borr=borr: _fila(cr, self, f, y, borr, ui))
        cr.restore()
        cr.restore()


def _cabecera(cr, m, ui):
    c = m.c
    V._poner_t(cr, "Avisos", PAD_X, c["y_hdr"], T_HDR, C.TEXTO_C, 600, m.pw)
    if c.get("borrar_todo"):
        x, y, w, h = c["borrar_todo"]
        px = V.T_CUERPO
        th = V._medir_t(cr, "Borrar todo", px, 500, 10 ** 4)[1]
        V._poner_t(cr, "Borrar todo", x + V.BTN_PAD, y + (h - th) / 2, px, C.TEXTO_C if ui.get("hover") == "borrar_todo" else C.C2, 500, w)


def _fila_dnd(cr, m):
    c = m.c
    y = c["y_dnd"]
    W.tarjeta(cr, PAD_X, y, m.pw - 2 * PAD_X, FILA_H, CARD_R)          # misma tarjeta de vidrio que los avisos
    x = PAD_X + Si(8)
    cr.new_path()
    cr.arc(x + FILA_ICONO / 2, y + FILA_H / 2, FILA_ICONO / 2, 0, 2 * math.pi)
    cr.set_source_rgba(*(C.con_alfa((1, 1, 1), .22) if c["dnd"] else C.RELLENO))
    cr.fill()
    s = Si(14)
    iconos.dibujar(cr, "luna", x + (FILA_ICONO - s) / 2, y + (FILA_H - s) / 2, s, C.TEXTO_C)
    xt = x + FILA_ICONO + V.ICONO_GAP
    V._poner_t(cr, "No molestar", xt, y + Si(5), T_TIT, C.TEXTO_C, 600, m.pw - xt - SW_W - 2 * PAD_X)
    sub = c["sub_dnd"]
    V._poner_t(cr, sub, xt, y + Si(5) + Si(17), T_SEC, C.C3, 400, m.pw - xt - SW_W - 2 * PAD_X)
    sx, sy, sw, sh = c["dnd_rect"]
    W.sw(cr, sx, sy, c["dnd"], sw, sh)


def _vacio(cr, m):
    c = m.c
    w = V._medir_t(cr, "Sin avisos", T_TIT, 400, m.pw)[0]
    V._poner_t(cr, "Sin avisos", (m.pw - w) / 2, c["y_lista"] + (VACIO_H - Si(20)) / 2 - Si(4), T_TIT, C.C3, 400, m.pw)


def _icono_app(cr, e, x, y, d):
    """Logo de la app en squircle macOS (cacheado en apps_indice: acá solo se pinta la superficie)."""
    V.pintar_logo(cr, AI.icono_de_app(e["app"], e["icono"]), x, y, d)


def _fila(cr, m, f, y, borr, ui):
    """Tarjeta de una app (estilo macOS): encabezado con icono, app, hora y x; debajo hasta 3 avisos y '+N más'."""
    e = f["e"]
    cr.save()
    cr.translate(DESLIZ * borr, 0)
    cr.push_group()
    hov = ui.get("hover_fila") == e["id"]
    cw = m.pw - 2 * PAD_X
    V._rect_redondo(cr, PAD_X, y, cw, f["h"], CARD_R, C.con_alfa((1, 1, 1), .10 if hov else .065))
    W.filete_in(cr, PAD_X, y, cw, f["h"], CARD_R)
    x0 = PAD_X + CARD_PAD
    d = Si(26)
    _icono_app(cr, e, x0, y + CARD_PAD, d)
    xt = x0 + d + Si(9)
    ah = f["ah"]
    ya = y + CARD_PAD + (d - ah) / 2
    f = dict(f, app=(f["app"][:1].upper() + f["app"][1:]) if f["app"].islower() else f["app"])
    anc = f["tw"]
    wa = V._medir_t(cr, f["app"], T_HORA, 600, anc - Si(70))[0]
    V._poner_t(cr, f["app"], xt, ya, T_HORA, C.C2, 600, anc - Si(70))
    if f["no_leido"]:
        cr.new_path()
        cr.arc(xt + wa + Si(8), ya + ah / 2, Si(3), 0, 2 * math.pi)
        cr.set_source_rgba(*C.TEXTO_C)
        cr.fill()
    xr = PAD_X + cw - CARD_PAD
    if hov:
        iconos.dibujar(cr, "x", xr - Si(14), ya + (ah - Si(14)) / 2, Si(14), C.C2)
    else:
        wh = V._medir_t(cr, f["hora"], T_HORA, 400, 10 ** 4)[0]
        V._poner_t(cr, f["hora"], xr - wh, ya, T_HORA, C.C3, 400, wh + 4, 1, None, True)
    yy = y + CARD_PAD + d + Si(8)
    for k, en in enumerate(f["entradas"]):
        if k:
            cr.rectangle(x0, yy - Si(4), cw - 2 * CARD_PAD, 1)
            cr.set_source_rgba(*C.FILETE)
            cr.fill()
        if en["titulo"]:
            V._poner_t(cr, en["titulo"], x0, yy, T_TIT, C.TEXTO_C, 600, cw - 2 * CARD_PAD)
        yy += en["th"]
        if en["cuerpo"]:
            V._poner_t(cr, en["cuerpo"], x0, yy + Si(1), T_SEC, C.C2, 400, cw - 2 * CARD_PAD, en["lineas"], f["lh"])
            yy += Si(1) + en["bh"]
        yy += Si(8)
    if f["mas"]:
        V._poner_t(cr, f"+{f['mas']} más", x0, yy - Si(2), T_HORA, C.C3, 500, cw - 2 * CARD_PAD)
    cr.pop_group_to_source()
    cr.paint_with_alpha(max(0.0, 1.0 - borr))
    cr.restore()


def construir(items, dnd=False, silenciados=0, ahora=None, cr=None):
    """Mide el menú. items: entradas del historial (cualquier orden). Devuelve Menu con pw=536 y ph medido."""
    cr = cr or V._scratch()
    ahora = time.time() if ahora is None else ahora
    c = {"dnd": bool(dnd)}
    y = PAD_ARRIBA
    c["y_hdr"] = y
    hh = V._medir_t(cr, "Avisos", T_HDR, 600, ANCHO)[1]
    bw = V._medir_t(cr, "Borrar todo", V.T_CUERPO, 600, 10 ** 4)[0] + 2 * V.BTN_PAD
    cab_h = max(hh, BTN_CHICO)
    c["y_hdr"] = y + (cab_h - hh) / 2
    c["borrar_todo"] = (ANCHO - PAD_X - bw, y, bw, BTN_CHICO) if items else None
    y += cab_h + GAP
    c["y_dnd"] = y
    c["dnd_rect"] = (ANCHO - PAD_X - Si(10) - SW_W, y + (FILA_H - SW_H) / 2, SW_W, SW_H)
    c["sub_dnd"] = (f"{silenciados} aviso{'' if silenciados == 1 else 's'} guardado{'' if silenciados == 1 else 's'}"
                    if dnd else "Los avisos van solo al historial")
    y += FILA_H + GAP
    c["y_lista"] = y
    c["grupos"], c["filas"] = [], []
    yy = 0.0
    grupos = {}
    for e in sorted(items, key=lambda e: (e["ts"], e["id"]), reverse=True):
        grupos.setdefault(e["app"] or "Aviso", []).append(e)
    tw = ANCHO - 2 * PAD_X - 2 * CARD_PAD
    lh = int(T_SEC * 1.3)
    for app, lst in grupos.items():           # el grupo con el aviso más nuevo va primero (dict conserva ese orden)
        ah = V._medir_t(cr, app, T_HORA, 600, tw)[1]
        entradas = []
        for k, e in enumerate(lst[:3]):
            titulo = AI.limpiar_markdown(e["titulo"]) or AI.limpiar_markdown(e["app"]) or "Aviso"
            cuerpo = AI.limpiar_markdown(e["cuerpo"])
            dup = k > 0 and titulo == entradas[-1].get("titulo_real")      # mismo título que el aviso de arriba: se muestra solo el cuerpo
            th = 0 if dup else V._medir_t(cr, titulo, T_TIT, 600, tw)[1]
            lineas = 2 if (k == 0 or dup) else 1
            bh = V._medir_t(cr, cuerpo, T_SEC, 400, tw, lineas, lh)[1] if cuerpo else 0
            entradas.append({"titulo": "" if dup else titulo, "titulo_real": titulo, "cuerpo": cuerpo, "th": th, "bh": bh, "lineas": lineas})
        mas = len(lst) - len(entradas)
        h = 2 * CARD_PAD + Si(26) + Si(8)
        for en in entradas:
            h += en["th"] + (Si(1) + en["bh"] if en["cuerpo"] else 0) + Si(8)
        h = int(math.ceil(h - Si(8) + (Si(14) if mas else 0) + Si(2)))
        e0 = dict(lst[0], titulo=entradas[0]["titulo"])
        c["filas"].append({"e": e0, "ids": [e["id"] for e in lst], "y": c["y_lista"] + yy, "h": h, "ah": ah, "tw": tw - Si(35),
                           "lh": lh, "app": app, "entradas": entradas, "mas": mas, "hora": hora_fila(lst[0], ahora),
                           "no_leido": any(not e["leido"] for e in lst)})
        yy += h + CARD_GAP
    total = yy if yy else VACIO_H
    max_vis = M.PH_MAX - c["y_lista"] - PAD_ABAJO
    vis = min(total, max_vis)
    c["total"], c["vis"] = total, vis
    ph = int(math.ceil(c["y_lista"] + vis + PAD_ABAJO))
    m = Menu(ANCHO, min(M.PH_MAX, ph), c)
    c["dnd_zona"] = (PAD_X, c["y_dnd"], ANCHO - 2 * PAD_X, FILA_H)     # toda la fila de No molestar es clicable
    return m
