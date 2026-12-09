"""Carátula de la música con Cairo: lee la imagen de la caché (PNG con cairo; JPEG con GdkPixbuf si está) y la
dibuja con esquinas redondeadas; si no hay imagen (todavía bajando, falló, sin red) pinta un degradé estable
derivado del título (como la función `arte()` de la maqueta HTML). Sin GTK: GdkPixbuf se importa suelto y es opcional."""
import hashlib
import math
import os

import cairo

_CACHE = {}          # (ruta, mtime, lado) -> ImageSurface | None
_TOPE = 24


def _desde_pixbuf(ruta, lado):
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, lado, lado, False)
    except Exception:
        return None
    w, h, rs, nc, alfa = pb.get_width(), pb.get_height(), pb.get_rowstride(), pb.get_n_channels(), pb.get_has_alpha()
    px = pb.get_pixels()
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    st, buf = sf.get_stride(), bytearray(sf.get_stride() * h)
    for y in range(h):
        o, d = y * rs, y * st
        for x in range(w):
            r, g, b = px[o], px[o + 1], px[o + 2]
            a = px[o + 3] if alfa else 255
            if a != 255:
                r, g, b = r * a // 255, g * a // 255, b * a // 255
            buf[d:d + 4] = bytes((b, g, r, a))
            o += nc
            d += 4
    sf.flush()
    sf.get_data()[:] = bytes(buf)
    sf.mark_dirty()
    return sf


def cargar(ruta, lado):
    """ImageSurface cuadrada de `lado` px con la imagen (recorte centrado), o None si no se puede leer."""
    if not ruta or not os.path.isfile(ruta):
        return None
    try:
        clave = (ruta, os.path.getmtime(ruta), int(lado))
    except OSError:
        return None
    if clave in _CACHE:
        return _CACHE[clave]
    lado = int(lado)
    fuente = None
    try:
        with open(ruta, "rb") as f:
            cab = f.read(8)
        if cab.startswith(b"\x89PNG"):
            fuente = cairo.ImageSurface.create_from_png(ruta)
    except (OSError, cairo.Error):
        fuente = None
    if fuente is None:
        fuente = _desde_pixbuf(ruta, lado)
    if fuente is not None:
        sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, lado, lado)
        cr = cairo.Context(sf)
        w, h = fuente.get_width(), fuente.get_height()
        e = lado / min(w, h)
        cr.scale(e, e)
        cr.set_source_surface(fuente, -(w - lado / e) / 2, -(h - lado / e) / 2)
        cr.get_source().set_filter(cairo.FILTER_BEST)
        cr.paint()
        fuente = sf
    if len(_CACHE) >= _TOPE:
        _CACHE.clear()
    _CACHE[clave] = fuente
    return fuente


def colores_arte(titulo):
    """Tres colores estables (oscuro, medio, claro) a partir del título."""
    h = hashlib.sha1((titulo or "").encode("utf-8")).digest()
    tono = h[0] / 255.0

    def hsl(t, s, l):
        a = s * min(l, 1 - l)

        def f(n):
            k = (n + t * 12) % 12
            return l - a * max(-1, min(k - 3, 9 - k, 1))
        return (f(0), f(8), f(4))
    return hsl(tono, .45, .22), hsl((tono + .08) % 1, .55, .42), hsl((tono + .16) % 1, .6, .66)


def _camino(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def pintar(cr, x, y, lado, radio, tapa, titulo, sombra=False, escala=1.0):
    """Dibuja la carátula (imagen de `tapa` o degradé del título) en un cuadrado de `lado`, esquinas `radio`.
    escala < 1 la achica hacia su centro (la tapa se achica al pausar, como en la maqueta)."""
    cr.save()
    if escala != 1.0:
        cr.translate(x + lado / 2, y + lado / 2)
        cr.scale(escala, escala)
        cr.translate(-(x + lado / 2), -(y + lado / 2))
    if sombra:
        for i, (dy, a) in enumerate(((10, .10), (6, .14), (2, .16))):
            cr.new_path()
            _camino(cr, x - 1, y + dy, lado + 2, lado, radio + 1)
            cr.set_source_rgba(0, 0, 0, a)
            cr.fill()
    cr.new_path()
    _camino(cr, x, y, lado, lado, radio)
    cr.clip_preserve()
    img = cargar(tapa, lado)
    if img is not None:
        cr.set_source_surface(img, x, y)
        cr.paint()
    else:
        c0, c1, c2 = colores_arte(titulo)
        g = cairo.LinearGradient(x, y, x + lado, y + lado)
        g.add_color_stop_rgb(0, *c0)
        g.add_color_stop_rgb(.9, 0.055, 0.066, 0.086)
        cr.set_source(g)
        cr.fill_preserve()
        for (fx, fy, c, r0) in ((.3, .3, c2, .5), (.76, .74, c1, .44)):
            rg = cairo.RadialGradient(x + lado * fx, y + lado * fy, 0, x + lado * fx, y + lado * fy, lado * r0)
            rg.add_color_stop_rgba(0, *c, .95)
            rg.add_color_stop_rgba(1, *c, 0)
            cr.set_source(rg)
            cr.fill_preserve()
    cr.reset_clip()
    cr.new_path()
    _camino(cr, x + .5, y + .5, lado - 1, lado - 1, radio)
    cr.set_source_rgba(1, 1, 1, .08)
    cr.set_line_width(1)
    cr.stroke()
    cr.restore()
