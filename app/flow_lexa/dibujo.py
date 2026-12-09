"""Esfera gris de Lexa, gráfico, check de éxito y anillo (Gtk.DrawingArea)."""
import datetime
import math
import os
import time

from flow_lexa.css import px
from flow_lexa.motion import (
    ease_out_cubic,
    ANILLO_CICLO_MS,
    anillo_arco,
    check_puntos,
    check_trazo,
    lerp,
)
from flow_lexa.util import miles
from flow_lexa import textos as tx

try:
    import cairo
except ImportError:
    cairo = None

_LETRAS = tuple(d[:1].upper() for d in tx.DIAS_LARGO)  # lun → dom, según el idioma


_LAV = (111 / 255, 100 / 255, 214 / 255)
_LAV_CLARO = (205 / 255, 190 / 255, 250 / 255)


def pintar_nudo(cr, cx, cy, r, giro=0.0, oscuro=None):
    """Logo oficial: Nudo de hilos lavanda, sin fondo. `r` es el radio aproximado de la figura."""
    if oscuro is None:
        oscuro = _OSCURO[0]
    a = _LAV_CLARO if oscuro else tuple(c * 0.62 for c in _LAV)
    b = _LAV
    k = r / 1.47
    hilos = 27 if r > 30 else 12
    cr.save()
    cr.set_line_width(max(0.5, r * 0.012))
    for s in range(hilos):
        u = s / hilos
        of = u * 2 * math.pi
        cr.set_source_rgba(*(a[i] + (b[i] - a[i]) * u for i in range(3)), 0.55)
        for i in range(151):
            t = i / 150 * 2 * math.pi
            q = 0.86 + 0.38 * math.cos(3 * t) + 0.23 * math.cos(of + t * 3)
            x, y = cx + q * math.cos(2 * t + giro) * k, cy + q * math.sin(2 * t + giro) * k
            cr.line_to(x, y) if i else cr.move_to(x, y)
        cr.stroke()
    cr.restore()


def esfera(Gtk, tam=26):
    """Logo de la app (el Nudo), quieto: un reloj de cuadros acá despertaría toda la ventana."""
    da = Gtk.DrawingArea()
    da.set_content_width(tam + 4)
    da.set_content_height(tam + 4)
    da.set_size_request(tam + 4, tam + 4)
    da.set_hexpand(False)
    da.set_vexpand(False)
    da.set_draw_func(lambda _a, cr, w, h: pintar_nudo(cr, w / 2.0, h / 2.0, tam / 2.0))
    da.set_valign(Gtk.Align.CENTER)
    da.set_halign(Gtk.Align.CENTER)
    return da


# --- Esfera viva -----------------------------------------------------------
# Respira, sigue el cursor con resorte, rebota al clic y larga ondas al escuchar.
# Un solo tick por el reloj de frames, solo mientras el widget está mapeado.

_OSCURO = [False]


def set_oscuro(v):
    """Lo llama css.sync_clase_oscuro: los dibujos leen el tema al pintar."""
    _OSCURO[0] = bool(v)


def _tinta():
    """Color de trazo/relleno principal: casi negro en claro, casi blanco en oscuro."""
    return (0.95, 0.95, 0.97) if _OSCURO[0] else (29 / 255, 29 / 255, 31 / 255)


def _vela():
    """Base de pistas y rejillas (se usa con alfa bajo)."""
    return (1.0, 1.0, 1.0) if _OSCURO[0] else (16 / 255, 18 / 255, 27 / 255)


def _acento():
    """Lavanda del logo: más oscuro en tema claro, más luminoso en tema oscuro."""
    return (0.804, 0.745, 0.980) if _OSCURO[0] else (0.165, 0.129, 0.271)


def _verde():
    """Verde muy oscuro, solo para lo positivo."""
    return (0.47, 0.74, 0.60) if _OSCURO[0] else (0.12, 0.30, 0.21)


def _tenue():
    """Gris de etiquetas de gráficos: legible en ambos temas (~0.63 en oscuro)."""
    return (0.63, 0.63, 0.63) if _OSCURO[0] else (95 / 255, 97 / 255, 104 / 255)


def _gris():
    """Gris base de los gráficos (cuerpo de barras y celdas)."""
    return (0.42, 0.45, 0.50) if _OSCURO[0] else (0.70, 0.72, 0.77)


def _mezcla(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


_ROJO = (229 / 255, 53 / 255, 43 / 255)


def _suave(actual, destino, dt, k):
    """Acerca `actual` a `destino` sin saltos, independiente de los fps."""
    return actual + (destino - actual) * (1.0 - math.exp(-k * dt))


def _nivel_voz():
    """Volumen del micrófono (0 a 1) que publica el dictado."""
    ruta = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "hyprwhspr", "audio_level")
    try:
        with open(ruta, encoding="utf-8") as f:
            return min(1.0, math.sqrt(max(0.0, float(f.read().strip() or 0))))
    except (OSError, ValueError):
        return 0.0


