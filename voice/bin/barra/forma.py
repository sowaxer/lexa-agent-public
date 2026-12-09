"""Forma única barra + panel (camino Cairo), sombra cacheada y región de entrada. Sin GTK."""
from math import pi

import cairo

from . import colores, medidas as M


def camino(cr, pw, ph, cx, x0=M.X0, y0=M.Y0, x1=M.X1, yb=M.YB, r=M.R):
    """Barra con panel colgando (filetes cóncavos). ph<0.5 -> solo la barra. Especificación §1.6."""
    f = min(M.FILETE, ph * .6)
    r2 = min(M.R2, ph / 2, pw / 2)
    a = max(x0 + r + f, cx - pw / 2)
    b = min(x1 - r - f, cx + pw / 2)
    cr.new_path()
    cr.move_to(x0 + r, y0)
    cr.line_to(x1 - r, y0)
    cr.arc(x1 - r, y0 + r, r, -pi / 2, 0)
    cr.line_to(x1, yb - r)
    cr.arc(x1 - r, yb - r, r, 0, pi / 2)
    if ph >= .5:
        cr.line_to(b + f, yb)
        cr.arc_negative(b + f, yb + f, f, -pi / 2, pi)      # filete cóncavo derecho
        cr.line_to(b, yb + ph - r2)
        cr.arc(b - r2, yb + ph - r2, r2, 0, pi / 2)
        cr.line_to(a + r2, yb + ph)
        cr.arc(a + r2, yb + ph - r2, r2, pi / 2, pi)
        cr.line_to(a, yb + f)
        cr.arc_negative(a - f, yb + f, f, 0, -pi / 2)       # filete cóncavo izquierdo
    cr.line_to(x0 + r, yb)
    cr.arc(x0 + r, yb - r, r, pi / 2, pi)
    cr.line_to(x0, y0 + r)
    cr.arc(x0 + r, y0 + r, r, pi, 3 * pi / 2)
    cr.close_path()


LUZ_SUPERIOR = .10      # alfa extra del borde en el canto de arriba (suma al hairline blanco al 10 %)


def pintar_vidrio(cr, pw, ph, cx, prueba=False):
    """Relleno de vidrio + hairline de 1 lp. La línea se traza con clip a la forma y ancho 2: queda 1 px
    entero DENTRO del borde (alineada a la grilla física, sin media fila difusa)."""
    cr.save()
    camino(cr, pw, ph, cx)
    cr.set_source_rgba(*colores.vidrio(prueba))
    cr.fill_preserve()
    if not prueba:
        cr.set_source_rgba(*colores.VELO)
        cr.fill_preserve()
    if ph >= .5:                       # panel abierto: la parte que cuelga va opaca (se lee), solo la barra queda de vidrio
        cr.save()
        cr.clip()
        cr.rectangle(0, M.YB, M.SUPERFICIE_W, M.SUPERFICIE_H)
        cr.set_source_rgba(*colores.PANEL_OPACO)
        cr.fill()
        cr.restore()
        camino(cr, pw, ph, cx)
    cr.clip_preserve()
    cr.set_source_rgba(*colores.HAIRLINE)
    cr.set_line_width(2)
    cr.stroke_preserve()
    # luz superior: el borde se aviva arriba y se apaga hacia abajo (la luz cae desde arriba, como en una pieza de vidrio)
    luz = cairo.LinearGradient(0, M.Y0, 0, M.Y0 + M.BARRA_H * .7)
    luz.add_color_stop_rgba(0, 1, 1, 1, LUZ_SUPERIOR)
    luz.add_color_stop_rgba(1, 1, 1, 1, 0)
    cr.set_source(luz)
    cr.stroke()
    cr.restore()


# ------------------------------------------------------------------ sombra
ESCALA_SOMBRA = 4          # la máscara se calcula a 1/4: la sombra es difusa, no hace falta más
_cache_sombra = {}


