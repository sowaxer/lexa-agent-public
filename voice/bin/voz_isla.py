"""Núcleo de la burbuja-isla de Lexa: geometría, resorte, escenas y fila. Solo Cairo + PangoCairo, sin GTK.

Escala: el diseño (docs/diseno-pildora/pildora-lexa-v3.html) está hecho sobre un lienzo de 1360 px y la pantalla real
mide 1920 px lógicos: TODA dimensión del diseño (distancias, tamaños, radios, tipografía, grosor de líneas) se multiplica
por K. Las duraciones no. K se define una sola vez, acá.

Coordenadas: la superficie mide 900x970 y su eje y coincide con el de la pantalla; su origen x está en x=510 de pantalla
(anclada arriba al centro). La barra real va de x=17 a x=1903, de y=14 a y=83 (alto 69, radio 25).
"""
from __future__ import annotations

import math
import os
import time

import cairo

try:
    import gi

    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo

    HAY_PANGO = True
except (ImportError, ValueError):  # respaldo: API "toy" de cairo
    Pango = PangoCairo = None
    HAY_PANGO = False

K = 1920 / 1360   # 1.4118: de la maqueta (1360 px) a la pantalla (1920 px lógicos)
ANCHO_PANTALLA = 1920


def S(v):
    """Dimensión del diseño -> px reales (sin redondear)."""
    return v * K


def Si(v):
    """Dimensión del diseño -> px reales, entera."""
    return int(round(v * K))


# tipografía del diseño (12/14/16/20/28) -> px reales (17/20/23/28/40)
T12, T14, T16, T20, T28 = (Si(v) for v in (12, 14, 16, 20, 28))

SW, SH = 900, 970
ORIGEN_X = 510  # x de pantalla del borde izquierdo de la superficie (960 - 900/2)
BARRA = dict(x0=17 - ORIGEN_X, x1=1903 - ORIGEN_X, y0=14, yb=83, r=25)
CX = 960 - ORIGEN_X  # 450
PW = Si(560)  # 791
R2, FILETE, PH_MAX = Si(20), Si(16), Si(620)  # 28, 23, 875
FILA_W = Si(512)  # 723
FILA_X = (SW - FILA_W) / 2  # fila centrada en la superficie (x=960 en pantalla)
NUDO = Si(24)     # 34: caja del Nudo
PAD = Si(24)      # 34: padding horizontal único
BOTON_H = Si(22)  # 31: pastilla Charla fina, con borde (pedido de diseño)

VIDRIO = (0, 0, 0, 0.58)
# La fila se diseñó para ir encima de la barra de Hyprland (sin fondo propio). En otro escritorio (Mint, XFCE, GNOME,
# KDE...) no hay esa barra: la fila lleva su propia cápsula oscura para leerse sobre cualquier ventana.
FILA_CON_FONDO = not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
FONDO_FILA = (0.07, 0.07, 0.09, 0.92)
BORDE = (1, 1, 1, 0.13)
TXT = (242 / 255, 242 / 255, 244 / 255)
TXT2 = TXT + (0.70,)
TXT3 = TXT + (0.46,)
LAV = (205 / 255, 190 / 255, 250 / 255)
LAV2 = (111 / 255, 100 / 255, 214 / 255)
INV = (10 / 255, 10 / 255, 12 / 255)


# ---------------------------------------------------------------- geometría
def _medidas(ph, pw, r2, f):
    f = min(FILETE, 0.6 * ph) if f is None else min(f, 0.6 * ph)
    r2 = min(R2, ph / 2, pw / 2) if r2 is None else min(r2, ph / 2, pw / 2)
    return max(f, 0.0), max(r2, 0.0)


def _trazar_panel(cr, yb, cx, pw, ph, r2, f):
    """Desde el filete derecho (cx+pw/2+f, yb) hasta el izquierdo (cx-pw/2-f, yb), sentido horario. Sin close."""
    a, b = cx + pw / 2, cx - pw / 2
    cr.arc_negative(a + f, yb + f, f, -math.pi / 2, -math.pi)
    cr.line_to(a, yb + ph - r2)
    cr.arc(a - r2, yb + ph - r2, r2, 0, math.pi / 2)
    cr.line_to(b + r2, yb + ph)
    cr.arc(b + r2, yb + ph - r2, r2, math.pi / 2, math.pi)
    cr.line_to(b, yb + f)
    cr.arc_negative(b - f, yb + f, f, 0, -math.pi / 2)


def camino_barra_y_panel(cr, x0=None, y0=None, x1=None, yb=None, r=None, cx=CX, pw=PW, ph=0, r2=None, f=None):
    """Barra + panel como UNA sola forma. Con ph<=0 solo la barra."""
    x0 = BARRA["x0"] if x0 is None else x0
    x1 = BARRA["x1"] if x1 is None else x1
    y0 = BARRA["y0"] if y0 is None else y0
    yb = BARRA["yb"] if yb is None else yb
    r = BARRA["r"] if r is None else r
    cr.new_sub_path()
    cr.move_to(x0 + r, y0)
    cr.line_to(x1 - r, y0)
    cr.arc(x1 - r, y0 + r, r, -math.pi / 2, 0)
    cr.line_to(x1, yb - r)
    cr.arc(x1 - r, yb - r, r, 0, math.pi / 2)
    if ph > 0:
        f, r2 = _medidas(ph, pw, r2, f)
        cr.line_to(cx + pw / 2 + f, yb)
        _trazar_panel(cr, yb, cx, pw, ph, r2, f)
    cr.line_to(x0 + r, yb)
    cr.arc(x0 + r, yb - r, r, math.pi / 2, math.pi)
    cr.line_to(x0, y0 + r)
    cr.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def camino_panel(cr, yb=None, cx=CX, pw=PW, ph=0, r2=None, f=None, cerrar=True):
    """Solo el tramo de abajo (y>=yb). Con ph<=0 no traza nada. cerrar=False deja el borde abierto (para el filete)."""
    yb = BARRA["yb"] if yb is None else yb
    if ph <= 0:
        return False
    f, r2 = _medidas(ph, pw, r2, f)
    cr.new_sub_path()
    cr.move_to(cx + pw / 2 + f, yb)
    _trazar_panel(cr, yb, cx, pw, ph, r2, f)
    if cerrar:
        cr.close_path()
    return True


# ---------------------------------------------------------------- resorte
class Resorte:
    def __init__(self, valor=0.0, rigidez=170.0, amortiguacion=22.0):
        self.valor, self.objetivo, self.vel = float(valor), float(valor), 0.0
        self.k, self.c = rigidez, amortiguacion

    def paso(self, dt):
        """Integrador semiimplícito (Euler simpléctico), con subpasos de <=4 ms."""
        n = max(1, int(math.ceil(dt / 0.004)))
        h = dt / n
        for _ in range(n):
            self.vel += (self.k * (self.objetivo - self.valor) - self.c * self.vel) * h
            self.valor += self.vel * h
        return self.valor

    def quieto(self, tol=0.05):
        return abs(self.objetivo - self.valor) < tol and abs(self.vel) < tol


# ---------------------------------------------------------------- texto
_FAM = {}


def _familia(preferida, respaldo):
    if preferida not in _FAM:
        ok = False
        if HAY_PANGO:
            try:
                ok = any(f.get_name().lower() == preferida.lower() for f in PangoCairo.FontMap.get_default().list_families())
            except Exception:  # noqa: BLE001
                ok = False
        _FAM[preferida] = preferida if ok else respaldo
    return _FAM[preferida]


def fuente_ui():
    return _familia("Figtree", "sans")


def fuente_mono():
    return _familia("DM Mono", "monospace")