def esfera_viva(Gtk, tam=120, reducir_fn=None, estado="activo", ancho_f=1.3):
    """El Nudo: quieto en reposo. Al hablar respira, gira y sus hilos se abren con la voz."""
    ancho, alto = int(tam * ancho_f), int(tam * ancho_f)
    da = Gtk.DrawingArea()
    da.set_content_width(ancho)
    da.set_content_height(alto)
    da.set_size_request(ancho, alto)
    da.set_hexpand(False)
    da.set_vexpand(False)
    da.set_halign(Gtk.Align.CENTER)
    da.set_valign(Gtk.Align.CENTER)
    st = {"tid": 0, "estado": estado, "ult": None, "t": 0.0, "giro": 0.0, "mov": 0.0,
          "nivel": 0.0, "dest": 0.0, "leido": 0.0, "clics": []}

    def reducido():
        try:
            return bool(reducir_fn and reducir_fn())
        except Exception:
            return False

    def activo():
        return st["estado"] in ("escuchando", "pensando") and not reducido()

    def dibujar(_a, cr, w, h):
        r0 = tam / 2.0
        if cairo is None:
            pintar_nudo(cr, w / 2.0, h / 2.0, r0)
            return
        if st.get("nudo_tema") != _OSCURO[0]:
            lado = int(tam * 1.3)
            sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, lado, lado)
            pintar_nudo(cairo.Context(sup), lado / 2.0, lado / 2.0, tam / 2.0)
            st["nudo"], st["nudo_lado"], st["nudo_tema"] = sup, lado, _OSCURO[0]
        t, mov, nivel = st["t"], st["mov"], st["nivel"]
        rebote = sum(0.08 * math.exp(-4.0 * (t - c)) * math.cos(16.0 * (t - c)) for c in st["clics"])
        esc = 1.0 + mov * 0.035 * math.sin(2 * math.pi * t / 1.4) + 0.16 * nivel + rebote
        capas = [(st["giro"], esc, 1.0)]
        if mov > 0.01:   # segunda capa a contramano: los hilos se abren con la voz
            capas.append((-st["giro"] * 0.7, esc * (1.0 + 0.10 * nivel), 0.55 * mov))
        lado = st["nudo_lado"]
        for giro, e, alfa in capas:
            cr.save()
            cr.translate(w / 2.0, h / 2.0)
            cr.rotate(giro)
            cr.scale(e, e)
            cr.set_source_surface(st["nudo"], -lado / 2.0, -lado / 2.0)
            cr.paint_with_alpha(alfa)
            cr.restore()

    def tick(_w, clock):
        us = clock.get_frame_time()
        dt = 0.0 if st["ult"] is None else min(0.05, (us - st["ult"]) / 1e6)
        st["ult"] = us
        st["t"] += dt
        vivo = activo()
        if vivo and st["t"] - st["leido"] >= 0.07:
            st["dest"], st["leido"] = _nivel_voz(), st["t"]
        st["nivel"] = _suave(st["nivel"], st["dest"] if vivo else 0.0, dt, 14.0)
        st["mov"] = _suave(st["mov"], 1.0 if vivo else 0.0, dt, 5.0)
        st["giro"] += (0.30 + 1.8 * st["nivel"]) * st["mov"] * dt
        st["clics"] = [c for c in st["clics"] if st["t"] - c < 1.2]
        da.queue_draw()
        if not vivo and st["mov"] < 0.01 and not st["clics"]:
            st["tid"], st["ult"], st["mov"], st["nivel"] = 0, None, 0.0, 0.0
            return False   # en reposo no gasta nada
        return True

    def arrancar():
        if not st["tid"] and da.get_mapped():
            st["tid"] = da.add_tick_callback(tick)

    def on_map(*_a):
        if activo():
            arrancar()

    def on_unmap(*_a):
        if st["tid"]:
            da.remove_tick_callback(st["tid"])
            st["tid"], st["ult"] = 0, None

    def clic(*_a):
        if not reducido():
            st["clics"].append(st["t"])
            arrancar()

    da.connect("map", on_map)
    da.connect("unmap", on_unmap)
    da.set_draw_func(dibujar)
    g = Gtk.GestureClick()
    g.connect("pressed", clic)
    da.add_controller(g)
    da.set_cursor_from_name("pointer")

    def set_estado(clave):
        st["estado"] = clave or "activo"
        if activo():
            arrancar()

    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_NUDO])
    except Exception:
        pass
    da.set_estado = set_estado
    return da


