"""Piezas visuales de los menús de la tanda 3 (v4 × K): fila, tile, interruptor `sw`, deslizador `desl`, botón `btn`,
segmentado, vacío y anillo de foco. Cairo puro, sin GTK; texto con los mismos ayudantes que los avisos."""
import math

from . import colores as C, iconos, medidas as M
from .avisos import vista as V

Si = M.Si
PAD_X, PAD_ARRIBA, PAD_ABAJO, GAP = Si(16), Si(14), Si(16), Si(12)       # 23, 20, 23, 17
FILA_H, FILA_R, FILA_ICONO = Si(40), Si(10), Si(28)                       # 56, 14, 40
TILE_R, TILE_ICONO, TILE_H = Si(16), Si(32), Si(46)
CARD_R = Si(14)                                                           # 20: radio de las tarjetas de vidrio (avisos, listas)                       # 23, 45, 65
SW_W, SW_H, SW_PERILLA = Si(38), Si(22), Si(18)                           # 54, 31, 25
DESL_H, DESL_R = Si(28), Si(14)                                           # 40, 20
BTN_H, BTN_CHICO = Si(32), Si(28)                                         # 45, 40
T_TIT, T_SEC, T_MONO, T_GRUPO, T_HDR, T_GRANDE = Si(14), Si(13), Si(12), Si(12), Si(15), Si(34)   # 20, 18, 17, 17, 21, 48
ICONO_G = Si(14)                                                          # 20 (icono en círculo)
T_TILE, T_TILE_SUB, T_SEC_ET, T_FUENTE_ET = Si(13), Si(12), Si(12), Si(11)   # 18, 17, 17, 16
T_FILA_SUB = Si(12)                                                        # 17
T_CODE, LH_CODE = Si(12), Si(18)                                          # 17, 25: código del pie (12 px / 1.5)
FUENTE_PAD_X, FUENTE_PAD_ARR, FUENTE_PAD_AB, FUENTE_GAP = Si(20), Si(10), Si(12), Si(3)   # 28, 14, 17, 4


# ------------------------------------------------------------------ primitivas
def rect_redondo(cr, x, y, w, h, r, col):
    V._rect_redondo(cr, x, y, w, h, r, col)


CLARO_ALFA = .09      # Raycast: la selección es un blanco translúcido plano, sin degradé, halo ni brillo
CLARO_ALFA_DESL = .22
R_SEL = Si(8)         # esquinas de lo seleccionado (botón, pestaña, día): 8 px, no píldora


def claro(cr, x, y, w, h, r, alfa=CLARO_ALFA):
    """Relleno de lo seleccionado: blanco translúcido plano (estilo Raycast). Texto e iconos encima: C.SOBRE_CLARO."""
    V._rect_redondo(cr, x, y, w, h, r, (1, 1, 1, alfa))


def circulo(cr, cx, cy, r, col):
    cr.new_path()
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.set_source_rgba(*col)
    cr.fill()


def texto(cr, s, x, y, px, col, peso=400, ancho=10 ** 4, mono=False, lineas=1, lh=None):
    V._poner_t(cr, s, x, y, px, col, peso, ancho, lineas, lh, mono)


def medir(cr, s, px, peso=400, ancho=10 ** 4, lineas=1, lh=None, mono=False):
    """(ancho, alto). Con mono=True mide en DM Mono (misma fuente con la que se dibuja: si no, el texto se corre)."""
    if not mono:
        return V._medir_t(cr, s, px, peso, ancho, lineas, lh)
    lo = V._lay(cr, s, px, peso, ancho, lineas, lh, True)
    if lo is None:
        return V._medir_t(cr, s, px, peso, ancho, lineas, lh)
    return lo.get_pixel_size()


def texto_der(cr, s, xr, y, px, col, peso=400, mono=False):
    """Texto alineado a la derecha en xr."""
    w = medir(cr, s, px, peso, mono=mono)[0]
    texto(cr, s, xr - w, y, px, col, peso, w + 6, mono)
    return w