def _caja_1d(datos, n, radio):
    """Desenfoque de caja de radio entero sobre una lista de n valores (ventana deslizante, bordes en 0)."""
    out = [0.0] * n
    ventana = 2 * radio + 1
    s = sum(datos[0:radio + 1])
    for i in range(n):
        out[i] = s / ventana
        j = i + radio + 1
        if j < n:
            s += datos[j]
        k = i - radio
        if k >= 0:
            s -= datos[k]
    return out


def desenfoque_caja(mascara, w, h, radio, pasadas=3):
    """Desenfoque de caja (3 pasadas ~ gaussiano) sobre una máscara A8 (bytearray w*h). Devuelve bytearray."""
    try:
        return _caja_numpy(mascara, w, h, radio, pasadas)
    except ImportError:
        pass
    filas = [[float(v) for v in mascara[y * w:(y + 1) * w]] for y in range(h)]
    for _ in range(pasadas):
        filas = [_caja_1d(f, w, radio) for f in filas]
        cols = [_caja_1d([filas[y][x] for y in range(h)], h, radio) for x in range(w)]
        filas = [[cols[x][y] for x in range(w)] for y in range(h)]
    out = bytearray(w * h)
    for y in range(h):
        base = y * w
        for x in range(w):
            out[base + x] = min(255, int(filas[y][x] + .5))
    return out


def _caja_numpy(mascara, w, h, radio, pasadas):
    """Misma caja con numpy (suma acumulada): ~100x más rápida. Si no hay numpy, ImportError -> camino puro."""
    import numpy as np
    a = np.frombuffer(bytes(mascara), dtype=np.uint8).reshape(h, w).astype(np.float64)
    v = 2 * radio + 1
    for _ in range(pasadas):
        for eje in (1, 0):
            p = np.pad(a, [(radio, radio) if i == eje else (0, 0) for i in (0, 1)])
            c = np.cumsum(p, axis=eje)
            c = np.concatenate([np.zeros_like(np.take(c, [0], axis=eje)), c], axis=eje)
            n = a.shape[eje]
            a = (np.take(c, range(v, v + n), axis=eje) - np.take(c, range(0, n), axis=eje)) / v
    return bytearray(np.clip(a + .5, 0, 255).astype(np.uint8).tobytes())


def _mascara(pw, ph, cx, e):
    w, h = M.SUPERFICIE_W // e, M.SUPERFICIE_H // e
    sf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    cr = cairo.Context(sf)
    cr.scale(1 / e, 1 / e)
    camino(cr, pw, ph, cx)
    cr.set_source_rgba(0, 0, 0, 1)
    cr.fill()
    sf.flush()
    stride = sf.get_stride()
    d = bytes(sf.get_data())
    return bytearray(b"".join(d[y * stride:y * stride + w] for y in range(h))), w, h


# v4: <path fill=rgba(0,0,0,.16) filter=feDropShadow(dy 1, σ 1.5, .28) + feDropShadow(dy 14, σ 20, .38)>, × K
SOMBRA_BASE = .16
SOMBRA_ALFA, SOMBRA_RADIO, SOMBRA_DY = SOMBRA_BASE * .38, M.Si(20), M.Si(14)      # .061, 28, 20
CONTACTO_ALFA = SOMBRA_BASE * .28                                                  # .045 (dy 1, σ 2)


def _recomponer_puro(suave, fino, w, h, off, alfa):
    out = bytearray(w * h)
    for y in range(h):
        ys = y - off
        for x in range(w):
            v = suave[ys * w + x] * alfa if 0 <= ys < h else 0.0
            c = fino[y * w + x] * CONTACTO_ALFA
            out[y * w + x] = min(int(.40 * 255), int(v + c + .5))   # tope: alfa < .40
    return out