def barra_pedido(Gtk, frac, retraso_ms=0, dur_ms=700, al_valor=None, reducir_fn=None,
                 color=None):
    """Barra horizontal que crece de 0 a `frac`, con brillo que la recorre una vez.

    `al_valor(k)` recibe 0–1 en cada cuadro (para contar el número a la par).
    Al pasar el cursor se engorda un poco. Solo hay tick mientras algo se mueve.
    """
    frac = max(0.0, min(1.0, float(frac or 0)))
    da = Gtk.DrawingArea()
    da.set_content_height(14)
    da.set_size_request(-1, 14)
    da.set_hexpand(True)
    st = {"t0": None, "tid": 0, "grosor": 10.0, "dest": 10.0, "ult": None, "k": 0.0, "ok": False}

    def reducido():
        try:
            return bool(reducir_fn and reducir_fn())
        except Exception:
            return False

    def dibujar(_a, cr, w, h):
        g = st["grosor"]
        y = (h - g) / 2.0
        k = 1.0 if reducido() else st["k"]
        cr.set_source_rgba(*_vela(), 0.10)
        _redondeada(cr, 0, y, w, g, g / 2.0)
        cr.fill()
        ancho = max(g, w * frac * k)
        if k <= 0.0:
            return
        _redondeada(cr, 0, y, ancho, g, g / 2.0)
        cr.set_source_rgb(*((color() if callable(color) else color) or _tinta()))
        cr.fill_preserve()
        cr.clip()
        s_t = st.get("sheen", 1.0)
        if 0.0 <= s_t < 1.0 and cairo is not None:
            x = -60 + (ancho + 120) * (1.0 - (1.0 - s_t) ** 2)
            lg = cairo.LinearGradient(x - 40, 0, x + 40, 0)
            lg.add_color_stop_rgba(0.0, 1, 1, 1, 0.0)
            lg.add_color_stop_rgba(0.5, 1, 1, 1, 0.42)
            lg.add_color_stop_rgba(1.0, 1, 1, 1, 0.0)
            cr.set_source(lg)
            cr.rectangle(0, y, ancho, g)
            cr.fill()
        cr.reset_clip()

    def tick(_w, clock):
        us = clock.get_frame_time()
        if st["t0"] is None:
            st["t0"] = us
            st["ult"] = us
        ms = (us - st["t0"]) / 1000.0 - retraso_ms
        dt = max(0.0, min(0.05, (us - st["ult"]) / 1e6))
        st["ult"] = us
        busy = False
        if ms < dur_ms:
            st["k"] = ease_out_cubic(ms / dur_ms) if ms > 0 else 0.0
            busy = True
        else:
            st["k"] = 1.0
            st["ok"] = True
        st["sheen"] = (ms - dur_ms * 0.6) / 650.0 if ms > 0 else -1.0
        if 0.0 <= st["sheen"] < 1.0:
            busy = True
        if al_valor is not None:
            try:
                al_valor(st["k"])
            except Exception:
                pass
        if abs(st["grosor"] - st["dest"]) > 0.05:
            st["grosor"] = _suave(st["grosor"], st["dest"], dt, 16.0)
            busy = True
        da.queue_draw()
        if not busy:
            st["tid"] = 0
            return False
        return True

    def arrancar():
        if not st["tid"]:
            st["ult"] = None
            st["tid"] = da.add_tick_callback(tick)

    def on_map(*_a):
        if reducido():
            st["k"] = 1.0
            st["ok"] = True
            if al_valor:
                al_valor(1.0)
            da.queue_draw()
            return
        if not st["ok"]:
            st["t0"] = None
            arrancar()

    def on_unmap(*_a):
        if st["tid"]:
            da.remove_tick_callback(st["tid"])
            st["tid"] = 0
        st["ok"] = False
        st["k"] = 0.0

    def entra(*_a):
        st["dest"] = 13.0
        if st["ok"] and not reducido():
            st["t0"] = st["t0"] or 0
            arrancar()

    def sale(*_a):
        st["dest"] = 10.0
        if st["ok"] and not reducido():
            arrancar()

    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_BARRA])
    except Exception:
        pass
    mc = Gtk.EventControllerMotion()
    mc.connect("enter", entra)
    mc.connect("leave", sale)
    da.add_controller(mc)
    da.connect("map", on_map)
    da.connect("unmap", on_unmap)
    da.set_draw_func(dibujar)
    return da


def anillo_tareas(Gtk, hechas, total, tam=64, reducir_fn=None):
    """Anillo que se llena de 0 a hechas/total una sola vez; en el centro, 'hechas/total'."""
    hechas, total = max(0, int(hechas or 0)), max(0, int(total or 0))
    frac = min(1.0, hechas / float(total)) if total else 0.0
    da = Gtk.DrawingArea()
    da.set_content_width(tam)
    da.set_content_height(tam)
    da.set_size_request(tam, tam)
    da.set_valign(Gtk.Align.CENTER)

    def dibujar(_a, cr, w, h):
        grosor = 6.0
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0 - grosor
        cr.set_line_width(grosor)
        cr.set_source_rgba(*_vela(), 0.10)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()
        k = da._k
        if frac > 0 and k > 0:
            if cairo is not None:
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgb(*_tinta())
            cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * frac * k)
            cr.stroke()
        _texto_centrado(cr, f"{hechas}/{total}", cx, cy, 14, True)

    da.set_draw_func(dibujar)
    _entrada(da, 700, 150, reducir_fn)
    return da



def linea_tendencia(Gtk, valores, etiquetas, alto=96, meta=80, reducir_fn=None):
    """Línea de % por período, 0–100. Se dibuja de izquierda a derecha; el cursor lee cada punto."""
    vals = [max(0.0, min(100.0, float(v or 0))) for v in valores]
    n = len(vals)
    da = Gtk.DrawingArea()
    da.set_content_height(alto)
    da.set_size_request(-1, alto)
    da.set_hexpand(True)
    da._sel = -1

    def pts(w, h):
        izq, der, sup, inf = 8.0, 34.0, 24.0, 22.0
        paso = (w - izq - der) / max(n - 1, 1)
        return [(izq + i * paso, sup + (h - sup - inf) * (1.0 - v / 100.0)) for i, v in enumerate(vals)]

    def dibujar(_a, cr, w, h):
        if n < 2:
            return
        p = pts(w, h)
        k = da._k
        sup, inf = 24.0, 22.0
        ym = sup + (h - sup - inf) * (1.0 - meta / 100.0)
        cr.set_source_rgba(*_vela(), 0.22)
        cr.set_line_width(1.0)
        cr.set_dash([3.0, 4.0])
        cr.move_to(8.0, ym)
        cr.line_to(w - 30.0, ym)
        cr.stroke()
        cr.set_dash([])
        cr.set_source_rgba(*_vela(), 0.10)
        cr.move_to(8.0, h - inf)
        cr.line_to(w - 34.0, h - inf)
        cr.stroke()
        _texto_centrado(cr, f"{meta} %", w - 15.0, ym, 11, False, _tenue())
        limite = p[0][0] + (p[-1][0] - p[0][0]) * k
        cr.save()
        cr.rectangle(0, 0, limite + 1.0, h)
        cr.clip()
        cr.move_to(p[0][0], h - inf)
        cr.line_to(*p[0])
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            mx = (x0 + x1) / 2.0
            cr.curve_to(mx, y0, mx, y1, x1, y1)
        cr.line_to(p[-1][0], h - inf)
        cr.close_path()
        if cairo is not None:
            g = cairo.LinearGradient(0, sup, 0, h - inf)
            g.add_color_stop_rgba(0.0, *_gris(), 0.45)
            g.add_color_stop_rgba(1.0, *_gris(), 0.0)
            cr.set_source(g)
            cr.fill()
        cr.move_to(*p[0])
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            mx = (x0 + x1) / 2.0
            cr.curve_to(mx, y0, mx, y1, x1, y1)
        cr.set_source_rgb(*_acento())
        cr.set_line_width(2.0)
        if cairo is not None:
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()
        cr.restore()
        i = da._sel if da._sel >= 0 else n - 1
        x, y = p[i]
        if x <= limite + 1.0:
            cr.arc(x, y, 6.5, 0, 2 * math.pi)
            cr.set_source_rgba(*_acento(), 0.18)
            cr.fill()
            cr.arc(x, y, 3.6, 0, 2 * math.pi)
            cr.set_source_rgb(*_acento())
            cr.fill()
            txt = f"{int(round(vals[i]))} %"
            if da._sel >= 0 and i < len(etiquetas):
                txt = f"{txt} · {etiquetas[i]}"
            _texto_centrado(cr, txt, min(max(x, 40.0), w - 40.0), max(9.0, y - 13.0), 12, True)
        for j in (0, n - 1):
            if j < len(etiquetas):
                _texto_centrado(cr, str(etiquetas[j]), min(max(p[j][0], 24.0), w - 40.0), h - 7.0, 11,
                                False, _tenue())

    da.set_draw_func(dibujar)
    _entrada(da, 900, 120, reducir_fn)

    def mover(_c, x, _y):
        w = da.get_width()
        paso = (w - 42.0) / max(n - 1, 1)
        da._sel = max(0, min(n - 1, int(round((x - 8.0) / paso)))) if n > 1 else -1
        da.queue_draw()

    def salir(*_a):
        da._sel = -1
        da.queue_draw()

    mc = Gtk.EventControllerMotion()
    mc.connect("motion", mover)
    mc.connect("leave", salir)
    da.add_controller(mc)
    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_PORC_SEMANA])
    except Exception:
        pass
    return da