def anillo_foco(cr, x, y, w, h, r):
    """Foco de teclado: contorno lav de 2 px alrededor de la zona."""
    cr.save()
    cr.new_path()
    r = min(r, h / 2, w / 2)
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()
    cr.set_source_rgba(*C.FOCO)
    cr.set_line_width(2)
    cr.stroke()
    cr.restore()


def fondo_zona(cr, x, y, w, h, r, hover=False, sel=False, foco=False, base=None):
    if base:
        rect_redondo(cr, x, y, w, h, r, base)
    if sel:
        rect_redondo(cr, x, y, w, h, r, C.SEL)
    elif hover:
        rect_redondo(cr, x, y, w, h, r, C.HOVER)
    if foco:
        anillo_foco(cr, x, y, w, h, r)


def icono_en_circulo(cr, nombre, x, cy, activo=True, col=None, d=FILA_ICONO):
    """Círculo de `d` px con el icono: blanco glassy si activo (como los mosaicos del Centro de control); relleno si no."""
    col = col or C.TEXTO_C
    circulo(cr, x + d / 2, cy, d / 2, (C.con_alfa(col[:3], .22) if col is not C.TEXTO_C else C.ACENTO_SUAVE) if activo else C.RELLENO)
    s = round(d * .5)
    iconos.dibujar(cr, nombre, x + (d - s) / 2, cy - s / 2, s, col)


# ------------------------------------------------------------------ widgets
def fila(cr, x, y, w, h, icono, titulo, sub=None, der=None, hover=False, foco=False, sel=False, activo=False,
         chev=False, peligro=False, check=False):
    """Fila de lista: círculo con icono, título (600), secundario (c3) y texto/valor a la derecha."""
    fondo_zona(cr, x, y, w, h, FILA_R, hover, sel, foco)
    cy = y + h / 2
    colic = C.PELIGRO if peligro else None
    if icono:
        icono_en_circulo(cr, icono, x + Si(6), cy, activo or peligro, colic)
        xt = x + Si(6) + FILA_ICONO + V.ICONO_GAP
    else:
        xt = x + Si(10)
    xr = x + w - Si(10)
    if chev:
        iconos.dibujar(cr, "chev", xr - Si(12), cy - Si(6), Si(12), C.C3)
        xr -= Si(18)
    if check:
        iconos.dibujar(cr, "check", xr - Si(14), cy - Si(7), Si(14), C.TEXTO_C)
        xr -= Si(22)
    if der:
        wd = texto_der(cr, der, xr, cy - medir(cr, der, T_MONO, 400)[1] / 2, T_MONO, C.C3, 400, True)
        xr -= wd + Si(8)
    colt = C.PELIGRO if peligro else C.TEXTO_C
    if sub:      # v4 .fila: título 500 14 px, secundario 12 px c3 con 2 px de aire
        th = medir(cr, titulo, T_TIT, 500)[1]
        sh = medir(cr, sub, T_FILA_SUB, 400)[1]
        y0 = cy - (th + sh + Si(2)) / 2
        texto(cr, titulo, xt, y0, T_TIT, colt, 500, xr - xt)
        texto(cr, sub, xt, y0 + th + Si(2), T_FILA_SUB, C.C3, 400, xr - xt)
    else:
        th = medir(cr, titulo, T_TIT, 500)[1]
        texto(cr, titulo, xt, cy - th / 2, T_TIT, colt, 500, xr - xt)


def sw(cr, x, y, on, w=SW_W, h=SW_H):
    """Interruptor 54×31 con perilla de 25 (monocromo Apple: encendido = pista clara y perilla oscura)."""
    rect_redondo(cr, x, y, w, h, h / 2, C.con_alfa((1, 1, 1), .88) if on else C.con_alfa((1, 1, 1), .16))
    px = x + w - SW_PERILLA - (h - SW_PERILLA) / 2 if on else x + (h - SW_PERILLA) / 2
    circulo(cr, px + SW_PERILLA / 2, y + h / 2, SW_PERILLA / 2, C.INV if on else C.con_alfa((1, 1, 1), .92))


