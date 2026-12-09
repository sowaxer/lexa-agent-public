"""Escenas de aviso del v4 (corto / largo / con botones / pila / pila abierta) dibujadas con Cairo puro y el motor
de la barra (medidas, colores, texto, iconos, forma). Sin GTK: la ventana solo llama a dibujar() y a zona_en().

Coordenadas: las tarjetas se miden y dibujan en el espacio local del panel (0,0 = esquina sup. izq. bajo la barra).
`dibujar(cr, cx, pw, ph, ...)` lo coloca centrado en cx y lo recorta al panel actual (que el resorte va agrandando)."""
import math
import re

import cairo

from .. import colores as C, iconos, medidas as M, texto

Si = M.Si
ANCHOS = {"corto": Si(420), "largo": Si(480), "botones": Si(460), "pila": Si(460), "pila_abierta": Si(460)}  # 593/678/649/649/649
PAD = Si(20)              # 28: padding de la tarjeta suelta
PAD_PANEL = Si(12)        # 17: aire del panel alrededor de una tarjeta con fondo (pila)
ICONO_C = Si(28)          # 40: círculo del icono
ICONO_GAP = Si(12)        # 17
T_TIT, T_CUERPO, T_APP = Si(15), Si(14), Si(12)    # 21, 20, 17
LH_CUERPO = Si(20)        # 28: interlínea del cuerpo
LABIO, LABIO_GAP = Si(6), Si(6)                     # 8 de asomo por labio (9 con el borde) / aire
BARRA_H, BTN_H, BTN_PAD, BTN_GAP, BTN_MIN = Si(2), Si(32), Si(14), Si(8), Si(60)   # 3, 45, 20, 11, 85
R_CARD = Si(14)           # 20
MAX_ABIERTA = 4
LABIOS = (C.con_alfa(C.CARD_AVISO[:3], .70), C.con_alfa(C.CARD_AVISO[:3], .45))


# ------------------------------------------------------------------ texto (Pango, con respaldo)
def _lay(cr, s, px, peso, ancho, lineas=1, lh=None, mono=False):
    lo = texto.layout(cr, s, px, peso, mono, False, ancho, elipsis=True)
    if lo is None:
        return None
    if lh and lineas > 1:
        nat = lo.get_size()[1] / max(1, lo.get_line_count()) / texto.Pango.SCALE
        lo.set_line_spacing(lh / max(1.0, nat))
    lo.set_height(-int(lineas))
    return lo


_MEMO_MT = {}


def _medir_t(cr, s, px, peso, ancho, lineas=1, lh=None):
    """(ancho, alto) que ocupa el texto con ese tope de renglones. Memoizado (se pedía en cada cuadro)."""
    if not texto._isla._sin_escala(cr):     # escalado: sin memo (el hinting puede cambiar la medida)
        return _medir_t_(cr, s, px, peso, ancho, lineas, lh)
    k = (s, px, peso, ancho, lineas, lh)
    v = _MEMO_MT.get(k)
    if v is None:
        if len(_MEMO_MT) > 4000:
            _MEMO_MT.clear()
        v = _MEMO_MT[k] = _medir_t_(cr, s, px, peso, ancho, lineas, lh)
    return v