def barra_apilada(Gtk, partes, reducir_fn=None):
    """Una barra fina partida en segmentos con leyenda. partes: [(texto, frac, 'acento'|'claro'|'gris'|'grafito')]."""
    partes = [(t, max(0.0, float(f or 0)), c) for t, f, c in partes]
    total = sum(f for _t, f, _c in partes) or 1.0
    da = Gtk.DrawingArea()
    da.set_content_height(46)
    da.set_size_request(-1, 46)
    da.set_hexpand(True)

    def color(clave):
        osc = _OSCURO[0]
        return {
            "acento": _acento(),
            "claro": (0.67, 0.62, 0.90) if osc else (0.46, 0.42, 0.60),
            "gris": (0.38, 0.40, 0.45) if osc else (0.80, 0.81, 0.84),
            "grafito": (0.58, 0.60, 0.65) if osc else (0.55, 0.56, 0.60),
        }.get(clave, (0.62, 0.64, 0.69))

    def dibujar(_a, cr, w, h):
        k = da._k
        x = 0.0
        hueco = 3.0
        util = w - hueco * max(len(partes) - 1, 0)
        for _t, f, c in partes:
            if f <= 0:
                continue
            ancho = util * f / total * k
            if ancho > 0.5:
                _redondeada(cr, x, 0, ancho, 10, 5)
                cr.set_source_rgb(*color(c))
                cr.fill()
            x += ancho + hueco
        lx = 0.0
        for t, f, c in partes:
            if f <= 0:
                continue
            cr.arc(lx + 4.0, 31.0, 3.5, 0, 2 * math.pi)
            cr.set_source_rgb(*color(c))
            cr.fill()
            txt = f"{t} {int(round(100.0 * f / total))} %"
            try:
                cr.select_font_face("Figtree", 0, 0)
            except Exception:
                pass
            cr.set_font_size(12)
            e = cr.text_extents(txt)
            cr.set_source_rgb(*_tenue())
            cr.move_to(lx + 12.0, 35.0)
            cr.show_text(txt)
            lx += 12.0 + e.x_advance + 16.0

    da.set_draw_func(dibujar)
    _entrada(da, 800, 200, reducir_fn)
    try:
        da.update_property([Gtk.AccessibleProperty.LABEL],
                           [tx.A11Y_RESOLVIERON + ", ".join(
                               f"{t} {int(round(100.0 * f / total))} %" for t, f, _c in partes if f > 0)])
    except Exception:
        pass
    return da


def onda_escucha(Gtk, reducir_fn=None):
    """Cinco barras que laten mientras Lexa escucha. Es decorativa: no mide el micrófono."""
    da = Gtk.DrawingArea()
    da.set_content_width(40)
    da.set_content_height(24)
    da.set_size_request(40, 24)
    da.set_valign(Gtk.Align.CENTER)
    st = {"t": 0.0, "ult": None}

    def reducido():
        try:
            return bool(reducir_fn and reducir_fn())
        except Exception:
            return False

    def dibujar(_a, cr, w, h):
        quieta = reducido()
        for i in range(5):
            v = 0.5 if quieta else 0.30 + 0.70 * abs(math.sin(st["t"] * 3.4 + i * 1.25) * math.cos(st["t"] * 1.7 + i * 0.7))
            bh = max(4.0, (h - 2.0) * v)
            x = 3.0 + i * 8.0
            _redondeada(cr, x, (h - bh) / 2.0, 4.0, bh, 2.0)
            cr.set_source_rgb(*_acento())
            cr.fill()

    def tick(_w, clock):
        us = clock.get_frame_time()
        if st["ult"] is not None:
            st["t"] += min(0.05, (us - st["ult"]) / 1e6)
        st["ult"] = us
        if not reducido():
            da.queue_draw()
        return True

    da.set_draw_func(dibujar)
    da.add_tick_callback(tick)
    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_ESCUCHANDO])
    except Exception:
        pass
    return da