def layout(cr, s, px, peso=400, mono=False, ancho=None, interlineado=None):
    """PangoLayout listo (o None si no hay Pango)."""
    if not HAY_PANGO:
        return None
    lo = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription()
    fd.set_family(fuente_mono() if mono else fuente_ui())
    fd.set_weight(Pango.Weight.SEMIBOLD if peso >= 600 else Pango.Weight.MEDIUM if peso >= 500 else Pango.Weight.NORMAL)
    fd.set_absolute_size(px * Pango.SCALE)
    lo.set_font_description(fd)
    lo.set_text(s, -1)
    at = Pango.AttrList()                                  # cifras de ancho fijo: la hora, la RAM y los % no bailan al cambiar
    at.insert(Pango.attr_font_features_new("tnum"))
    lo.set_attributes(at)
    if ancho:
        lo.set_width(int(ancho * Pango.SCALE))
        lo.set_wrap(Pango.WrapMode.WORD)
    if interlineado:
        lo.set_line_spacing(interlineado)
    return lo


_MEMO_MEDIR = {}


def _sin_escala(cr):
    """True si cr no tiene escala ni giro (solo traslación): las medidas memoizadas valen para ese caso."""
    m = cr.get_matrix()
    return m.xx == 1.0 and m.yy == 1.0 and m.xy == 0.0 and m.yx == 0.0


def medir(cr, s, px, peso=400, mono=False):
    """Ancho en px de un texto. Memoizado: dibujar_fila lo pedía ~40 veces por cuadro creando un PangoLayout cada vez."""
    if not _sin_escala(cr):            # con el contexto escalado el ancho con hinting puede cambiar: no se memoiza
        return _medir(cr, s, px, peso, mono)
    k = (s, px, peso, mono)
    v = _MEMO_MEDIR.get(k)
    if v is None:
        if len(_MEMO_MEDIR) > 4000:
            _MEMO_MEDIR.clear()
        v = _MEMO_MEDIR[k] = _medir(cr, s, px, peso, mono)
    return v


def _medir(cr, s, px, peso=400, mono=False):
    lo = layout(cr, s, px, peso, mono)
    if lo is None:  # toy
        cr.select_font_face("sans", 0, 1 if peso >= 600 else 0)
        cr.set_font_size(px)
        return cr.text_extents(s).x_advance
    return lo.get_pixel_size()[0]


def texto(cr, s, x, y, px, color=TXT, peso=400, mono=False, ancho=None, interlineado=None, alinear="izq"):
    """Dibuja con la esquina sup. izq. en (x, y) (alinear 'der': x es el borde derecho). Devuelve (w, h)."""
    cr.save()
    cr.new_path()
    cr.set_source_rgba(*(color if len(color) == 4 else color + (1,)))
    lo = layout(cr, s, px, peso, mono, ancho, interlineado)
    if lo is None:  # respaldo toy de cairo
        cr.select_font_face("monospace" if mono else "sans", 0, 1 if peso >= 600 else 0)
        cr.set_font_size(px)
        w = cr.text_extents(s).x_advance
        cr.move_to(x - (w if alinear == "der" else 0), y + px * 0.9)
        cr.show_text(s)
        cr.restore()
        return w, px * 1.2
    w, h = lo.get_pixel_size()
    cr.move_to(x - (w if alinear == "der" else 0), y)
    PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()  # show_layout deja punto actual: que no contamine el siguiente arc()
    return w, h


# ---------------------------------------------------------------- entrada escalonada
def _ease(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def entrada(progreso, i, dur=0.25):
    """(alfa, desplazamiento_y) del elemento i: arranca a los 40 ms*i, sube 6 px de diseño."""
    e = _ease((progreso - 0.04 * i) / dur)
    return e, S(6) * (1 - e)


def _con_entrada(cr, progreso, i, fn):
    a, dy = entrada(progreso, i)
    if a <= 0:
        return
    cr.save()
    cr.translate(0, dy)
    cr.push_group()
    fn()
    cr.pop_group_to_source()
    cr.paint_with_alpha(a)
    cr.restore()


# ---------------------------------------------------------------- escenas
def _barras_voz(cr, x, y, w, h, nivel, t, n=24):
    gap = S(3)
    bw = (w - gap * (n - 1)) / n
    for i in range(n):
        v = 0.5 + 0.5 * math.sin(t * 6.0 + i * 0.7) * math.sin(t * 2.3 + i * 0.31)
        a = 0.12 + max(0.0, min(1.0, nivel)) * (0.3 + 1.1 * abs(v))
        bh = max(S(3), h * min(1.0, a))
        bx = x + i * (bw + gap)
        bx, bw_ = bx + bw * 0.1, bw * 0.8      # 20 % más finas, centradas en su hueco
        u = i / (n - 1)
        cr.set_source_rgba(LAV[0] + (LAV2[0] - LAV[0]) * u, LAV[1] + (LAV2[1] - LAV[1]) * u, LAV[2] + (LAV2[2] - LAV[2]) * u, 0.55 + 0.45 * a)
        r = min(bw_ / 2, S(1.5))
        cr.new_sub_path()
        cr.arc(bx + bw_ / 2, y + h / 2 - bh / 2 + r, r, math.pi, 2 * math.pi)
        cr.arc(bx + bw_ / 2, y + h / 2 + bh / 2 - r, r, 0, math.pi)
        cr.close_path()
        cr.fill()


def dibujar_escuchando(cr, datos, ancho, alto, t, progreso):
    px = PAD
    parcial = (datos.get("parcial") or "").strip()
    palabras = datos.get("palabras")
    if palabras is None:
        palabras = len(parcial.split())
    nivel = float(datos.get("nivel_mic") or 0.0)
    wt = ancho - 2 * px

    def cab():
        texto(cr, "ESCUCHANDO", px, S(20), T12, LAV, 500, mono=True)
        texto(cr, f"{palabras} palabras" if palabras != 1 else "1 palabra", ancho - px, S(20), T12, TXT3, mono=True, alinear="der")

    _con_entrada(cr, progreso, 0, cab)

    def cuerpo():
        top, lh = S(48), S(28)
        cr.save()
        cr.rectangle(0, top, ancho, lh * 3)
        cr.clip()
        if not parcial:
            texto(cr, "Te escucho…", px, top + lh, T20, TXT3)
        elif HAY_PANGO:
            cr.push_group()
            nat = layout(cr, "Ag", T20).get_size()[1] / Pango.SCALE  # alto natural del renglón
            lo = layout(cr, parcial, T20, 400, False, wt, lh / nat)  # renglón de 28 x K (el del diseño)
            n = lo.get_line_count()
            h = lo.get_size()[1] / Pango.SCALE
            lh2 = h / max(1, n)
            cr.set_source_rgba(*TXT, 1)
            cr.move_to(px, top + lh2 * 3 - h)  # las últimas 2 líneas quedan en top+lh .. top+3lh
            PangoCairo.show_layout(cr, lo)
            cr.pop_group_to_source()
            m = cairo.LinearGradient(0, top, 0, top + lh2 * 3)
            m.add_color_stop_rgba(0, 0, 0, 0, 0)  # el renglón que sale se desvanece
            m.add_color_stop_rgba(1 / 3, 0, 0, 0, 1)
            m.add_color_stop_rgba(1, 0, 0, 0, 1)
            cr.mask(m)
        else:
            texto(cr, parcial[-60:], px, top + lh, T20, TXT)
        cr.restore()

    _con_entrada(cr, progreso, 1, cuerpo)

    def barras():
        _barras_voz(cr, px, S(148), wt, S(32), nivel, t)

    _con_entrada(cr, progreso, 2, barras)


def dibujar_pensando(cr, datos, ancho, alto, t, progreso):
    px = PAD
    pasos = list(datos.get("pasos") or [])[:5]
    paso = int(datos.get("paso") or 0)
    _con_entrada(cr, progreso, 0, lambda: texto(cr, "PENSANDO", px, S(20), T12, LAV, 500, mono=True))
    y = S(52)
    for i, p in enumerate(pasos):
        def fila(i=i, p=p, y=y):
            hecho, actual = i < paso, i == paso
            cr.new_path()
            cx, cy = px + S(8), y + S(16)
            if hecho:
                cr.set_source_rgba(0.47, 0.74, 0.60, 1)
                cr.set_line_width(S(2))
                cr.move_to(cx - S(4), cy)
                cr.line_to(cx - S(1), cy + S(3))
                cr.line_to(cx + S(4), cy - S(3))
                cr.stroke()
            elif actual:
                cr.set_source_rgba(*LAV, 0.22 + 0.12 * math.sin(t * 4))
                cr.arc(cx, cy, S(8), 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(*LAV, 1)
                cr.arc(cx, cy, S(4), 0, 2 * math.pi)
                cr.fill()
            else:
                cr.set_source_rgba(*TXT, 0.30)
                cr.set_line_width(S(1.5))
                cr.arc(cx, cy, S(4), 0, 2 * math.pi)
                cr.stroke()
            col = TXT if actual else TXT2 if hecho else TXT3
            texto(cr, p, px + S(32), y + S(5), T16, col, 500 if actual else 400)
        _con_entrada(cr, progreso, i + 1, fila)
        y += S(32)
    # barra fina de progreso al pie
    def barra():
        by, bw = alto - S(24) - S(3), ancho - 2 * px
        cr.set_source_rgba(*TXT, 0.11)
        cr.rectangle(px, by, bw, S(3))
        cr.fill()
        frac = (min(paso, len(pasos)) + 0.5) / max(1, len(pasos)) if pasos else 0.1
        g = cairo.LinearGradient(px, 0, px + bw, 0)
        g.add_color_stop_rgb(0, *LAV)
        g.add_color_stop_rgb(1, *LAV2)
        cr.set_source(g)
        cr.rectangle(px, by, bw * min(1.0, frac), S(3))
        cr.fill()
    _con_entrada(cr, progreso, 6, barra)


# ---------------------------------------------------------------- aviso (respuestas, avisos y confirmaciones)
AV_PAD, AV_BOTON_H, AV_BOTON_GAP, AV_MAX_RENGLONES, AV_ESPACIO_PARRAFO = PAD, Si(40), Si(10), 12, Si(8)
AV_ALTO_MIN = Si(96)
BTN_RELLENO = (0xEE / 255, 0xF1 / 255, 0xEC / 255)
BTN_TEXTO = (0x0C / 255, 0x10 / 255, 0x0D / 255)


def _scratch():
    return cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))