def desl(cr, x, y, w, frac, icono=None, h=DESL_H, foco=False, hover=False):
    """Deslizador grueso (alto 40, radio 20): relleno claro hasta frac, icono a la izquierda."""
    frac = max(0.0, min(1.0, frac))
    rect_redondo(cr, x, y, w, h, h / 2, C.con_alfa((1, 1, 1), .09))
    filete_in(cr, x, y, w, h, h / 2, .05, False)
    if hover:
        rect_redondo(cr, x, y, w, h, h / 2, C.HOVER)
    # v4 .desl .lleno: ancho = alto + (ancho - alto) * v (el icono siempre queda sobre lo claro)
    rect_redondo(cr, x, y, h + (w - h) * frac, h, h / 2, C.con_alfa((1, 1, 1), .38))     # relleno glassy (blanco translúcido); antes .92 sólido con icono oscuro
    if icono:
        s = Si(15)
        iconos.dibujar(cr, icono, x + (h - s) / 2, y + (h - s) / 2, s, C.TEXTO_C)
    if foco:
        anillo_foco(cr, x - 2, y - 2, w + 4, h + 4, h / 2 + 2)


def btn(cr, x, y, w, h, etiqueta, prim=False, hover=False, foco=False, peligro=False):
    V._boton(cr, x, y, w, h, etiqueta, prim, hover)
    if peligro:
        rect_redondo(cr, x, y, w, h, h / 2, C.con_alfa(C.PELIGRO[:3], .18))
    if foco:
        anillo_foco(cr, x - 2, y - 2, w + 4, h + 4, h / 2 + 2)


def tile(cr, x, y, w, h, icono, titulo, sub, on, hover=False, foco=False, deshabilitado=False):
    """Tile del centro de control (v4 .tile): fondo `tile` con filete interior, radio 23, círculo de 45 (lav con icono
    oscuro si está encendido; relleno .12 si no). Título 500 13 px, secundario c3 12 px con elipsis."""
    rect_redondo(cr, x, y, w, h, TILE_R, C.TILE)
    filete_in(cr, x, y, w, h, TILE_R)
    if hover and not deshabilitado:
        rect_redondo(cr, x, y, w, h, TILE_R, C.HOVER)
    cy = y + h / 2
    d = TILE_ICONO
    xi = x + Si(10)
    circulo(cr, xi + d / 2, cy, d / 2, C.con_alfa((1, 1, 1), .38) if on else C.con_alfa((1, 1, 1), .12))      # encendido: blanco glassy
    s = Si(16)
    iconos.dibujar(cr, icono, xi + (d - s) / 2, cy - s / 2, s, C.TEXTO_C if on else (C.C3 if deshabilitado else C.TEXTO_C))
    xt = xi + d + Si(10)
    tt, ts = T_TILE, T_TILE_SUB
    th = medir(cr, titulo, tt, 500)[1]
    sh = medir(cr, sub, ts, 400)[1] if sub else 0
    y0 = cy - (th + sh + Si(1)) / 2
    col = C.C3 if deshabilitado else C.TEXTO_C
    texto(cr, titulo, xt, y0, tt, col, 500, x + w - xt - Si(10))
    if sub:
        texto(cr, sub, xt, y0 + th + Si(1), ts, C.C3, 400, x + w - xt - Si(10))
    if foco:
        anillo_foco(cr, x, y, w, h, TILE_R)