def _entrada(da, dur_ms, retraso_ms=0, reducir_fn=None):
    """da._k sube 0→1 una sola vez al mapearse; tick solo mientras sube."""
    da._k = 0.0
    st = {"t0": None, "tid": 0, "hecho": False}

    def reducido():
        try:
            return bool(reducir_fn and reducir_fn())
        except Exception:
            return False

    def tick(_w, clock):
        us = clock.get_frame_time()
        if st["t0"] is None:
            st["t0"] = us
        ms = (us - st["t0"]) / 1000.0 - retraso_ms
        da._k = ease_out_cubic(ms / dur_ms) if ms > 0 else 0.0
        da.queue_draw()
        if ms >= dur_ms:
            da._k = 1.0
            st["hecho"] = True
            st["tid"] = 0
            return False
        return True

    def on_map(*_a):
        if st["hecho"]:
            return
        if reducido():
            da._k = 1.0
            st["hecho"] = True
            da.queue_draw()
            return
        if not st["tid"]:
            st["t0"] = None
            st["tid"] = da.add_tick_callback(tick)

    def on_unmap(*_a):
        if st["tid"]:
            da.remove_tick_callback(st["tid"])
            st["tid"] = 0
        # al volver a mostrarse (otra sección/pestaña) se repite la entrada
        st["hecho"] = False
        da._k = 0.0

    da.connect("map", on_map)
    da.connect("unmap", on_unmap)


def _texto_centrado(cr, txt, cx, cy, tam, negrita=False, color=None):
    try:
        cr.select_font_face("Figtree", 0, 1 if negrita else 0)
    except Exception:
        pass
    cr.set_font_size(tam)
    e = cr.text_extents(txt)
    cr.set_source_rgb(*(color or _tinta()))
    cr.move_to(cx - e.width / 2 - e.x_bearing, cy - e.height / 2 - e.y_bearing)
    cr.show_text(txt)


def tira_horas(Gtk, valores, alto=120, reducir_fn=None):
    """24 barras (una por hora) que suben escalonadas; la hora bajo el cursor se destaca."""
    vals = [int(v or 0) for v in valores]
    n = len(vals)
    tope = max(vals + [1])
    da = Gtk.DrawingArea()
    da.set_content_height(alto)
    da.set_size_request(-1, alto)
    da.set_hexpand(True)
    da._hv = [0.0] * n
    datos = [(str(i), v) for i, v in enumerate(vals)]

    def dibujar(_a, cr, w, h):
        base = h - 20.0
        util = base - 20.0
        paso = (w - 12.0) / max(n, 1)
        bw = max(4.0, paso - 4.0)
        pico = vals.index(tope) if tope else -1
        for i, v in enumerate(vals):
            local = max(0.0, min(1.0, (da._k * (1.0 + n * 0.04) - i * 0.04)))
            k = ease_out_cubic(local)
            hv = da._hv[i]
            bh = max(3.0, util * v / tope) * k + 6.0 * hv * (1 if v else 0)
            x = 6.0 + i * paso + (paso - bw) / 2.0 - hv
            cr.new_path()
            _redondeada(cr, x, base - bh, bw + 2.0 * hv, bh, min(4.0, bw / 2.0))
            if v == 0:
                cr.set_source_rgba(*_vela(), 0.10)
            elif i == pico or hv > 0.5:
                cr.set_source_rgb(*_acento())
            elif cairo is not None:
                g = cairo.LinearGradient(0, base - bh, 0, base)
                g.add_color_stop_rgb(0.0, *_mezcla(_gris(), (1.0, 1.0, 1.0), 0.35))
                g.add_color_stop_rgb(1.0, *_gris())
                cr.set_source(g)
            else:
                cr.set_source_rgb(*_gris())
            cr.fill()
            if hv > 0.05 and v:
                _texto_centrado(cr, str(v), x + bw / 2.0, max(8.0, base - bh - 8.0), 12)
            if i % 6 == 0 or hv > 0.5:
                _texto_centrado(cr, f"{i} h", x + bw / 2.0, h - 6.0, 11, False, _tenue())

    da.set_draw_func(dibujar)
    _entrada(da, 900, 150, reducir_fn)
    _hover_barras(Gtk, da, datos, margen=6)
    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_ORDENES_HORA])
    except Exception:
        pass
    return da


_DIAS_LARGO = tuple(d.capitalize() for d in tx.DIAS_LARGO)