_EMOJI_RE = None


def _sin_emoji(t):
    """Sin emojis en los paneles de Lexa (decisión de diseño)."""
    import re
    global _EMOJI_RE
    if _EMOJI_RE is None:
        _EMOJI_RE = re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")
    return re.sub(r"[ \t]{2,}", " ", _EMOJI_RE.sub("", str(t or "")))


def _parrafos(texto):
    """Bloques separados por línea en blanco; los saltos simples dentro de un bloque se conservan."""
    import re
    texto = _sin_emoji(texto)
    return [b.strip("\n") for b in re.split(r"\n[ \t]*\n", (texto or "").replace("\r", "").strip()) if b.strip()]


def aviso_geometria(datos, cr=None):
    """Mide el aviso: dict(alto, titulo=(y, texto), parrafos=[(y, texto, renglones)], botones=[(x, y, w, h)]).
    Coordenadas locales del panel (0,0 = esquina sup. izq. bajo la barra). Máx 12 renglones en total, con "…"."""
    cr = cr or _scratch()
    datos = datos or {}
    ancho = PW - 2 * AV_PAD
    titulo = _sin_emoji(datos.get("titulo")).strip()
    botones = [str(b) for b in (datos.get("botones") or [])][:2]
    y = S(20)
    g = {"titulo": None, "parrafos": [], "botones": []}
    if titulo:
        w, h = medir_caja(cr, titulo, T16, 600, ancho)
        g["titulo"] = (y, titulo)
        y += h + S(8)
    resto = AV_MAX_RENGLONES
    pars = _parrafos(datos.get("texto"))
    for i, par in enumerate(pars):
        if resto <= 0:
            break
        lo = _layout_parrafo(cr, par, ancho, 0)
        n = lo.get_line_count() if lo is not None else max(1, len(par) // 60 + 1)
        queda_mas = i < len(pars) - 1
        if n > resto or (n == resto and queda_mas):
            par = par.rstrip() + "…"
            n = min(n, resto)
        h = _alto_parrafo(cr, par, ancho, n)
        g["parrafos"].append((y, par, n))
        y += h + AV_ESPACIO_PARRAFO
        resto -= n
    if g["parrafos"]:
        y -= AV_ESPACIO_PARRAFO
    y = max(y, S(20) + S(24))
    if botones:
        y += S(16)
        n = len(botones)
        bw = (ancho - AV_BOTON_GAP * (n - 1)) / n if n > 1 else min(ancho, S(220))
        g["botones"] = [(AV_PAD + i * (bw + AV_BOTON_GAP), y, bw, AV_BOTON_H) for i in range(n)]
        y += AV_BOTON_H
    g["alto"] = int(min(PH_MAX, max(AV_ALTO_MIN, math.ceil(y + S(20)))))
    return g


def medir_caja(cr, s, px, peso, ancho):
    lo = layout(cr, s, px, peso, False, ancho)
    if lo is None:
        return ancho, px * 1.3
    return lo.get_pixel_size()


def _layout_parrafo(cr, par, ancho, max_renglones):
    lo = layout(cr, par, T14, 400, False, ancho, 1.0)
    if lo is None:
        return None
    nat = lo.get_size()[1] / max(1, lo.get_line_count()) / Pango.SCALE
    lo = layout(cr, par, T14, 400, False, ancho, S(14) * 1.4 / max(1.0, nat))
    if max_renglones and lo.get_line_count() > max_renglones:
        lo.set_height(-int(max_renglones))
        lo.set_ellipsize(Pango.EllipsizeMode.END)
    return lo


def _alto_parrafo(cr, par, ancho, n):
    lo = _layout_parrafo(cr, par, ancho, n)
    return lo.get_pixel_size()[1] if lo is not None else S(14) * 1.4 * n


def alto_aviso(datos):
    return aviso_geometria(datos)["alto"]


def dibujar_aviso(cr, datos, ancho, alto, t, progreso):
    g = aviso_geometria(datos, cr)
    if g["titulo"]:
        ty, tt = g["titulo"]
        _con_entrada(cr, progreso, 0, lambda: texto(cr, tt, AV_PAD, ty, T16, TXT, 600, ancho=PW - 2 * AV_PAD))
    for i, (py, par, n) in enumerate(g["parrafos"]):
        def parrafo(py=py, par=par, n=n):
            lo = _layout_parrafo(cr, par, PW - 2 * AV_PAD, n)
            if lo is None:
                texto(cr, par[:70], AV_PAD, py, T14, TXT2)
                return
            cr.save()
            cr.new_path()
            cr.set_source_rgba(*(TXT2 if len(TXT2) == 4 else TXT2 + (1,)))
            cr.move_to(AV_PAD, py)
            PangoCairo.show_layout(cr, lo)
            cr.restore()
            cr.new_path()
        _con_entrada(cr, progreso, 1 + i, parrafo)
    botones = [str(b) for b in (datos or {}).get("botones") or []][:2]
    for i, ((bx, by, bw, bh), nombre) in enumerate(zip(g["botones"], botones)):
        def boton(i=i, bx=bx, by=by, bw=bw, bh=bh, nombre=nombre):
            cr.new_path()
            r = bh / 2.0
            cr.arc(bx + r, by + r, r, math.pi / 2, 3 * math.pi / 2)
            cr.arc(bx + bw - r, by + r, r, -math.pi / 2, math.pi / 2)
            cr.close_path()
            if i == 0:
                cr.set_source_rgba(*BTN_RELLENO, 1)
                cr.fill()
                col = BTN_TEXTO
            else:
                cr.set_source_rgba(*TXT, 0.45)
                cr.set_line_width(S(1.5))
                cr.stroke()
                col = TXT
            w = medir(cr, nombre, T14, 600)
            texto(cr, nombre, bx + (bw - w) / 2.0, by + (bh - T14 * 1.3) / 2.0, T14, col, 600)
        _con_entrada(cr, progreso, 2 + len(g["parrafos"]) + i, boton)


# ---------------------------------------------------------------- cinta (Opción A "Oído abierto", maqueta docs/diseno-cinta)
# Medidas de la maqueta en px reales (no pasan por K): tira de 460 x 56 pegada bajo la barra, como el panel.
CINTA_W, CINTA_H = 520, 56
CINTA_GAP = 10          # separación entre la tira y la tarjeta de tablas
CINTA_NUDO = 40         # caja del Nudo, a la izquierda
CINTA_BTN = 28          # botón redondo de apagado, a la derecha
CINTA_PAD_I, CINTA_PAD_D, CINTA_SEP = 12, 14, 12
CINTA_HORA_W = 62       # reserva para "0:00:00" en mono
CINTA_PAL_SEG = 0.34    # karaoke sin marca de palabra activa: segundos por palabra
CINTA_ESTADOS = ("oido", "escuchando", "pensando", "hablando")   # con el oído prendido (charla "on")
TARJETA_R, TARJETA_FILA, TARJETA_CAB = 22, 30, 38   # radio, alto de fila, alto del título + margen
KARAOKE_PX, KARAOKE_FADE = 17.5, 0.12


def oido_prendido(estado):
    """Oído abierto = charla encendida ("on", no pausada) y un estado que se oye: ahí va la tira."""
    e = estado or {}
    return e.get("charla") == "on" and e.get("estado") in CINTA_ESTADOS


def ancho_escena(nombre):
    return CINTA_W if nombre == "cinta" else PW


def cinta_geometria(ancho=CINTA_W):
    """Partes de la tira en coordenadas locales (0,0 = esquina sup. izq.). Es la única fuente: dibujo y clics la usan."""
    bx = ancho - CINTA_PAD_D - CINTA_BTN
    hora_fin = bx - 10
    x0 = CINTA_PAD_I + CINTA_NUDO + CINTA_SEP
    x1 = hora_fin - CINTA_HORA_W - CINTA_SEP
    return {"nudo": (CINTA_PAD_I + CINTA_NUDO / 2.0, CINTA_H / 2.0), "slot": (x0, x1), "hora_fin": hora_fin,
            "boton": (bx, (CINTA_H - CINTA_BTN) / 2.0, CINTA_BTN)}


def tiempo_oido(seg):
    """Segundos -> "h:mm:ss" en mono (0:00:00 al empezar)."""
    try:
        s = max(0, int(float(seg or 0)))
    except (TypeError, ValueError):
        s = 0
    return f"{s // 3600}:{(s % 3600) // 60:02d}:{s % 60:02d}"


def _texto_centrado(cr, s, x, cy, px, color, peso=400, mono=False, der=False):
    """Texto con su centro vertical en cy; der=True: x es el borde derecho."""
    lo = layout(cr, s, px, peso, mono)
    h = lo.get_pixel_size()[1] if lo is not None else px * 1.2
    return texto(cr, s, x, cy - h / 2.0, px, color, peso, mono, alinear="der" if der else "izq")


def _rect_redondo(cr, x, y, w, h, r):
    r = min(r, w / 2.0, h / 2.0)
    cr.new_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def _aro_carga(cr, cx, cy, t):
    """Aro de carga del Nudo al pensar: un arco que gira sobre un aro tenue."""
    r = CINTA_NUDO / 2.0 + 3
    cr.new_path()
    cr.set_line_width(1.0)
    cr.set_source_rgba(*LAV, 0.14)
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.stroke()
    a = t * 2.6
    cr.set_line_width(2.0)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_source_rgba(*LAV, 0.95)
    cr.arc(cx, cy, r, a, a + 1.2 * math.pi)
    cr.stroke()
    cr.set_line_cap(cairo.LINE_CAP_BUTT)


def _anillos(cr, cx, cy, t):
    """Anillos del Nudo al escuchar: dos ondas que se abren y se desvanecen."""
    for k in (0.0, 0.5):
        p = (t / 1.6 + k) % 1.0
        cr.new_path()
        cr.set_line_width(1.2)
        cr.set_source_rgba(*LAV, 0.55 * (1 - p))
        cr.arc(cx, cy, CINTA_NUDO / 2.0 + 1 + 7 * p, 0, 2 * math.pi)
        cr.stroke()


def _spinner(cr, x, cy, t, d=18):
    """Spinner de "Pensando": la maqueta .spn (aro tenue y un cuarto de arco lavanda girando)."""
    cr.new_path()
    cr.set_line_width(2)
    cr.set_source_rgba(*LAV, 0.25)
    cr.arc(x + d / 2.0, cy, d / 2.0 - 1, 0, 2 * math.pi)
    cr.stroke()
    a = t * 7.85
    cr.set_source_rgba(*LAV, 1)
    cr.arc(x + d / 2.0, cy, d / 2.0 - 1, a, a + 0.5 * math.pi)
    cr.stroke()


_DESLIZ = {"x": 0.0, "t": None}


def _desliz(t, objetivo):
    """Corrimiento del karaoke hacia el objetivo, suave (~0.3 s como la maqueta). Estado de un solo visor."""
    ant = _DESLIZ["t"]
    if ant is None or t < ant:
        _DESLIZ["x"] = float(objetivo)
    elif t > ant:
        dt = min(0.1, t - ant)
        _DESLIZ["x"] += (objetivo - _DESLIZ["x"]) * (1 - math.exp(-dt * 9.0))
    _DESLIZ["t"] = t
    return _DESLIZ["x"]


def _palabras_subtitulo(datos):
    """(palabras, palabra_activa_o_None) del subtítulo de la respuesta (contrato de voz_pildora.hablando)."""
    sub = datos.get("subtitulo")
    if isinstance(sub, dict):
        txt, idx = sub.get("texto"), sub.get("palabra")
    else:
        txt, idx = sub, None
    palabras = str(txt or "").split()
    if isinstance(idx, bool) or not isinstance(idx, int):
        idx = None
    return palabras, idx


def _karaoke(cr, w, cy, datos, t):
    """Subtítulos de la respuesta, con la palabra que se dice centrada en el espacio y el texto deslizándose sin saltos
    (posición continua entre palabras), fundido a los dos lados. Lo ya dicho en claro, lo que viene tenue."""
    palabras, idx = _palabras_subtitulo(datos)
    if not palabras:
        return
    n = len(palabras)
    esp = medir(cr, " ", KARAOKE_PX, 450)
    anchos = [medir(cr, p, KARAOKE_PX, 500) for p in palabras]
    xs, x = [], 0.0
    for a in anchos:
        xs.append(x)
        x += a + esp
    total = x - esp
    if idx is None:     # sin marca exacta: por tiempo, con la fracción para que el avance sea continuo
        pos = max(0.0, float(datos.get("sub_seg") or 0.0)) / CINTA_PAL_SEG
    else:
        pos = float(idx) + 0.5
    pos = max(0.0, min(n - 1e-3, pos))
    i = int(pos)
    c0 = xs[i] + anchos[i] / 2.0
    c1 = (xs[i + 1] + anchos[i + 1] / 2.0) if i + 1 < n else c0
    centro = c0 + (c1 - c0) * (pos - i)
    pad = 6.0
    objetivo = min(pad, w * 0.5 - centro)                  # al empezar queda a la izquierda; después, la palabra al centro
    if total > w - 2 * pad:
        objetivo = max(objetivo, w - pad - total)          # y al final la última palabra no se pasa del borde
    desp = _desliz(t, objetivo)
    act = idx if idx is not None else i
    cr.push_group()
    for k, p in enumerate(palabras):
        px_ = desp + xs[k]
        if px_ > w or px_ + anchos[k] < 0:
            continue
        col = LAV if k == act else TXT if k < act else TXT3
        _texto_centrado(cr, p, px_, cy, KARAOKE_PX, col, 500)
    cr.pop_group_to_source()
    m = cairo.LinearGradient(0, 0, w, 0)                   # fundido en los dos bordes
    m.add_color_stop_rgba(0, 0, 0, 0, 0)
    m.add_color_stop_rgba(KARAOKE_FADE, 0, 0, 0, 1)
    m.add_color_stop_rgba(1 - KARAOKE_FADE, 0, 0, 0, 1)
    m.add_color_stop_rgba(1, 0, 0, 0, 0)
    cr.mask(m)


def _boton_apagar(cr, bx, by, bs):
    """Botón redondo de apagado: vidrio tenue y un ícono de encendido (arco abierto arriba + trazo)."""
    cx, cy = bx + bs / 2.0, by + bs / 2.0
    cr.new_path()
    cr.arc(cx, cy, bs / 2.0, 0, 2 * math.pi)
    cr.set_source_rgba(1, 1, 1, 0.10)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.13)
    cr.set_line_width(1)
    cr.stroke()
    cr.set_source_rgba(*TXT, 0.85)
    cr.set_line_width(1.6)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.new_path()
    cr.arc(cx, cy + 0.5, 6.5, -math.pi / 2 + 0.6, 1.5 * math.pi - 0.6)
    cr.stroke()
    cr.move_to(cx, cy - 7.5)
    cr.line_to(cx, cy - 0.5)
    cr.stroke()
    cr.set_line_cap(cairo.LINE_CAP_BUTT)