def segmentado(cr, x, y, w, h, etiquetas, sel, foco=False, hover=None, iconos_=None):
    """Control segmentado (v4 .segi): pastilla tile con filete; la opción activa rellena clara (texto oscuro); icono
    opcional de 14 px antes de cada etiqueta (500 13 px)."""
    ro = R_SEL + Si(3)                   # Apple: segmentado de esquinas redondeadas (no píldora), selección gris clara
    rect_redondo(cr, x, y, w, h, ro, C.TILE)
    filete_in(cr, x, y, w, h, ro, .06, False)
    n = max(1, len(etiquetas))
    m = Si(3)
    ancho = (w - 2 * m) / n
    px = Si(13)
    for i, e in enumerate(etiquetas):
        ox = x + m + i * ancho
        if i == sel:
            claro(cr, ox, y + m, ancho, h - 2 * m, R_SEL, .20)
        elif hover == i:
            rect_redondo(cr, ox, y + m, ancho, h - 2 * m, R_SEL, C.HOVER)
        col = C.SOBRE_CLARO if i == sel else C.C2
        tw, th = medir(cr, e, px, 500)
        ic = iconos_[i] if iconos_ and i < len(iconos_) else None
        s = Si(14)
        cw = tw + ((s + Si(6)) if ic else 0)
        if cw > ancho - Si(8):          # no entra: sin icono
            ic, cw = None, tw
        xt = ox + (ancho - cw) / 2
        if ic:
            iconos.dibujar(cr, ic, xt, y + (h - s) / 2, s, col)
            xt += s + Si(6)
        texto(cr, e, xt, y + (h - th) / 2, px, col, 500, ancho - Si(4))
    if foco:
        anillo_foco(cr, x - 2, y - 2, w + 4, h + 4, ro + 2)


def vacio(cr, w, y, s, h=Si(70)):
    tw = medir(cr, s, T_TIT, 400, w)[0]
    texto(cr, s, (w - tw) / 2, y + (h - Si(20)) / 2 - Si(4), T_TIT, C.C3, 400, w)


# ------------------------------------------------------------------ piezas del v4 (tanda 7)
LUZ_TARJETA = .08     # luz de 1 px arriba de cada tarjeta


def filete_in(cr, x, y, w, h, r, alfa=.06, luz_arriba=True):
    """--sombra-in del v4: filete interior blanco (.06) + luz de 1 px arriba (.05)."""
    cr.save()
    cr.new_path()
    r2 = max(0, min(r - .5, (h - 1) / 2, (w - 1) / 2))
    xx, yy, ww, hh = x + .5, y + .5, w - 1, h - 1
    cr.arc(xx + ww - r2, yy + r2, r2, -math.pi / 2, 0)
    cr.arc(xx + ww - r2, yy + hh - r2, r2, 0, math.pi / 2)
    cr.arc(xx + r2, yy + hh - r2, r2, math.pi / 2, math.pi)
    cr.arc(xx + r2, yy + r2, r2, math.pi, 1.5 * math.pi)
    cr.close_path()
    cr.set_source_rgba(1, 1, 1, alfa)
    cr.set_line_width(1)
    cr.stroke()
    if luz_arriba:
        cr.rectangle(x + r, y + 1, max(0, w - 2 * r), 1)
        cr.set_source_rgba(1, 1, 1, LUZ_TARJETA)
        cr.fill()
    cr.restore()


def tarjeta(cr, x, y, w, h, r=Si(14)):
    """Tarjeta interna (v4 .clima-c / .reu-c): fondo tile + filete interior."""
    rect_redondo(cr, x, y, w, h, r, C.TILE)
    filete_in(cr, x, y, w, h, r)


def sec_et(cr, x, y, w, izq, der=None, col_der=None):
    """Encabezado de sección (v4 .sec-et): 500 12 px c3, con texto opcional a la derecha (misma línea base)."""
    texto(cr, izq, x, y, T_SEC_ET, C.C3, 500, w)
    if der:
        texto_der(cr, der, x + w, y, T_SEC_ET, col_der or C.C3, 500)


def alto_sec_et(cr):
    return medir(cr, "Ag", T_SEC_ET, 500)[1]