def mapa_calor(Gtk, grid, reducir_fn=None):
    """7 días × 24 horas. Las celdas aparecen en diagonal; el cursor las lee."""
    tope = max([max(f) for f in grid] + [1])
    alto = 7 * 24 + 54
    da = Gtk.DrawingArea()
    da.set_content_height(alto)
    da.set_size_request(-1, alto)
    da.set_hexpand(True)
    da._sel = None
    da._hv = {}

    def geom(w):
        izq, sup = 44.0, 30.0
        ancho = (w - izq - 6.0) / 24.0
        return izq, sup, ancho, 22.0

    def dibujar(_a, cr, w, h):
        izq, sup, cw, ch = geom(w)
        sel = da._sel
        if sel:
            txt = tx.CELDA_ORDENES.format(dia=_DIAS_LARGO[sel[0]], h=sel[1], n=grid[sel[0]][sel[1]])
        else:
            txt = tx.PASA_MOUSE
        try:
            cr.select_font_face("Figtree", 0, 0)
        except Exception:
            pass
        cr.set_font_size(12)
        cr.set_source_rgb(*_tenue())
        cr.move_to(izq, 14)
        cr.show_text(txt)
        for r, fila in enumerate(grid):
            cr.set_font_size(11)
            cr.set_source_rgb(*_tenue())
            cr.move_to(4, sup + r * ch + ch / 2 + 4)
            cr.show_text(_DIAS_LARGO[r][:3])
            for c, v in enumerate(fila):
                retraso = (c + r * 2) / 24.0 * 0.55
                k = ease_out_cubic(max(0.0, min(1.0, (da._k - retraso) / 0.45)))
                hv = da._hv.get((r, c), 0.0)
                esc = (0.55 + 0.45 * k) + 0.18 * hv
                x = izq + c * cw + cw / 2.0
                y = sup + r * ch + ch / 2.0
                ww, hh = (cw - 3.0) * esc, (ch - 3.0) * esc
                cr.new_path()
                _redondeada(cr, x - ww / 2.0, y - hh / 2.0, ww, hh, 4.0)
                if v == 0:
                    cr.set_source_rgba(*_vela(), 0.07 * k)
                else:
                    t_c = (v / tope) ** 0.7
                    cr.set_source_rgba(*_mezcla(_gris(), _acento(), t_c), (0.55 + 0.45 * t_c) * k)
                cr.fill()
        for c in range(0, 24, 3):
            cr.set_font_size(11)
            cr.set_source_rgb(*_tenue())
            cr.move_to(izq + c * cw + 2, h - 6)
            cr.show_text(f"{c} h")

    da.set_draw_func(dibujar)
    _entrada(da, 1100, 100, reducir_fn)
    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_MAPA])
    except Exception:
        pass
    st = {"tid": 0, "ult": None}

    def tick(_w, clock):
        us = clock.get_frame_time()
        dt = 0.016 if st["ult"] is None else min(0.05, (us - st["ult"]) / 1e6)
        st["ult"] = us
        mov = False
        for k in list(da._hv):
            meta = 1.0 if da._sel == k else 0.0
            nuevo = _suave(da._hv[k], meta, dt, 18.0)
            if abs(nuevo - meta) < 0.01:
                nuevo = meta
                if meta == 0.0:
                    del da._hv[k]
                    continue
            else:
                mov = True
            da._hv[k] = nuevo
        if da._sel and da._sel not in da._hv:
            da._hv[da._sel] = 0.0
            mov = True
        da.queue_draw()
        if not mov:
            st["tid"] = 0
            st["ult"] = None
            return False
        return True

    def arrancar():
        if not st["tid"]:
            st["tid"] = da.add_tick_callback(tick)

    def mover(_c, x, y):
        izq, sup, cw, ch = geom(da.get_width())
        c, r = int((x - izq) // cw), int((y - sup) // ch)
        da._sel = (r, c) if 0 <= r < 7 and 0 <= c < 24 else None
        arrancar()

    def salir(*_a):
        da._sel = None
        arrancar()

    mc = Gtk.EventControllerMotion()
    mc.connect("motion", mover)
    mc.connect("leave", salir)
    da.add_controller(mc)
    return da


def minigrafico(Gtk, valores, alto=44, reducir_fn=None):
    """Línea con área de los últimos días; se dibuja de izquierda a derecha y el cursor lee cada punto."""
    vals = [float(v or 0) for v in valores]
    n = len(vals)
    tope = max(vals + [1.0])
    da = Gtk.DrawingArea()
    da.set_content_height(alto)
    da.set_size_request(-1, alto)
    da.set_hexpand(True)
    da._sel = -1
    da._hv = 0.0

    def pts(w, h):
        paso = (w - 12.0) / max(n - 1, 1)
        return [(6.0 + i * paso, h - 6.0 - (h - 14.0) * v / tope) for i, v in enumerate(vals)]

    def dibujar(_a, cr, w, h):
        if n < 2:
            return
        p = pts(w, h)
        k = da._k
        limite = 6.0 + (w - 12.0) * k
        cr.save()
        cr.rectangle(0, 0, limite, h)
        cr.clip()
        cr.move_to(p[0][0], h - 6.0)
        cr.line_to(*p[0])
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            mx = (x0 + x1) / 2.0
            cr.curve_to(mx, y0, mx, y1, x1, y1)
        cr.line_to(p[-1][0], h - 6.0)
        cr.close_path()
        if cairo is not None:
            g = cairo.LinearGradient(0, 0, 0, h - 6.0)
            g.add_color_stop_rgba(0.0, *_acento(), 0.22)
            g.add_color_stop_rgba(1.0, *_acento(), 0.0)
            cr.set_source(g)
            cr.fill()
        cr.move_to(*p[0])
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            mx = (x0 + x1) / 2.0
            cr.curve_to(mx, y0, mx, y1, x1, y1)
        cr.set_source_rgb(*_acento())
        cr.set_line_width(1.8)
        if cairo is not None:
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()
        cr.restore()
        i = da._sel if da._sel >= 0 else n - 1
        x, y = p[i]
        if x <= limite + 1:
            cr.arc(x, y, 3.0 + 1.5 * da._hv, 0, 2 * math.pi)
            cr.set_source_rgb(*_acento())
            cr.fill()
            if da._sel >= 0:
                txt = miles(int(round(vals[i])))
                _texto_centrado(cr, txt, min(max(x, 18.0), w - 18.0), max(9.0, y - 11.0), 12, True)

    da.set_draw_func(dibujar)
    _entrada(da, 800, 120, reducir_fn)
    st = {"tid": 0, "ult": None}

    def tick(_w, clock):
        us = clock.get_frame_time()
        dt = 0.016 if st["ult"] is None else min(0.05, (us - st["ult"]) / 1e6)
        st["ult"] = us
        meta = 1.0 if da._sel >= 0 else 0.0
        da._hv = _suave(da._hv, meta, dt, 16.0)
        mov = abs(da._hv - meta) > 0.01
        da.queue_draw()
        if not mov:
            da._hv = meta
            st["tid"] = 0
            st["ult"] = None
            return False
        return True

    def arrancar():
        if not st["tid"]:
            st["tid"] = da.add_tick_callback(tick)

    def mover(_c, x, _y):
        w = da.get_width()
        paso = (w - 12.0) / max(n - 1, 1)
        da._sel = max(0, min(n - 1, int(round((x - 6.0) / paso)))) if n > 1 else -1
        da.queue_draw()
        arrancar()

    def salir(*_a):
        da._sel = -1
        arrancar()

    mc = Gtk.EventControllerMotion()
    mc.connect("motion", mover)
    mc.connect("leave", salir)
    da.add_controller(mc)
    try:
        da.update_property([Gtk.AccessibleProperty.LABEL], [tx.A11Y_EVOLUCION])
    except Exception:
        pass
    return da


def _letra(iso):
    try:
        d = datetime.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)[8:10] if len(str(iso)) >= 10 else ""
    return _LETRAS[d.weekday()]