def dibujar_cinta(cr, datos, ancho, alto, t, progreso):
    """Tira del oído: Nudo | un solo espacio central (reposo, ondas, pensando, subtítulos) | hora y apagado."""
    g = cinta_geometria(ancho)
    est = datos.get("estado_visual") or "oido"
    nivel = float(datos.get("nivel_mic") or 0.0)
    cy = alto / 2.0
    nx, _ = g["nudo"]
    dibujar_nudo(cr, nx, cy, t, estado=est, nivel=nivel, tam=CINTA_NUDO)
    if est == "pensando":
        _aro_carga(cr, nx, cy, t)
    elif est == "escuchando":
        _anillos(cr, nx, cy, t)
    x0, x1 = g["slot"]
    w = x1 - x0
    cr.save()
    cr.translate(x0, 0)
    cr.rectangle(0, 0, w, alto)
    cr.clip()
    if est == "escuchando":
        _barras_voz(cr, 0, cy - 15, w, 30, nivel, t, n=max(8, int(w // 9)))
    elif est == "pensando":
        _spinner(cr, 0, cy, t)
        _texto_centrado(cr, "Pensando", 28, cy, 16, TXT, 500)
    elif est == "hablando":
        _karaoke(cr, w, cy, datos, t)
    else:
        _texto_centrado(cr, "Decí «Lexa» y lo que necesites", 0, cy, 15.5, TXT3)
    cr.restore()
    if datos.get("oido_on", True):         # sin oído prendido (una orden por F12) no hay hora ni botón de apagado
        hora_fin = g["hora_fin"]
        _texto_centrado(cr, tiempo_oido(datos.get("oido_seg")), hora_fin, cy, 12.5, TXT2, 400, mono=True, der=True)
        bx, by, bs = g["boton"]
        _boton_apagar(cr, bx, by, bs)


def _filas_tabla(tabla):
    """datos["tabla"] = {"titulo": str, "filas": [{"hora","titulo","en"} | [hora, titulo, en]]} -> [(h, t, e)] (máx 6)."""
    if not isinstance(tabla, dict):
        return []
    out = []
    for f in (tabla.get("filas") or [])[:6]:
        if isinstance(f, dict):
            out.append((str(f.get("hora", "")), str(f.get("titulo", "")), str(f.get("en", ""))))
        elif isinstance(f, (list, tuple)) and f:
            c = (list(f) + ["", "", ""])[:3]
            out.append(tuple(str(v) for v in c))
    return out


def tabla_de(datos):
    """(titulo, filas) de la tarjeta de tablas, o None si no hay tabla con filas."""
    tab = (datos or {}).get("tabla")
    filas = _filas_tabla(tab)
    if not filas:
        return None
    return str(tab.get("titulo") or "Tabla"), filas


def alto_tarjeta(datos):
    t = tabla_de(datos)
    return 0 if t is None else TARJETA_CAB + TARJETA_FILA * len(t[1]) + 10


def dibujar_tarjeta(cr, datos, ancho=CINTA_W):
    """Tarjeta aparte bajo la tira (10 px): título en mono lavanda y filas hora / título / 'en X'. Devuelve su alto."""
    t = tabla_de(datos)
    if t is None:
        return 0
    titulo, filas = t
    h = alto_tarjeta(datos)
    _rect_redondo(cr, 0, 0, ancho, h, TARJETA_R)
    cr.set_source_rgba(*VIDRIO)
    cr.fill_preserve()
    cr.set_source_rgba(*BORDE)
    cr.set_line_width(1)
    cr.stroke()
    cr.save()
    cr.rectangle(0, 0, ancho, h)
    cr.clip()
    texto(cr, titulo.upper(), 16, 14, 11.5, LAV, 500, mono=True)
    for i, (hora, tit, en) in enumerate(filas):
        y = TARJETA_CAB + i * TARJETA_FILA
        _texto_centrado(cr, hora, 16, y + TARJETA_FILA / 2.0, 13, TXT2, mono=True)
        _texto_centrado(cr, tit, 84, y + TARJETA_FILA / 2.0, 16, TXT, 500)
        _texto_centrado(cr, en, ancho - 16, y + TARJETA_FILA / 2.0, 13, TXT3, mono=True, der=True)
    cr.restore()
    return h


def alto_escena(nombre, datos=None):
    """Alto objetivo del panel; las escenas con contenido variable (aviso) lo miden con sus datos."""
    if nombre == "aviso":
        return min(PH_MAX, alto_aviso(datos))
    return min(PH_MAX, ESCENAS[nombre][0])


# nombre: (alto, función)  -- extensible: ESCENAS["agenda"] = (alto, fn)
ESCENAS = {
    "escuchando": (Si(208), dibujar_escuchando),
    "pensando": (Si(248), dibujar_pensando),
    "aviso": (Si(96), dibujar_aviso),   # alto de reposo; el real lo da alto_escena con el texto
    "cinta": (CINTA_H, dibujar_cinta),  # oído abierto: tira de 56 px; la tarjeta de tablas va aparte (ver render)
}


# ---------------------------------------------------------------- fila (sin fondo)
_SPRITE = {}
_SPRITE_PX = 2.0   # píxeles de sprite por unidad del dibujo original (sobremuestreo ~4.5x frente a los 34 px finales)
NUDO_ESCALA = 1.3  # el diseño dibuja el Nudo con scale(1.3) alrededor del centro de su canvas
NUDO_U = NUDO * NUDO_ESCALA / 100.0   # px por unidad del dibujo (100 unidades = canvas)
NUDO_ALFA = 0.24   # opacidad por curva (maqueta: .24 chico, .12 gris)
NUDO_ALFA_GRIS = 0.12
NUDO_APAGADO = 0.45   # charla apagada: Nudo tenue
NUDO_RESP_S = 5.0     # periodo de la respiración del Nudo en reposo con el oído prendido
# velocidad de giro (rad/s) por estado, como VEL de la maqueta
VEL_NUDO = {"oido": 0.1, "listo": 0.15, "escuchando": 0.45, "pensando": 1.7, "hablando": 0.45, "pausada": 0.0, "apagada": 0.0}
_GIRO = {"a": 0.0, "t": None}


def _sprite_nudo(gris):
    """El Nudo sin rotar, dibujado UNA vez (las 27 curvas con ADD cuestan ~7 ms): después solo se pinta rotado.
    Fórmula de bin/hacer_icono.py y de la maqueta: colores A=#CDBEFA -> B=#6F64D6, 27 curvas, composición ADD."""
    s = _SPRITE.get(gris)
    if s is None:
        lado = int(80 * _SPRITE_PX)
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, lado, lado)
        c = cairo.Context(s)
        c.scale(_SPRITE_PX, _SPRITE_PX)
        c.translate(-10, -10)  # el dibujo ocupa 50±35: la ventana va de (10,10) a (90,90)
        c.set_operator(cairo.OPERATOR_ADD)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_width(S(0.6) / NUDO_U)   # 0.6 px de diseño x K
        n = 27
        for k in range(n):
            u, of = k / n, k / n * 2 * math.pi
            if gris:
                c.set_source_rgba(160 / 255, 166 / 255, 160 / 255, NUDO_ALFA_GRIS)
            else:
                c.set_source_rgba(*(LAV[i] + (LAV2[i] - LAV[i]) * u for i in range(3)), NUDO_ALFA)
            for i in range(151):
                a = i / 150 * 2 * math.pi
                q = 0.86 + 0.38 * math.cos(3 * a) + 0.23 * math.cos(of + a * 3)
                x, y = 50 + q * math.cos(2 * a) * 23.5, 50 + q * math.sin(2 * a) * 23.5
                c.line_to(x, y) if i else c.move_to(x, y)
            c.stroke()
        _SPRITE[gris] = s
    return s


def _avanzar_giro(t, vel):
    ant = _GIRO["t"]
    if ant is not None and t > ant:
        _GIRO["a"] = (_GIRO["a"] + vel * min(0.1, t - ant)) % (2 * math.pi)
    _GIRO["t"] = t
    return _GIRO["a"]


def dibujar_nudo(cr, cx, cy, t, estado="oido", nivel=0.0, tam=NUDO):
    """Nudo de la maqueta: lavanda brillante girando; "apagada" = tenue (0.45) y quieto; "pausada" = gris y quieto."""
    gris = estado == "pausada"
    alfa = NUDO_APAGADO if estado == "apagada" else 1.0
    giro = _avanzar_giro(t, VEL_NUDO.get(estado, 0.1))
    if estado == "escuchando":
        sc = 1 + max(0.0, min(1.0, nivel)) * 0.08
    elif estado == "pensando":
        sc = 1 + 0.035 * math.sin(t * 6)
    elif estado == "hablando":
        sc = 1 + 0.05 * abs(math.sin(t * 5.3))
    elif estado == "oido":              # reposo con el oído prendido: respira despacio (5 s), tenue como en la propuesta
        resp = 0.5 - 0.5 * math.cos(2 * math.pi * t / NUDO_RESP_S)
        sc = 0.94 + 0.10 * resp
        alfa = 0.55 + 0.30 * resp
    elif estado == "listo":
        sc = 1 + 0.02 * math.sin(t * 1.1)
    else:
        sc = 1.0
    cr.save()
    cr.translate(cx, cy)
    cr.rotate(giro)
    k = tam * NUDO_ESCALA / 100.0 * sc
    cr.scale(k / _SPRITE_PX, k / _SPRITE_PX)
    cr.translate(-40 * _SPRITE_PX, -40 * _SPRITE_PX)  # centro del sprite = centro del Nudo
    cr.set_source_surface(_sprite_nudo(gris), 0, 0)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    cr.paint_with_alpha(alfa)
    cr.restore()


ROTA_CADA, ROTA_DUR = 4.8, 0.28   # duraciones de la maqueta: no se escalan
ROTA_DESPL = S(10)                # translateY(±10) del diseño


def _textos_rotativos(estado):
    d = estado.get("datos") or {}
    L = [d.get("proximo_evento"), d.get("ventana_activa")]
    L = [s for s in L if isinstance(s, str) and s.strip()]
    return L                      # solo lo que hay de verdad: el estado del oído ya lo dice el interruptor


def partir_hora(s):
    """"Reunión · 14:30" o "14:30 Reunión" -> ("14:30", "Reunión"); sin hora -> ("", s)."""
    import re
    m = re.match(r"^\s*(\d{1,2}:\d{2})\s*[·\-–]?\s*(.+)$", s) or None
    if m:
        return m.group(1), m.group(2).strip()
    m = re.match(r"^(.*?)\s*[·]\s*(\d{1,2}:\d{2})\s*$", s)
    if m and m.group(1):
        return m.group(2), m.group(1).strip()
    return "", s


def _pildora(cr, x, y, w, h):
    cr.new_path()
    r = h / 2
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, math.pi / 2)
    cr.arc(x + r, y + r, r, math.pi / 2, 1.5 * math.pi)
    cr.close_path()


# botón de charla (maqueta .bc): padding 0 10, gap 6, borde 1, texto t12/500, iconos de 7-9 px de alto
BC_PAD, BC_GAP, BC_BORDE = S(10), S(6), S(1)
BC_BARRA_W, BC_BARRA_GAP, BC_BARRA_H = S(2), S(2), S(9)
BC_MIC = S(7)


def modo_boton(est):
    """"on" | "off" | "pausa" del botón a partir del estado visual."""
    return "off" if est == "apagada" else "pausa" if est == "pausada" else "on"


BOTON_PUNTO = S(8)          # el punto del botón Oído (hueco = apagado, lavanda con halo = prendido)
_OIDO_BOTON = {"desde": None}   # epoch desde que el oído está prendido (lo fija dibujar_fila); da el h:mm:ss del botón


def _nombre_boton(modo):
    return "Oído"


SW_W, SW_H = S(30), S(15)      # interruptor del botón Oído (pista); la perilla se desliza de izquierda (apagado) a derecha (prendido)


def ancho_boton(cr, modo):
    """Botón Oído = la palabra "Oído" + un interruptor que se desliza. Ancho fijo para los tres modos."""
    return 2 * BC_BORDE + 2 * BC_PAD + medir(cr, "Oído", T12, 400) + BC_GAP + SW_W


NM_TEXTO = "No molestar"
NM_BANDERA = os.environ.get("VOZ_MODO_CLASE") or os.path.expanduser("~/.cache/voz/modo-clase")   # la misma bandera del modo clase: Lexa no habla ni avisa


def ancho_boton_max(cr=None):
    cr = cr or _scratch()
    return max(ancho_boton(cr, m) for m in ("on", "off", "pausa"))


def _boton(cr, x, y, w, h, modo, t):
    b = BC_BORDE
    on = modo == "on"
    cy = y + h / 2
    ix = x + b + BC_PAD
    base = _linea_base(cr, cy, T12, 500)
    wt = texto_base(cr, "Oído", ix, base, T12, TXT + (0.62,), 400)
    sx, sy = ix + wt + BC_GAP, cy - SW_H / 2
    _pildora(cr, sx, sy, SW_W, SW_H)                 # pista: gris oscuro apagado, lavanda prendido
    if on:
        cr.set_source_rgba(*LAV, 0.85)
    else:
        cr.set_source_rgba(*TXT, 0.13)
    cr.fill()
    r = SW_H / 2 - S(2)
    px = sx + SW_H / 2 + (SW_W - SW_H if on else 0)
    cr.new_path()
    cr.arc(px, cy, r, 0, 2 * math.pi)
    cr.set_source_rgba(*TXT, 1) if on else cr.set_source_rgba(*TXT, 0.78)
    cr.fill()


# ---- texto alineado por línea base (como CSS: caja de línea centrada, medias holguras iguales)
_MEMO_METR = {}


def _metr(cr, px, peso=400, mono=False):
    if not _sin_escala(cr):
        return _metr_(cr, px, peso, mono)
    k = (px, peso, mono)
    v = _MEMO_METR.get(k)
    if v is None:
        v = _MEMO_METR[k] = _metr_(cr, px, peso, mono)
    return v


def _metr_(cr, px, peso=400, mono=False):
    lo = layout(cr, "Hg", px, peso, mono)
    if lo is None:
        return px * 1.2, px * 0.95
    return lo.get_size()[1] / Pango.SCALE, lo.get_baseline() / Pango.SCALE


def _linea_base(cr, cy, px, peso=400, mono=False):
    """y de la línea base de un texto cuya caja de línea está centrada en cy."""
    h, b = _metr(cr, px, peso, mono)
    return cy - h / 2 + b


def texto_base(cr, s, x, base, px, color=TXT, peso=400, mono=False):
    h, b = _metr(cr, px, peso, mono)
    return texto(cr, s, x, base - b, px, color, peso, mono)[0]


def _ticker_item(cr, s, x, base, ancho, alfa):
    """Hora en DM Mono Medium (color pleno) + texto en Figtree 400 a 70 %, con elipsis si no cabe."""
    hora, resto = partir_hora(s)
    if hora:
        w = texto_base(cr, hora, x, base, T12, TXT + (alfa,), 500, True) + S(6)
        x, ancho = x + w, ancho - w
    if ancho <= 0:
        return
    lo = layout(cr, resto, T14, 400)
    if lo is None:
        texto_base(cr, resto, x, base, T14, TXT + (0.70 * alfa,))
        return
    sobra = lo.get_size()[0] / Pango.SCALE > ancho     # no cabe: se desvanece en el borde en vez de cortarse con «…»
    cr.save()
    cr.new_path()
    cr.rectangle(x, base - S(20), ancho, S(40))
    cr.clip()
    cr.push_group()
    cr.set_source_rgba(*TXT, 0.70 * alfa)
    cr.move_to(x, base - lo.get_baseline() / Pango.SCALE)
    PangoCairo.show_layout(cr, lo)
    cr.pop_group_to_source()
    if sobra:
        mk = cairo.LinearGradient(x + ancho - S(28), 0, x + ancho, 0)
        mk.add_color_stop_rgba(0, 0, 0, 0, 1)
        mk.add_color_stop_rgba(1, 0, 0, 0, 0)
        cr.mask(mk)
    else:
        cr.paint()
    cr.restore()
    cr.new_path()


def boton_x(cr, ox=FILA_X):
    """x del botón Oído: justo después de Nudo | Lexa Agent | separador (opción B: el interruptor no se mueve nunca)."""
    gap = S(12)
    esp = medir(cr, "a a", T16, 600) - medir(cr, "aa", T16, 600)
    return ox + NUDO + gap + medir(cr, "Lexa", T16, 600) + esp + medir(cr, "Agent", T16, 400) + gap + S(1) + gap


TICK_SLOT = S(190)       # ancho reservado al texto rotativo cuando hay algo que decir


_MEMO_GEOM = {}


def geom_grupo(cr, estado, ox, ancho, chip_w=0):
    """Memoizado cuando el estado trae hay_texto (solo depende de eso y de medidas ya memoizadas)."""
    hay = estado.get("hay_texto")
    if hay is None:
        return _geom_grupo(cr, estado, ox, ancho, chip_w)
    k = (bool(hay), ox, ancho, chip_w, TICK_SLOT)
    v = _MEMO_GEOM.get(k)
    if v is None:
        if len(_MEMO_GEOM) > 500:
            _MEMO_GEOM.clear()
        v = _MEMO_GEOM[k] = _geom_grupo(cr, estado, ox, ancho, chip_w)
    return dict(v)


def _geom_grupo(cr, estado, ox, ancho, chip_w=0):
    """Versión 1: la cápsula [Nudo + Lexa Agent | Oído] va fija en el centro exacto de la fila; el texto (si hay) y la música
    cuelgan a su derecha, a 12 px. Lo de la derecha no mueve nunca la cápsula; si no cabe, el texto se acorta o se va."""
    gap = S(12)
    cap = boton_x(cr, 0.0) + ancho_boton(cr, "on") + S(12)         # de 6 px antes del Nudo a 6 px después del botón
    hay = estado.get("hay_texto")
    if hay is None:
        hay = bool(_textos_rotativos(estado))
    gx = ox + (ancho - cap) / 2
    x1 = gx + cap
    disp = ox + ancho - x1 - gap - ((gap + chip_w) if chip_w else 0)
    slot = min(TICK_SLOT, disp) if hay and disp >= S(48) else 0
    x = x1 + ((gap + slot) if slot else 0)
    return {"ox": gx + S(6), "cap_x0": gx, "cap_x1": x1, "slot_x0": x1 + gap, "slot": slot,
            "chip_x": (x + gap) if chip_w else None}


def dibujar_fila(cr, estado, t, ox=FILA_X, oy=BARRA["y0"], ancho=FILA_W, alto=BARRA["yb"] - BARRA["y0"]):
    """Contenido de la fila de la barra, SIN fondo: Nudo | Lexa Agent | separador | texto rotativo | botón charla.
    estado: dict (estado, nivel_mic, datos, y opcional "charla": "on"|"off"|"pausa"). Centrada en y = oy + alto/2."""
    est = estado.get("estado", "oido")
    nivel = float(estado.get("nivel_mic") or 0.0)
    modo = estado.get("charla") or modo_boton(est)
    _OIDO_BOTON["desde"] = estado.get("oido_desde")
    cy = oy + alto / 2
    gap = S(12)
    gg = geom_grupo(cr, estado, ox, ancho, estado.get("chip_w") or 0)
    ox = gg["ox"]
    x = ox
    if estado.get("capsula_lexa"):        # panel abierto: cápsula SEL detrás del Nudo y "Lexa Agent" (.lx[aria-expanded=true])
        wl = medir(cr, "Lexa", T16, 600) + medir(cr, "a a", T16, 600) - medir(cr, "aa", T16, 600) + medir(cr, "Agent", T16, 400)
        ch = min(alto * 0.78, S(36))
        _pildora(cr, x - S(6), cy - ch / 2, S(6) + NUDO + gap + wl + S(10), ch)
        cr.set_source_rgba(1, 1, 1, 0.12)
        cr.fill()
    dibujar_nudo(cr, x + NUDO / 2, cy, t, est, nivel)
    if estado.get("oido"):                # oído prendido: punto lavanda fijo junto al Nudo (el micrófono está abierto)
        pr = S(3)
        px_, py_ = x + NUDO - pr * 0.4, cy - NUDO / 2 + pr * 0.4
        cr.new_path()
        cr.arc(px_, py_, pr + S(1.5), 0, 2 * math.pi)       # aro negro: lo separa del Nudo
        cr.set_source_rgba(0, 0, 0, 1)
        cr.fill()
        cr.arc(px_, py_, pr, 0, 2 * math.pi)
        cr.set_source_rgba(*LAV, 1)
        cr.fill()
    x += NUDO + gap
    base = _linea_base(cr, cy, T16, 600)
    w1 = texto_base(cr, "Lexa", x, base, T16, TXT, 600)
    esp = medir(cr, "a a", T16, 600) - medir(cr, "aa", T16, 600)
    w2 = texto_base(cr, "Agent", x + w1 + esp, base, T16, TXT2, 400)
    x += w1 + esp + w2 + gap
    bw, bh = ancho_boton(cr, modo), BOTON_H
    # control segmentado: [Nudo + Lexa Agent | Oído] en una sola cápsula con una división (opción C)
    ch_ = min(alto * 0.78, S(36))
    cx0, cx1 = gg["cap_x0"], gg["cap_x1"]
    # sin cápsula de fondo (2026-11-13): solo el separador
    x += S(1) + gap
    bx = x
    _boton(cr, bx, cy - bh / 2, bw, bh, modo, t)
    # texto rotativo: deslizamiento de 10 px de diseño en 280 ms
    x0, x1 = gg["slot_x0"], gg["slot_x0"] + gg["slot"]
    L = _textos_rotativos(estado)
    if not L:
        return
    k, f = int(t // ROTA_CADA), t % ROTA_CADA
    tb = _linea_base(cr, cy, T14, 400)
    cr.save()
    cr.rectangle(x0, cy - S(10), x1 - x0, S(20))   # caja del ticker: 20 px de diseño, overflow oculto
    cr.clip()
    if f < ROTA_DUR and len(L) > 1:
        u = _ease(f / ROTA_DUR)
        _ticker_item(cr, L[(k - 1) % len(L)], x0, tb - ROTA_DESPL * u, x1 - x0, 1 - u)
        _ticker_item(cr, L[k % len(L)], x0, tb + ROTA_DESPL * (1 - u), x1 - x0, u)
    else:
        _ticker_item(cr, L[k % len(L)], x0, tb, x1 - x0, 1.0)
    cr.restore()


# ---------------------------------------------------------------- composición
class Ctx:
    """Estado de animación entre cuadros."""

    def __init__(self):
        self.pw, self.ph = Resorte(PW * 0.8), Resorte(0.0)
        self.t_prev = None
        self.escena = None
        self.t_abre = None   # cuándo se abrió el panel
        self.t_cierra = None  # cuándo empezó a apagarse el contenido
        self.datos_ult = {}   # datos del último cuadro con escena: el contenido se apaga con lo mismo que mostraba
        self.sub_texto, self.sub_t0 = None, 0.0   # subtítulo en curso (la cinta lo reinicia al cambiar)


def escena_de(estado):
    if estado.get("escena") == "aviso":   # un aviso abierto manda sobre escuchando/pensando/cinta
        return "aviso"
    if estado.get("escena") == "cinta" or oido_prendido(estado):   # oído abierto: la tira, también en hablando
        return "cinta"
    e = estado.get("estado")
    if e in ("escuchando", "pensando"):
        return e
    n = estado.get("escena")
    return n if n in ESCENAS else None


def _datos_escena(estado):
    datos = dict(estado.get("datos") or {})
    for k in ("parcial", "palabras", "pasos", "paso", "nivel_mic", "subtitulo", "oido_seg"):
        if k in estado:
            datos.setdefault(k, estado[k])
    datos["estado_visual"] = estado.get("estado")   # lo que pinta la tira (el Nudo y el espacio central)
    return datos


def _seg_subtitulo(ctx, datos, t):
    """Segundos desde que empezó el subtítulo actual (sin marca de palabra, el karaoke avanza con el tiempo)."""
    sub = datos.get("subtitulo")
    txt = sub.get("texto") if isinstance(sub, dict) else sub
    txt = str(txt or "")
    if txt != ctx.sub_texto:
        ctx.sub_texto, ctx.sub_t0 = txt, t
    return t - ctx.sub_t0


def render_superficie(cr, estado, t, ctx, fila=True):
    """Compone el cuadro: panel (y>=yb) con resorte, contenido tardío y escalonado, y la fila de arriba."""
    yb = BARRA["yb"]
    dt = 0.0 if ctx.t_prev is None else min(0.05, max(0.0, t - ctx.t_prev))
    ctx.t_prev = t
    nombre = escena_de(estado)
    if nombre:
        ctx.escena = nombre
        if ctx.t_abre is None:
            ctx.t_abre = t
        ctx.t_cierra = None
        ctx.datos_ult = _datos_escena(estado)
        ctx.ph.objetivo = alto_escena(nombre, ctx.datos_ult)
        ctx.pw.objetivo = ancho_escena(nombre)
    elif ctx.escena and ctx.ph.valor > 0.3:
        if ctx.t_cierra is None:
            ctx.t_cierra = t
        if t - ctx.t_cierra >= 0.12:  # primero se apaga el contenido (120 ms), luego se recoge la forma
            ctx.ph.objetivo = 0.0
    if dt > 0:
        ctx.pw.paso(dt)
        ctx.ph.paso(dt)
    if not nombre and ctx.ph.objetivo == 0 and ctx.ph.valor < 0.3:
        ctx.ph.valor, ctx.ph.vel, ctx.escena, ctx.t_abre = 0.0, 0.0, None, None
        ctx.pw.valor = PW * 0.8
    ph, pw = ctx.ph.valor, ctx.pw.valor
    if ph > 0.3:
        cr.save()
        cr.rectangle(0, yb, SW, SH - yb)
        cr.clip()
        camino_panel(cr, yb, CX, pw, ph)
        cr.set_source_rgba(*VIDRIO)
        cr.fill_preserve()
        cr.new_path()
        camino_panel(cr, yb, CX, pw, ph, cerrar=False)
        cr.set_source_rgba(*BORDE)
        cr.set_line_width(1)
        cr.stroke()
        cr.restore()
        fn = ESCENAS[ctx.escena][1]
        prog = t - ctx.t_abre - 0.08  # el contenido entra 80 ms después de la forma
        alfa = 1.0 if ctx.t_cierra is None else max(0.0, 1 - (t - ctx.t_cierra) / 0.12)
        anc = ancho_escena(ctx.escena)
        if prog > -0.001 and alfa > 0:
            cr.save()
            cr.rectangle(CX - pw / 2, yb, pw, ph)
            cr.clip()
            cr.translate(CX - anc / 2, yb)
            cr.push_group()
            datos = _datos_escena(estado) if nombre else dict(ctx.datos_ult)
            if ctx.escena == "cinta":
                datos["sub_seg"] = _seg_subtitulo(ctx, datos, t)
            alto_esc = alto_escena(ctx.escena, datos)
            fn(cr, datos, anc, alto_esc, t, max(0.0, prog))
            cr.pop_group_to_source()
            cr.paint_with_alpha(alfa)
            cr.restore()
        # tabla: tarjeta aparte bajo la tira, fuera del recorte del panel (10 px de separación)
        if ctx.escena == "cinta" and prog > -0.001 and alfa > 0 and tabla_de(ctx.datos_ult):
            cr.save()
            cr.translate(CX - CINTA_W / 2, yb + CINTA_H + CINTA_GAP)
            cr.push_group()
            dibujar_tarjeta(cr, ctx.datos_ult)
            cr.pop_group_to_source()
            cr.paint_with_alpha(alfa)
            cr.restore()
    if fila:
        if FILA_CON_FONDO:
            dibujar_fondo_fila(cr)
        dibujar_fila(cr, estado, t)
    return ctx


def dibujar_fondo_fila(cr):
    """Cápsula propia de la fila fuera de Hyprland (FILA_CON_FONDO)."""
    y0, yb = BARRA["y0"], BARRA["yb"]
    x0, w = FILA_X, FILA_W
    _pildora(cr, x0, y0, w, yb - y0)
    cr.set_source_rgba(*FONDO_FILA)
    cr.fill_preserve()
    cr.set_source_rgba(*BORDE)
    cr.set_line_width(1)
    cr.stroke()