def btn_chico(cr, x, y, h, etiqueta, icono=None, prim=False, hover=False, foco=False, px=None):
    """Botón píldora chico (v4 .btn.chico / .entrar): relleno claro con texto oscuro si prim; si no, borde filete-2.
    Devuelve el ancho."""
    px = px or Si(13)
    pad = Si(10) if icono else Si(12)
    s = Si(14)
    tw, th = medir(cr, etiqueta, px, 500)
    w = pad * 2 + tw + ((s + Si(6)) if icono else 0)
    if prim:
        claro(cr, x, y, w, h, R_SEL, .20)
        filete_in(cr, x, y, w, h, R_SEL, .08, False)
    else:
        rect_redondo(cr, x, y, w, h, R_SEL, C.RELLENO)
        filete_in(cr, x, y, w, h, R_SEL, .08, False)
    if hover:
        rect_redondo(cr, x, y, w, h, R_SEL, C.HOVER)
    col = C.SOBRE_CLARO if prim else C.TEXTO_C
    xt = x + pad
    if icono:
        iconos.dibujar(cr, icono, xt, y + (h - s) / 2, s, col)
        xt += s + Si(6)
    texto(cr, etiqueta, xt, y + (h - th) / 2, px, col, 500, tw + 4)
    if foco:
        anillo_foco(cr, x - 2, y - 2, w + 4, h + 4, R_SEL + 2)
    return w


def ancho_btn_chico(cr, etiqueta, icono=None, px=None):
    px = px or Si(13)
    return (Si(10) if icono else Si(12)) * 2 + medir(cr, etiqueta, px, 500)[0] + ((Si(14) + Si(6)) if icono else 0)


def medidor(cr, x, y, w, etiqueta, frac, valor):
    """Fila de sistema (v4 .medidor): etiqueta 44 · barra 6 px · valor mono 92 a la derecha."""
    px = Si(12)
    th = medir(cr, etiqueta, px, 400)[1]
    hb = Si(6)
    cy = y + max(th, hb) / 2
    texto(cr, etiqueta, x, cy - th / 2, px, C.C2, 400, Si(44))
    bx, bw = x + Si(44) + Si(10), w - Si(44) - Si(92) - 2 * Si(10)
    rect_redondo(cr, bx, cy - hb / 2, bw, hb, hb / 2, C.con_alfa((1, 1, 1), .10))
    if frac > 0:
        rect_redondo(cr, bx, cy - hb / 2, max(hb, bw * min(1.0, frac)), hb, hb / 2, C.C2)
    mh = medir(cr, valor, px, 500, mono=True)[1]
    texto_der(cr, valor, x + w, cy - mh / 2, px, C.C2, 500, True)


def pie_fuente(cr, w, y, h, lineas, radio):
    """Bloque 'Fuente de datos' (v4 .fuente): ancho completo, filete arriba, fondo negro .14 con las esquinas de abajo
    redondeadas como el panel; etiqueta en mayúsculas y órdenes en DM Mono ('$ ' o '# ' para notas)."""
    cr.save()
    cr.new_path()
    r = radio
    cr.move_to(0, y)
    cr.line_to(w, y)
    cr.line_to(w, y + h - r)
    cr.arc(w - r, y + h - r, r, 0, math.pi / 2)
    cr.line_to(r, y + h)
    cr.arc(r, y + h - r, r, math.pi / 2, math.pi)
    cr.close_path()
    cr.set_source_rgba(0, 0, 0, .14)
    cr.fill()
    cr.rectangle(0, y, w, 1)
    cr.set_source_rgba(*C.FILETE)
    cr.fill()
    cr.restore()
    x = FUENTE_PAD_X
    yy = y + FUENTE_PAD_ARR
    s = Si(12)
    eh = medir(cr, "FUENTE", T_FUENTE_ET, 500)[1]
    iconos.dibujar(cr, "term", x, yy + (eh - s) / 2, s, C.C3)
    texto(cr, "FUENTE DE DATOS", x + s + Si(6), yy, T_FUENTE_ET, C.C3, 500, w)
    yy += eh + FUENTE_GAP
    for l in lineas:
        nota = l.startswith("# ")
        cuerpo = l[2:] if nota else l
        pre = "# " if nota else "$ "
        pw_ = medir(cr, pre, T_CODE, 400, mono=True)[0]
        texto(cr, pre, x, yy, T_CODE, C.C3, 400, pw_ + 4, True)
        yy += _codigo(cr, cuerpo, x + pw_, yy, w - 2 * x - pw_, C.C3 if nota else C.C2) + FUENTE_GAP