def altos_barras(valores, alto_util, stub=20.0):
    """Altos de barra proporcionales al máximo; 0 queda en stub."""
    vals = []
    for v in valores:
        try:
            vals.append(float(v or 0))
        except (TypeError, ValueError):
            vals.append(0.0)
    tope = max(vals + [1.0])
    if tope <= 0:
        tope = 1.0
    alto_util = max(1.0, float(alto_util))
    stub = float(stub)
    out = []
    for v in vals:
        if v:
            out.append(max(stub, alto_util * v / tope))
        else:
            out.append(stub)
    return out


def grafico_7dias(Gtk, por_dia, formato="miles"):
    """Barras grises; el día de hoy en negro. por_dia = [[iso, n], ...] (viejo → nuevo)."""
    return grafico_barras(Gtk, por_dia, formato=formato)


def grafico_barras(Gtk, por_dia, formato="miles", alto=180):
    """Barras compactas 7 o 14 días (~180px). formato: miles | usd | pct."""
    datos = list(por_dia or [])
    alto_px = px(int(alto or 180))
    da = Gtk.DrawingArea()
    da.set_content_width(1)
    da.set_content_height(alto_px)
    da.set_hexpand(True)
    da.set_vexpand(True)
    da.set_halign(Gtk.Align.FILL)
    da.set_valign(Gtk.Align.FILL)
    da.set_size_request(-1, alto_px)
    da._formato = formato

    def dibujar(_area, cr, w, h):
        if not datos or w <= 0 or h <= 0:
            return
        margen_izq, margen_der = 6, 6
        margen_sup = px(22)
        margen_inf = px(28)
        base = h - margen_inf
        alto_util = max(1.0, base - margen_sup)
        n = len(datos)
        gap = 10.0
        paso = (w - margen_izq - margen_der) / n
        bar_w = max(10.0, min(36.0, paso - gap))
        hoy_i = n - 1
        stub = min(12.0, max(6.0, alto_util * 0.06))
        altos = altos_barras([x[1] for x in datos], alto_util, stub)
        progs = getattr(da, "_progresos", None) or [1.0] * n
        fmt = getattr(da, "_formato", "miles")
        for i, (dia, val) in enumerate(datos):
            try:
                val_n = float(val or 0)
            except (TypeError, ValueError):
                val_n = 0.0
            val = val_n
            k = progs[i] if i < len(progs) else 1.0
            if 0.0 < k < 1.0:
                u = k - 1.0
                k = 1.0 + 2.2 * u ** 3 + 1.2 * u ** 2  # rebote suave al llegar
            hvs = getattr(da, "_hv", None) or []
            hv = hvs[i] if i < len(hvs) else 0.0
            bh = altos[i] * max(0.0, float(k)) + 8.0 * hv * (1 if altos[i] > stub else 0)
            x = margen_izq + i * paso + (paso - bar_w) / 2 - 2.0 * hv
            y = base - bh
            bar_w_i = bar_w + 4.0 * hv
            if bh >= 1.0:
                cr.new_path()
                _redondeada(cr, x, y, bar_w_i, bh, 6)
                if cairo is not None and val:
                    pat = cairo.LinearGradient(x, y, x, y + bh)
                    if i == hoy_i:
                        pat.add_color_stop_rgb(0.0, *_mezcla(_acento(), _gris(), 0.30))
                        pat.add_color_stop_rgb(1.0, *_acento())
                    else:
                        pat.add_color_stop_rgb(0.0, *_gris())
                        pat.add_color_stop_rgb(1.0, *_mezcla(_gris(), _acento(), 0.35))
                    cr.set_source(pat)
                elif i == hoy_i and val_n:
                    cr.set_source_rgb(*_acento())
                elif val_n:
                    cr.set_source_rgb(*_gris())
                else:
                    cr.set_source_rgba(*_vela(), 0.10)
                cr.fill()
            if i == hoy_i:
                letra = "hoy"
            elif n > 8:
                letra = str(dia)[8:10] if len(str(dia)) >= 10 else _letra(dia)
            else:
                letra = _letra(dia)
            if i == hoy_i:
                cr.set_source_rgb(*_acento())
                peso = 1
            else:
                cr.set_source_rgba(*_tinta(), 0.62)
                peso = 0
            try:
                cr.select_font_face("Figtree", 0, peso)
            except Exception:
                try:
                    cr.select_font_face("Adwaita Sans", 0, peso)
                except Exception:
                    pass
            cr.set_font_size(px(13))
            tw = cr.text_extents(letra)
            cr.move_to(x + bar_w / 2 - tw.width / 2, h - 8)
            cr.show_text(letra)
            if (k > 0.85 or hv > 0.05) and val_n:
                if fmt == "usd":
                    txt = f"{val:.2f}".replace(".", ",")
                else:
                    txt = miles(int(round(val)))
                cr.set_font_size(px(12))
                vw = cr.text_extents(txt)
                etiqueta_y = max(px(14), y - 4)
                cr.set_source_rgb(*_tinta())
                cr.move_to(x + bar_w / 2 - vw.width / 2, etiqueta_y)
                cr.show_text(txt)

    da.set_draw_func(dibujar)
    da._datos = datos
    da._progresos = [1.0] * len(datos)
    da._hv = [0.0] * len(datos)
    _hover_barras(Gtk, da, datos, margen=6, ancho_barra=lambda w, n: max(10.0, min(36.0, (w - 12) / max(n, 1) - 10.0)))
    return da