def _medir_t_(cr, s, px, peso, ancho, lineas=1, lh=None):
    lo = _lay(cr, s, px, peso, ancho, lineas, lh)
    if lo is None:
        return min(ancho, len(s) * px * .5), px * 1.25 * (1 if lineas == 1 else min(lineas, 1 + len(s) * px * .5 // max(1, ancho)))
    return lo.get_pixel_size()


def _poner_t(cr, s, x, y, px, col, peso, ancho, lineas=1, lh=None, mono=False):
    lo = _lay(cr, s, px, peso, ancho, lineas, lh, mono)
    cr.save()
    cr.new_path()
    cr.set_source_rgba(*col)
    if lo is None:                               # sin Pango: API "toy", una línea cortada a lo bruto
        cr.select_font_face("sans", 0, 1 if peso >= 600 else 0)
        cr.set_font_size(px)
        cr.move_to(x, y + px * .9)
        cr.show_text(s[:max(1, int(ancho / (px * .5)))])
    else:
        cr.move_to(x, y)
        texto.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()


# ------------------------------------------------------------------ resumen "Hoy" como tabla (sin viñetas ni texto corrido)
_SECCIONES_HOY = ("Agenda", "Tareas", "Inbox")
_RE_AG = re.compile(r"^(\d{1,2}:\d{2})\s+(.*?)(?:\s*\((en [^()]*)\))?$")
FILA_T, SEC_T, TAB_HORA = Si(24), Si(30), Si(56)


def tabla_hoy(cuerpo):
    """Cuerpo de flow-lexa hoy -> filas [("txt"|"sec"|"fila", c1, c2, c3)], o None si no tiene esa forma."""
    ls = [l.strip() for l in str(cuerpo or "").split("\n")]
    if not any(l == "Agenda" for l in ls) or not any(l in ("Tareas", "Inbox") for l in ls):
        return None
    filas, sec = [], None
    for l in ls:
        if not l:
            continue
        if l in _SECCIONES_HOY:
            sec = l
            filas.append(("sec", l, "", ""))
        elif sec is None:
            filas.append(("txt", l, "", ""))
        elif sec == "Agenda" and _RE_AG.match(l):
            h, t, cu = _RE_AG.match(l).groups()
            lugar = ""
            t, _, lugar = t.partition(" · ")
            filas.append(("fila", h, " ".join(t.split()), (cu or lugar).removeprefix("en ")))
        elif l.startswith("- "):
            t, _, extra = l[2:].partition(" · ")
            filas.append(("fila", "", t, extra))
        else:
            filas.append(("txt", l, "", ""))
    return filas


# ids de avisos con el cuerpo desplegado ("Ver más"); lo alterna la app al hacer clic en la zona "mas"
EXPANDIDOS = set()
LINEAS_MAX = 12


def alternar_expandido(id_):
    EXPANDIDOS.symmetric_difference_update({id_})
    return id_ in EXPANDIDOS


# ------------------------------------------------------------------ geometría de una tarjeta
def geometria_tarjeta(cr, a, w, con_barra=True):
    """Mide una tarjeta de ancho w (px). Devuelve dict con alto `h` y la posición de cada pieza (coordenadas locales
    a la tarjeta). El tipo sale del propio aviso (corto / largo / botones)."""
    tipo = a["tipo"]
    xt = PAD + ICONO_C + ICONO_GAP                 # columna de texto
    tw = w - xt - PAD
    g = {"tipo": tipo, "w": w, "xt": xt, "tw": tw, "hdr": None, "barra": None, "botones": [], "cuerpo": None, "tabla": None}
    y = PAD
    if tipo != "corto":
        g["hdr"] = (xt, y, (a["app"] or "Aviso"))
        y += _medir_t(cr, "Ag", T_APP, 400, tw)[1] + Si(4)
    th = _medir_t(cr, a["titulo"] or " ", T_TIT, 600, tw)[1]
    g["tit"] = (xt, y, a["titulo"])
    y += th
    cuerpo = a["cuerpo"]
    filas_hoy = tabla_hoy(cuerpo) if tipo != "corto" else None
    if filas_hoy:
        y += Si(6)
        g["tabla"] = (xt, y, filas_hoy)
        y += sum(SEC_T if f[0] == "sec" else FILA_T for f in filas_hoy)
        cuerpo = None
    if cuerpo:
        lineas = 1 if tipo == "corto" else (3 if tipo == "largo" else 2)
        y += Si(3)
        abierto = tipo == "largo" and a.get("id") in EXPANDIDOS
        if abierto:
            lineas = LINEAS_MAX
        bh = _medir_t(cr, cuerpo, T_CUERPO, 400, tw, lineas, LH_CUERPO)[1]
        g["cuerpo"] = (xt, y, cuerpo, lineas)
        y += bh
        if tipo == "largo" and (abierto or _medir_t(cr, cuerpo, T_CUERPO, 400, tw, LINEAS_MAX, LH_CUERPO)[1] > bh + 1):
            y += Si(6)
            et = "Ver menos" if abierto else "Ver más"
            mw = _medir_t(cr, et, T_APP, 600, 10 ** 4)[0]
            g["mas"] = {"rect": (xt, y, mw + Si(8), Si(18)), "texto": et}      # texto lav, sin caja (v4 .btn-txt)
            y += Si(18)
    if tipo == "botones":
        y += Si(12)
        x = xt
        for clave, etiqueta in a["acciones"]:
            if clave == "default":
                continue
            bw = max(BTN_MIN, _medir_t(cr, etiqueta, T_CUERPO, 600, 10 ** 4)[0] + 2 * BTN_PAD)
            if x + bw > w - PAD and g["botones"]:
                break                               # no caben más: se omiten (máx. 3 y siempre en una fila)
            g["botones"].append({"rect": (x, y, bw, BTN_H), "clave": clave, "texto": etiqueta, "prim": not g["botones"]})
            x += bw + BTN_GAP
        y += BTN_H
    if tipo == "largo" and con_barra and a.get("dur"):
        y += Si(10)
        g["barra"] = (xt, y, tw, BARRA_H)
        y += BARRA_H
    h = y + PAD
    if tipo == "corto":
        h = max(h, 2 * PAD + ICONO_C)
        g["icono"] = (PAD, (h - ICONO_C) / 2)       # corto: icono centrado en altura
    else:
        g["icono"] = (PAD, PAD)
    if tipo == "corto" and not cuerpo:
        g["tit"] = (xt, (h - th) / 2, a["titulo"])    # sin cuerpo: el título queda a la altura del icono
    g["h"] = int(math.ceil(h))
    return g


# ------------------------------------------------------------------ escena
class Escena:
    def __init__(self, tipo, avisos, pw, ph, tarjetas, extra=None):
        self.tipo, self.avisos, self.pw, self.ph = tipo, avisos, pw, ph
        self.tarjetas = tarjetas                    # [{x, y, w, h, g, a, fondo}]
        self.extra = extra or {}                    # labios, cerrar_todo

    def zonas(self, cx=M.CX):
        """Zonas clicables en pantalla, de la más prioritaria a la menos: botones, cerrar todo, tarjetas, pila."""
        ox, oy = cx - self.pw / 2, M.YB
        z = []
        for t in self.tarjetas:
            if t["g"].get("mas"):
                x, y, w, h = t["g"]["mas"]["rect"]
                z.append({"tipo": "mas", "id": t["a"]["id"], "clave": None, "rect": (ox + t["x"] + x, oy + t["y"] + y, w, h)})
            for b in t["g"]["botones"]:
                x, y, w, h = b["rect"]
                z.append({"tipo": "boton", "id": t["a"]["id"], "clave": b["clave"], "rect": (ox + t["x"] + x, oy + t["y"] + y, w, h)})
        if self.extra.get("cerrar_todo"):
            x, y, w, h = self.extra["cerrar_todo"]
            z.append({"tipo": "cerrar_todo", "id": None, "clave": None, "rect": (ox + x, oy + y, w, h)})
        for t in self.tarjetas:
            tipo = "pila" if self.tipo == "pila" else "tarjeta"
            z.append({"tipo": tipo, "id": t["a"]["id"], "clave": None, "rect": (ox + t["x"], oy + t["y"], t["w"], t["h"])})
        if self.tipo == "pila":
            z.append({"tipo": "pila", "id": None, "clave": None, "rect": (ox, oy, self.pw, self.ph)})   # los labios
        return z

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        """prog: segundos desde que el contenido empezó a entrar (cada bloque 40 ms después del anterior)."""
        ui = ui or {}
        pw = self.pw if pw is None else pw
        ph = self.ph if ph is None else ph
        cr.save()
        cr.rectangle(cx - pw / 2, M.YB, pw, ph)
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        for i, lab in enumerate(self.extra.get("labios", [])):
            _con_entrada(cr, prog, 0, lambda lab=lab, i=i: _rect_redondo(cr, *lab["rect"], R_CARD, LABIOS[i]))
        for n, t in enumerate(self.tarjetas):
            cr.save()
            cr.translate(t["x"], t["y"])
            _pintar_tarjeta(cr, t, n, prog, ui)
            cr.restore()
        if self.extra.get("cerrar_todo"):
            x, y, w, h = self.extra["cerrar_todo"]
            _con_entrada(cr, prog, 1 + min(len(self.tarjetas), 6), lambda: _boton(cr, x, y, w, h, "Cerrar todo", False, ui.get("hover") == "cerrar_todo"))
        cr.restore()


def _ease(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def _con_entrada(cr, prog, i, fn):
    """Opacidad 0→1 y 8 px hacia arriba, 300 ms; el bloque i arranca 40 ms después del anterior."""
    e = _ease((prog - 0.04 * i) / 0.3)
    if e <= 0:
        return
    if e >= 1:
        fn()
        return
    cr.save()
    cr.translate(0, Si(6) * (1 - e))
    cr.push_group()
    fn()
    cr.pop_group_to_source()
    cr.paint_with_alpha(e)
    cr.restore()


def _rect_redondo(cr, x, y, w, h, r, col):
    r = min(r, h / 2, w / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()
    cr.set_source_rgba(*col)
    cr.fill()


def _boton(cr, x, y, w, h, etiqueta, prim, hover=False):
    """`btn` del v4: el primero (prim) relleno claro con texto invertido; los demás con relleno suave."""
    from .. import widgets as _W
    r = _W.R_SEL
    if prim:
        _W.claro(cr, x, y, w, h, r, .20)
    else:
        _rect_redondo(cr, x, y, w, h, r, C.RELLENO)
    if hover:
        _rect_redondo(cr, x, y, w, h, r, C.con_alfa((1, 1, 1), .06) if prim else C.HOVER)
    tw, th = _medir_t(cr, etiqueta, T_CUERPO, 600, 10 ** 4)
    _poner_t(cr, etiqueta, x + (w - tw) / 2, y + (h - th) / 2, T_CUERPO, C.SOBRE_CLARO if prim else C.TEXTO_C, 600, w)


def pintar_logo(cr, sf, x, y, d):
    """Pinta una superficie de icono (cuadrada) a d px lógicos en (x, y). El icono ya viene con el margen del squircle
    (86 %), así que se agranda un poco para que el cuerpo mida ~d."""
    if sf is None:
        return
    k = d / (sf.get_width() * .86)
    o = (d - sf.get_width() * k) / 2
    cr.save()
    cr.translate(x + o, y + o)
    cr.scale(k, k)
    cr.set_source_surface(sf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    cr.paint()
    cr.restore()


def _icono_aviso(cr, x, y, urgencia, app="", icono=""):
    """Logo de la app que mandó el aviso (squircle macOS, cacheado). Si algo falla, el glifo de antes."""
    try:
        from .. import apps_indice as AI
        sf = AI.icono_de_app(app, icono)
    except Exception:
        sf = None
    if sf is not None:
        pintar_logo(cr, sf, x, y, ICONO_C)
        if urgencia == 2:                               # crítico: punto rojo suave en la esquina, como un badge
            cr.new_path()
            cr.arc(x + ICONO_C - Si(3), y + Si(3), Si(5), 0, 2 * math.pi)
            cr.set_source_rgba(*C.PELIGRO)
            cr.fill()
        return
    col, glifo = C.de_app(app, icono)
    if urgencia == 2:
        col = C.PELIGRO
    _rect_redondo(cr, x, y, ICONO_C, ICONO_C, Si(9), C.con_alfa((1, 1, 1), .10))
    s = Si(14)
    iconos.dibujar(cr, glifo, x + (ICONO_C - s) / 2, y + (ICONO_C - s) / 2, s, col)


def _pintar_tarjeta(cr, t, n, prog, ui):
    g, a = t["g"], t["a"]
    if t.get("fondo"):
        _rect_redondo(cr, 0, 0, t["w"], t["h"], R_CARD, C.CARD_AVISO)
    ix, iy = g["icono"]
    _con_entrada(cr, prog, 0, lambda: _icono_aviso(cr, ix, iy, a.get("urgencia", 1), a.get("app", ""), a.get("icono", "")))
    if g["hdr"]:
        x, y, s = g["hdr"]
        _con_entrada(cr, prog, 0, lambda: _poner_t(cr, s, x, y, T_APP, C.C3, 400, g["tw"]))
    x, y, s = g["tit"]
    _con_entrada(cr, prog, 0, lambda: _poner_t(cr, s, x, y, T_TIT, C.TEXTO_C, 600, g["tw"]))
    if g["cuerpo"]:
        x, y, s, lineas = g["cuerpo"]
        _con_entrada(cr, prog, 1, lambda: _poner_t(cr, s, x, y, T_CUERPO, C.C2, 400, g["tw"], lineas, LH_CUERPO))
    if g.get("tabla"):
        x, y, filas = g["tabla"]
        tw = g["tw"]
        for k, (tipo_f, c1, c2, c3) in enumerate(filas):
            if tipo_f == "sec":
                y += Si(8)
                _con_entrada(cr, prog, 1, lambda c1=c1, y=y: _poner_t(cr, c1.upper(), x, y, T_APP, C.C3, 600, tw))
                _con_entrada(cr, prog, 1, lambda y=y: (cr.set_source_rgba(*C.C3[:3], .25), cr.rectangle(x, y + Si(18), tw, 1), cr.fill()))
                y += SEC_T - Si(8)
                continue
            if tipo_f == "txt":
                _con_entrada(cr, prog, 1, lambda c1=c1, y=y: _poner_t(cr, c1, x, y, T_CUERPO, C.C2, 400, tw))
            else:
                w3 = _medir_t(cr, c3, T_APP, 600, tw // 2)[0] if c3 else 0
                _con_entrada(cr, prog, 1, lambda c1=c1, y=y: _poner_t(cr, c1, x, y + Si(1), T_CUERPO, C.C3, 400, TAB_HORA, mono=True) if c1 else None)
                _con_entrada(cr, prog, 1, lambda c2=c2, y=y, w3=w3: _poner_t(cr, c2, x + TAB_HORA, y, T_CUERPO, C.TEXTO_C, 400, tw - TAB_HORA - w3 - Si(12)))
                if c3:
                    _con_entrada(cr, prog, 1, lambda c3=c3, y=y, w3=w3: _poner_t(cr, c3, x + tw - w3, y + Si(1), T_APP, C.C2, 600, w3 + 2))
            y += FILA_T
    for i, b in enumerate(g["botones"]):
        bx, by, bw, bh = b["rect"]
        hov = ui.get("hover") == (a["id"], b["clave"])
        _con_entrada(cr, prog, 2 + min(i, 5), lambda b=b, bx=bx, by=by, bw=bw, bh=bh, hov=hov: _boton(cr, bx, by, bw, bh, b["texto"], b["prim"], hov))
    if g.get("mas"):
        x, y, w, h = g["mas"]["rect"]
        _con_entrada(cr, prog, 2, lambda: _poner_t(cr, g["mas"]["texto"], x, y + Si(2), T_APP, C.C2, 600, w))
    if g["barra"]:
        x, y, w, h = g["barra"]
        frac = 1.0 if not a.get("dur") else max(0.0, min(1.0, (a.get("restante") if a.get("restante") is not None else a["dur"]) / a["dur"]))
        _rect_redondo(cr, x, y, w, h, h / 2, C.RELLENO)
        if frac > 0:
            _rect_redondo(cr, x, y, max(h, w * frac), h, h / 2, C.con_alfa((1, 1, 1), .55))


# ------------------------------------------------------------------ armado de escenas
def construir(tipo, avisos, cr=None):
    """Mide la escena `tipo` ('corto','largo','botones','pila','pila_abierta') con la lista de avisos (dicts, el más
    nuevo primero). Devuelve Escena con pw, ph (alto medido por el layout, tope PH_MAX)."""
    cr = cr or _scratch()
    if not avisos:
        raise ValueError("sin avisos")
    pw = ANCHOS[tipo]
    if tipo in ("corto", "largo", "botones"):
        a = avisos[0]
        g = geometria_tarjeta(cr, a, pw)
        return Escena(tipo, avisos[:1], pw, min(M.PH_MAX, g["h"]), [{"x": 0, "y": 0, "w": pw, "h": g["h"], "g": g, "a": a, "fondo": False}])
    w = pw - 2 * PAD_PANEL
    if tipo == "pila":
        a = avisos[0]
        g = geometria_tarjeta(cr, a, w)
        t = {"x": PAD_PANEL, "y": PAD_PANEL, "w": w, "h": g["h"], "g": g, "a": a, "fondo": True}
        n = min(2, len(avisos) - 1)
        labios = []
        for i in range(n):
            ins = (i + 1) * Si(10)
            labios.append({"rect": (PAD_PANEL + ins, PAD_PANEL + g["h"] - R_CARD + (i + 1) * (LABIO + 1), w - 2 * ins, R_CARD + 2)})
        ph = PAD_PANEL + g["h"] + n * (LABIO + 1) + (LABIO_GAP if n else 0) + PAD_PANEL
        return Escena(tipo, avisos, pw, min(M.PH_MAX, ph), [t], {"labios": labios})
    # pila abierta: hasta 4 tarjetas con fondo, una debajo de otra, y "Cerrar todo"
    y = PAD_PANEL
    ts = []
    for a in avisos[:MAX_ABIERTA]:
        g = geometria_tarjeta(cr, a, w)
        ts.append({"x": PAD_PANEL, "y": y, "w": w, "h": g["h"], "g": g, "a": a, "fondo": True})
        y += g["h"] + Si(8)
    bw = _medir_t(cr, "Cerrar todo", T_CUERPO, 600, 10 ** 4)[0] + 2 * BTN_PAD
    ct = (pw - PAD_PANEL - bw, y, bw, BTN_H)
    ph = y + BTN_H + PAD_PANEL
    return Escena(tipo, avisos[:MAX_ABIERTA], pw, min(M.PH_MAX, ph), ts, {"cerrar_todo": ct})


def escena_de(gestor_escena, cr=None):
    """Atajo: lo que devuelve Gestor.escena() -> Escena (o None)."""
    return None if gestor_escena is None else construir(gestor_escena[0], gestor_escena[1], cr)


def zona_en(zonas, x, y):
    """La primera zona (prioritaria) que contiene el punto, o None."""
    for z in zonas:
        zx, zy, zw, zh = z["rect"]
        if zx <= x < zx + zw and zy <= y < zy + zh:
            return z
    return None


_SCRATCH = []


def _scratch():
    import cairo
    if not _SCRATCH:
        _SCRATCH.append(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8)))
    return _SCRATCH[0]