def _recomponer(suave, fino, w, h, off, alfa):
    """Sombra suave desplazada `off` filas + contacto, con tope .40. numpy (mismo resultado, ~100x más rápido) o puro."""
    try:
        import numpy as np
    except ImportError:
        return _recomponer_puro(suave, fino, w, h, off, alfa)
    S_ = np.frombuffer(bytes(suave), dtype=np.uint8).reshape(h, w).astype(np.float64)
    F_ = np.frombuffer(bytes(fino), dtype=np.uint8).reshape(h, w).astype(np.float64)
    D_ = np.zeros((h, w))
    if 0 <= off < h:
        D_[off:] = S_[:h - off] * alfa
    elif -h < off < 0:
        D_[:h + off] = S_[-off:] * alfa
    return bytearray(np.minimum(int(.40 * 255), np.floor(D_ + F_ * CONTACTO_ALFA + .5)).astype(np.uint8).tobytes())


def sombra_superficie(pw, ph, cx, alfa=SOMBRA_ALFA, radio=SOMBRA_RADIO, dy=SOMBRA_DY):
    """ImageSurface A8 (tamaño de la superficie) con la sombra de la forma, como el v4: desenfoque ancho (σ 28, dy 20,
    alfa .061) + contacto (σ ~2, dy 1, alfa .045). Cacheada por (pw, ph, cx) redondeados. Alfa siempre < .40."""
    if ph < .5:                                   # camino(): ph<.5 es solo la barra, no depende de pw ni cx
        pw, ph, cx = M.PW0, 0.0, M.CX
    clave = (round(pw), round(ph), round(cx), alfa, radio, dy)
    if clave in _cache_sombra:
        return _cache_sombra[clave]
    e = ESCALA_SOMBRA
    m, w, h = _mascara(round(pw), round(ph), round(cx), e)
    suave = desenfoque_caja(m, w, h, max(1, radio // e // 2 + 1))   # 3 pasadas de caja de radio ~ radio/2e
    fino = desenfoque_caja(m, w, h, 1, 1)
    # recompone: sombra suave desplazada dy, contacto desplazado 1 px lógico (~0 a esta escala)
    off = int(round(dy / e))
    out = _recomponer(suave, fino, w, h, off, alfa)
    sf = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    stride = sf.get_stride()
    buf = sf.get_data()
    for y in range(h):
        buf[y * stride:y * stride + w] = bytes(out[y * w:(y + 1) * w])
    sf.mark_dirty()
    if len(_cache_sombra) > 8:
        _cache_sombra.clear()
    _cache_sombra[clave] = sf
    return sf


def pintar_sombra(cr, pw, ph, cx):
    """Pinta la sombra (máscara a 1/4 reescalada con filtro bilineal) con el color negro."""
    sf = sombra_superficie(pw, ph, cx)
    cr.save()
    cr.scale(ESCALA_SOMBRA, ESCALA_SOMBRA)
    cr.set_source_rgba(0, 0, 0, 1)
    pat = cairo.SurfacePattern(sf)
    pat.set_filter(cairo.FILTER_BILINEAR)
    cr.mask(pat)
    cr.restore()


# ------------------------------------------------------------------ región de entrada
def region_entrada(pw=0.0, ph=0.0, cx=M.CX):
    """Rectángulos (x, y, w, h) enteros que reciben clics: la barra y, si hay panel, el panel (con filetes).
    Fuera de eso el clic pasa a lo que haya debajo."""
    rects = [(M.X0, M.Y0, M.X1 - M.X0, M.BARRA_H)]
    if ph is not None and ph > .5:
        f = min(M.FILETE, ph * .6)
        x0 = max(0, int(cx - pw / 2 - f))
        x1 = min(M.SUPERFICIE_W, int(-(-(cx + pw / 2 + f) // 1)))
        y1 = min(M.SUPERFICIE_H, int(-(-(M.YB + ph) // 1)))
        rects.append((x0, M.YB, x1 - x0, y1 - M.YB))
    return rects


def en_rects(rects, x, y):
    return any(rx <= x < rx + rw and ry <= y < ry + rh for rx, ry, rw, rh in rects)