def _hover_barras(Gtk, da, datos, margen=6, ancho_barra=None):
    """Resalta la barra bajo el cursor con un resorte; tick solo mientras cambia."""
    st = {"dest": -1, "tid": 0, "ult": None}

    def tick(_w, clock):
        us = clock.get_frame_time()
        dt = 0.016 if st["ult"] is None else min(0.05, (us - st["ult"]) / 1e6)
        st["ult"] = us
        moviendo = False
        for i in range(len(da._hv)):
            meta = 1.0 if i == st["dest"] else 0.0
            nuevo = _suave(da._hv[i], meta, dt, 18.0)
            if abs(nuevo - meta) < 0.01:
                nuevo = meta
            else:
                moviendo = True
            da._hv[i] = nuevo
        da.queue_draw()
        if not moviendo:
            st["tid"] = 0
            st["ult"] = None
            return False
        return True

    def arrancar():
        if not st["tid"]:
            st["tid"] = da.add_tick_callback(tick)

    def mover(_c, x, _y):
        n = len(datos)
        w = da.get_width()
        if n and w > 0:
            paso = (w - 2 * margen) / n
            i = int((x - margen) // paso)
            st["dest"] = i if 0 <= i < n else -1
        arrancar()

    def salir(*_a):
        st["dest"] = -1
        arrancar()

    mc = Gtk.EventControllerMotion()
    mc.connect("motion", mover)
    mc.connect("leave", salir)
    da.add_controller(mc)


def pintar_check(cr, cx, cy, r, t, color=(0.114, 0.114, 0.122)):
    """Círculo + tilde recortados según t 0–1 (trazo que se dibuja)."""
    r = max(4.0, float(r))
    arco, tilde = check_trazo(t)
    cr.set_line_width(max(2.0, r * 0.16))
    if cairo is not None:
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgb(*color)
    if arco > 0:
        cr.new_path()
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * arco)
        cr.stroke()
    if tilde > 0:
        p0, p1, p2 = check_puntos(cx, cy, r * 0.92)
        cr.new_path()
        cr.move_to(*p0)
        if tilde < 0.35:
            u = tilde / 0.35
            cr.line_to(lerp(p0[0], p1[0], u), lerp(p0[1], p1[1], u))
        else:
            cr.line_to(*p1)
            u = (tilde - 0.35) / 0.65
            cr.line_to(lerp(p1[0], p2[0], u), lerp(p1[1], p2[1], u))
        cr.stroke()


def check_exito(Gtk, tam=22):
    """DrawingArea con `.set_progreso(t)` para el tilde animado."""
    da = Gtk.DrawingArea()
    da.set_content_width(tam)
    da.set_content_height(tam)
    da.set_size_request(tam, tam)
    da.set_hexpand(False)
    da.set_vexpand(False)
    da._progreso = 1.0

    def dibujar(_area, cr, w, h):
        r = min(w, h) / 2.0 - 2.0
        pintar_check(cr, w / 2.0, h / 2.0, r, getattr(da, "_progreso", 1.0))

    def set_progreso(t):
        da._progreso = t
        da.queue_draw()

    da.set_draw_func(dibujar)
    da.set_progreso = set_progreso
    da.set_valign(Gtk.Align.CENTER)
    da.set_halign(Gtk.Align.CENTER)
    return da


def pintar_anillo(cr, cx, cy, r, elapsed_ms, reducir=False, color=(0.114, 0.114, 0.122)):
    """Arco de progreso indeterminado (o estático si reducir)."""
    r = max(6.0, float(r))
    cr.set_line_width(max(2.4, r * 0.14))
    if cairo is not None:
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_source_rgba(*_vela(), 0.12)
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.stroke()
    inicio, sweep = anillo_arco(elapsed_ms, ANILLO_CICLO_MS, reducir=reducir)
    cr.set_source_rgb(*color)
    cr.arc(cx, cy, r, inicio, inicio + sweep)
    cr.stroke()


def anillo_progreso(Gtk, GLib, tam=48, reducir=False, visible_fn=None):
    """Anillo que gira mientras el widget está mapeado. Sin timer si no es visible."""
    da = Gtk.DrawingArea()
    da.set_content_width(tam)
    da.set_content_height(tam)
    da.set_size_request(tam, tam)
    da.set_hexpand(False)
    da.set_vexpand(False)
    da._t0 = time.monotonic()
    da._tid = 0
    da._reducir = bool(reducir)

    def dibujar(_area, cr, w, h):
        elapsed = (time.monotonic() - da._t0) * 1000.0
        r = min(w, h) / 2.0 - 3.0
        pintar_anillo(cr, w / 2.0, h / 2.0, r, elapsed, da._reducir)

    def tick():
        if visible_fn is not None:
            try:
                if not visible_fn():
                    return True
            except Exception:
                return True
        da.queue_draw()
        return True

    def on_map(*_a):
        da._t0 = time.monotonic()
        if da._reducir or da._tid:
            return
        da._tid = GLib.timeout_add(16, tick)

    def on_unmap(*_a):
        if da._tid:
            GLib.source_remove(da._tid)
            da._tid = 0

    da.set_draw_func(dibujar)
    da.connect("map", on_map)
    da.connect("unmap", on_unmap)
    da.set_valign(Gtk.Align.CENTER)
    da.set_halign(Gtk.Align.CENTER)
    return da


def _redondeada(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.move_to(x + r, y)
    cr.line_to(x + w - r, y)
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.line_to(x + w, y + h - r)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.line_to(x + r, y + h)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.line_to(x, y + r)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()