def _codigo(cr, s, x, y, w, col=None, dibujar=True):
    """Orden en DM Mono 12 px / 1.5 que corta en cualquier carácter (v4 overflow-wrap:anywhere), hasta 2 renglones.
    Devuelve el alto."""
    lo = V._lay(cr, s, T_CODE, 400, w, 2, LH_CODE, True)
    if lo is None:
        if dibujar:
            texto(cr, s, x, y, T_CODE, col, 400, w, True)
        return LH_CODE
    from . import texto as T
    lo.set_wrap(T.Pango.WrapMode.WORD_CHAR)
    n = lo.get_line_count()
    if dibujar:
        cr.save()
        cr.new_path()
        cr.set_source_rgba(*col)
        cr.move_to(x, y + (LH_CODE - lo.get_pixel_size()[1] / max(1, n)) / 2 if n == 1 else y)
        T.PangoCairo.show_layout(cr, lo)
        cr.restore()
        cr.new_path()
    return max(LH_CODE, lo.get_pixel_size()[1]) if n > 1 else LH_CODE


def texto_centrado(cr, s, x, y, w, px, col, peso=400, lineas=2):
    """Párrafo centrado renglón por renglón (v4 .vacio). Devuelve el alto."""
    lo = V._lay(cr, s, px, peso, w, lineas)
    if lo is None:
        tw = medir(cr, s, px, peso, w, lineas)[0]
        texto(cr, s, x + (w - tw) / 2, y, px, col, peso, w, False, lineas)
        return medir(cr, s, px, peso, w, lineas)[1]
    from . import texto as T
    lo.set_alignment(T.Pango.Alignment.CENTER)
    cr.save()
    cr.new_path()
    cr.set_source_rgba(*col)
    cr.move_to(x, y)
    T.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()
    return lo.get_pixel_size()[1]


def iniciales(nombre):
    """Dos letras para el avatar: iniciales de las dos primeras palabras (o las dos primeras letras)."""
    pal = [p for p in "".join(ch if ch.isalnum() else " " for ch in str(nombre or "")).split() if p]
    pal = [p for p in pal if p.lower() not in ("de", "del", "la", "el", "y", "e")] or pal       # "Grupo de estudio" -> GE
    if not pal:
        return "?"
    if len(pal) == 1:
        return pal[0][:2].upper()
    return (pal[0][0] + pal[1][0]).upper()


def avatar(cr, x, y, d, nombre):
    """Avatar redondo de color estable por remitente (v4 .av-i): iniciales oscuras sobre la paleta lav/menta/ámbar/rosa."""
    circulo(cr, x + d / 2, y + d / 2, d / 2, C.con_alfa((1, 1, 1), .12))
    px = int(d * .38)
    s = iniciales(nombre)
    tw, th = medir(cr, s, px, 600)
    texto(cr, s, x + (d - tw) / 2, y + (d - th) / 2, px, C.C2, 600, d)


def etiqueta(cr, x, y, s, px=None, col=None):
    """Chip de etiqueta (p. ej. Facultad): píldora gris de vidrio con texto claro. Devuelve su ancho."""
    px = px or Si(11)
    col = col or C.C2
    tw, th = medir(cr, s, px, 500)
    w, h = tw + Si(12), th + Si(4)
    rect_redondo(cr, x, y, w, h, h / 2, C.con_alfa((1, 1, 1), .10))
    texto(cr, s, x + Si(6), y + Si(2), px, col, 500, tw + 2)
    return w


def ancho_etiqueta(cr, s, px=None):
    return medir(cr, s, px or Si(11), 500)[0] + Si(12)
