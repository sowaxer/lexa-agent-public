# Lexa: píldora del dictado (mic-osd "pill" de hyprwhspr).
# 3 estados como .obrero/diseno/Main.dc.html: escuchando / escribiendo / pegado.
# Se carga solo porque hyprwhspr.service.d/pastilla.conf pone esta carpeta en PYTHONPATH.
# No toca /usr/lib/hyprwhspr: cuando Python importa mic_osd.visualizations.pill, se ajusta la clase.
# Deshacer: borrar ese .conf, systemctl --user daemon-reload y restart hyprwhspr.
import importlib.abc
import importlib.util
import math
import os
import sys
import time

ESCALA = 1.5
RAPIDEZ = 1.8    # las barras suben y bajan 1,8 veces más rápido
MODULO = "mic_osd.visualizations.pill"
PALABRAS_MAX_EDAD = 10.0
# Vidrio claro (Main.dc.html).
INK = (29 / 255, 29 / 255, 31 / 255)       # #1d1d1f
SUB = (74 / 255, 74 / 255, 79 / 255)       # #4a4a4f
FONDO = (0.98, 0.98, 0.99, 0.85)

try:
    import cairo
except Exception:
    cairo = None

_PANGO = None
_Pango = None
_PangoCairo = None


def _cargar_pango():
    """PangoCairo si está; si no, cairo toy text con Inter."""
    global _PANGO, _Pango, _PangoCairo
    if _PANGO is not None:
        return _PANGO
    try:
        import gi
        gi.require_version("Pango", "1.0")
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import Pango, PangoCairo
        _Pango, _PangoCairo, _PANGO = Pango, PangoCairo, True
    except Exception:
        _PANGO = False
    return _PANGO


def formato_tiempo(segundos):
    """m:ss (0:05, 1:12, 10:00)."""
    s = max(0, int(segundos))
    return f"{s // 60}:{s % 60:02d}"


def ruta_palabras():
    run = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return os.path.join(run, "voz", "ultimo-dictado-palabras")


def leer_palabras(path=None, ahora=None, max_edad=PALABRAS_MAX_EDAD):
    """Entero del archivo de palabras pegadas, o None si falta, no es número o es viejo."""
    ruta = path or ruta_palabras()
    try:
        mtime = os.path.getmtime(ruta)
        t = time.time() if ahora is None else ahora
        if t - mtime > max_edad:
            return None
        raw = open(ruta, encoding="utf-8").read().strip().split()
        if not raw:
            return None
        n = int(raw[0])
        return n if n >= 0 else None
    except (OSError, ValueError):
        return None


def _valor_estado(viz):
    s = getattr(getattr(viz, "state_manager", None), "current_state", "recording")
    return str(getattr(s, "value", s)).lower()


def _segundos_grabando(viz):
    """Segundos de ESTA grabación. El inicio se marca al entrar a RECORDING (set_state) y también cuando la píldora
    vuelve a aparecer (update tras más de 1 s sin dibujarse): hyprwhspr puede quedar en "recording" entre dictados."""
    if _valor_estado(viz) != "recording":
        return 0.0
    desde = getattr(viz, "_lexa_grabando_desde", None)
    if desde is None:
        desde = viz._lexa_grabando_desde = time.time()
    return max(0.0, time.time() - desde)


_CACHE_ANCHO = {}
_CR_MEDIDA = None


def _cr_medida():
    global _CR_MEDIDA
    if _CR_MEDIDA is None and cairo is not None:
        _CR_MEDIDA = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8))
    return _CR_MEDIDA


def _layout(cr, texto, px, tabular=False):
    Pango, PangoCairo = _Pango, _PangoCairo
    layout = PangoCairo.create_layout(cr)
    desc = Pango.FontDescription("Inter")
    desc.set_weight(Pango.Weight.MEDIUM)
    desc.set_absolute_size(px * Pango.SCALE)
    layout.set_font_description(desc)
    layout.set_text(texto, -1)
    if tabular:
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_font_features_new("tnum"))
        layout.set_attributes(attrs)
    return layout


def _medir(texto, px, tabular=False):
    key = (texto, px, tabular, bool(_cargar_pango()))
    if key in _CACHE_ANCHO:
        return _CACHE_ANCHO[key]
    cr = _cr_medida()
    if cr is None:
        w = max(8.0, 0.55 * px * max(len(texto), 1))
        _CACHE_ANCHO[key] = w
        return w
    if _cargar_pango():
        w = _layout(cr, texto, px, tabular).get_pixel_size()[0]
    else:
        cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(px)
        ext = cr.text_extents(texto)
        w = ext.x_advance if ext.x_advance > 0 else ext.width
    _CACHE_ANCHO[key] = float(w)
    return _CACHE_ANCHO[key]


def _dibujar_texto(cr, texto, x, cy, px, rgba, tabular=False):
    """Texto Inter 500, alineado a la izquierda y centrado en cy. Devuelve el ancho."""
    r, g, b, a = rgba
    cr.set_source_rgba(r, g, b, a)
    if _cargar_pango():
        layout = _layout(cr, texto, px, tabular)
        _ink, logical = layout.get_pixel_extents()
        cr.move_to(x, cy - logical.height / 2.0)
        _PangoCairo.show_layout(cr, layout)
        return float(logical.width)
    cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(px)
    ext = cr.text_extents(texto)
    cr.move_to(x, cy - ext.y_bearing - ext.height / 2.0)
    cr.show_text(texto)
    return float(ext.x_advance if ext.x_advance > 0 else ext.width)


def _ancho_para(viz):
    est = _valor_estado(viz)
    if est == "recording":
        n = getattr(viz, "num_bars", 13)
        bw = getattr(viz, "BAR_WIDTH", 4.5)
        gap = getattr(viz, "BAR_GAP", 4.5)
        bars = n * bw + max(0, n - 1) * gap
        tw = _medir(formato_tiempo(_segundos_grabando(viz)), 14, tabular=True)
        return 22 + bars + 14 + 1 + 14 + tw + 20
    if est == "processing":
        return 18 + 18 + 12 + _medir("Escribiendo", 15) + 22
    if est == "success":
        n = leer_palabras()
        extra = (12 + _medir(f"{n} palabras", 14)) if n is not None else 0
        return 10 + 30 + 12 + _medir("Pegado", 14) + extra + 22
    return getattr(viz, "PILL_WIDTH", 160)


def _fondo_vidrio(viz, cr, width, height):
    x, y, w, h = viz._pill_geometry(width, height)
    alpha = viz._success_fade()
    radio = h / 2.0
    viz._rounded_rect(cr, x, y + 1.5, w, h, radio)
    cr.set_source_rgba(16 / 255, 18 / 255, 27 / 255, 0.10 * alpha)
    cr.fill()
    viz._rounded_rect(cr, x, y, w, h, radio)
    cr.set_source_rgba(FONDO[0], FONDO[1], FONDO[2], FONDO[3] * alpha)
    cr.fill()
    # Brillo blanco arriba (inset de Main.dc.html).
    cr.save()
    viz._rounded_rect(cr, x, y, w, h, radio)
    cr.clip()
    cr.move_to(x + 2, y + 1)
    cr.line_to(x + w - 2, y + 1)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.90 * alpha)
    cr.set_line_width(1.0)
    cr.stroke()
    cr.restore()
    viz._rounded_rect(cr, x, y, w, h, radio)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.80 * alpha)
    cr.set_line_width(1.0)
    cr.stroke_preserve()
    cr.set_source_rgba(16 / 255, 18 / 255, 27 / 255, 0.08 * alpha)
    cr.set_line_width(0.5)
    cr.stroke()


def _dibujar_escuchando(viz, cr, width, height):
    x, y, w, h = viz._pill_geometry(width, height)
    alpha = viz._success_fade()
    cy = y + h / 2.0
    n = getattr(viz, "num_bars", 13)
    bw = viz.BAR_WIDTH
    gap = viz.BAR_GAP
    heights = getattr(viz, "bar_heights", [0.0] * n)
    start_x = x + 22
    centro = max((n - 1) / 2.0, 1.0)
    for i in range(n):
        try:
            hn = float(heights[i])
        except (TypeError, IndexError, ValueError):
            hn = 0.0
        hn = 0.0 if hn < 0.0 else (1.0 if hn > 1.0 else hn)
        bar_h = viz.MIN_HEIGHT + hn * (viz.MAX_HEIGHT - viz.MIN_HEIGHT)
        dist = abs(i - centro) / centro
        fade = 0.35 + 0.65 * (1.0 - dist)
        bar_x = start_x + i * (bw + gap)
        bar_y = cy - bar_h / 2.0
        radio = min(bw / 2.0, bar_h / 2.0)
        viz._rounded_rect(cr, bar_x, bar_y, bw, bar_h, radio)
        cr.set_source_rgba(INK[0], INK[1], INK[2], fade * alpha)
        cr.fill()
    bars_w = n * bw + max(0, n - 1) * gap
    div_x = start_x + bars_w + 14
    cr.set_source_rgba(16 / 255, 18 / 255, 27 / 255, 0.16 * alpha)
    cr.set_line_width(0.5)
    cr.move_to(div_x, cy - 9)
    cr.line_to(div_x, cy + 9)
    cr.stroke()
    txt = formato_tiempo(_segundos_grabando(viz))
    _dibujar_texto(cr, txt, div_x + 14, cy, 14, (SUB[0], SUB[1], SUB[2], alpha), tabular=True)


def _dibujar_aro(cr, cx, cy, diam, phase, alpha):
    r = diam / 2.0
    cr.set_line_width(2.5)
    cr.set_line_cap(cairo.LINE_CAP_ROUND if cairo is not None else 1)
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.set_source_rgba(16 / 255, 18 / 255, 27 / 255, 0.12 * alpha)
    cr.stroke()
    cr.arc(cx, cy, r, phase - math.pi / 2, phase)
    cr.set_source_rgba(INK[0], INK[1], INK[2], alpha)
    cr.stroke()


def _dibujar_escribiendo(viz, cr, width, height):
    x, y, w, h = viz._pill_geometry(width, height)
    alpha = viz._success_fade()
    cy = y + h / 2.0
    phase = getattr(getattr(viz, "state_manager", None), "animation_phase", 0.0)
    _dibujar_aro(cr, x + 18 + 9, cy, 18, phase, alpha)
    _dibujar_texto(cr, "Escribiendo", x + 18 + 18 + 12, cy, 15,
                   (INK[0], INK[1], INK[2], alpha))


def _dibujar_check(cr, cx, cy, size, alpha):
    """Círculo #1d1d1f y ✓ blanco con líneas (no emoji), como el SVG de Main.dc.html."""
    cr.arc(cx, cy, size / 2.0, 0, 2 * math.pi)
    cr.set_source_rgba(INK[0], INK[1], INK[2], alpha)
    cr.fill()
    scale = (size * 14 / 30.0) / 24.0
    cr.set_line_width(2.8 * size / 30.0)
    if cairo is not None:
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgba(1.0, 1.0, 1.0, alpha)
    cr.move_to(cx + (5 - 12) * scale, cy + (12.5 - 12) * scale)
    cr.line_to(cx + (9.5 - 12) * scale, cy + (17 - 12) * scale)
    cr.line_to(cx + (19 - 12) * scale, cy + (7.5 - 12) * scale)
    cr.stroke()


def _dibujar_pegado(viz, cr, width, height):
    x, y, w, h = viz._pill_geometry(width, height)
    alpha = viz._success_fade()
    cy = y + h / 2.0
    _dibujar_check(cr, x + 10 + 15, cy, 30, alpha)
    tx = x + 10 + 30 + 12
    tw = _dibujar_texto(cr, "Pegado", tx, cy, 14, (INK[0], INK[1], INK[2], alpha))
    n = leer_palabras()
    if n is not None:
        _dibujar_texto(cr, f"{n} palabras", tx + tw + 12, cy, 14,
                       (SUB[0], SUB[1], SUB[2], alpha))


def _ajustar(mod):
    P = mod.PillVisualization
    for nombre in ("PILL_HEIGHT", "BAR_WIDTH", "BAR_GAP", "MIN_HEIGHT", "MAX_HEIGHT"):
        setattr(P, nombre, getattr(P, nombre) * ESCALA)
    # Ancho de más: tiempo, "Escribiendo" y "N palabras" tienen que entrar.
    P.PILL_WIDTH = 280.0
    P.PREVIEW_HEIGHT_THRESHOLD = P.PILL_HEIGHT + 34

    mod.time = _Reloj()
    actualizar = P.update
    orig_set = P.set_state
    orig_geom = P._pill_geometry
    orig_bg = P.draw_background
    orig_draw = P.draw

    def update(self, level, samples=None):
        ahora = time.time()
        if ahora - getattr(self, "_lexa_visto", 0.0) > 1.0:  # recién aparece: grabación nueva, reloj en 0
            self._lexa_grabando_desde = ahora
        self._lexa_visto = ahora
        antes = self._last_update
        actualizar(self, level, samples)
        dt = min(0.05, max(0.001, self._last_update - antes))
        self.state_manager.animation_phase -= dt * 7.2 * (1 - 1 / RAPIDEZ)

    def set_state(self, state_str):
        antes = _valor_estado(self)
        orig_set(self, state_str)
        if _valor_estado(self) == "recording" and antes != "recording":
            self._lexa_grabando_desde = time.time()

    def _pill_geometry(self, width, height):
        x, y, w, h = orig_geom(self, width, height)
        try:
            w = min(_ancho_para(self), width - 4)
            x = (width - w) / 2.0
        except Exception:
            pass
        return x, y, w, h

    def draw_background(self, cr, width, height):
        try:
            _fondo_vidrio(self, cr, width, height)
        except Exception as e:
            print(f"[Lexa] píldora fondo: {e}", file=sys.stderr)
            orig_bg(self, cr, width, height)

    def draw(self, cr, width, height):
        try:
            est = _valor_estado(self)
            if est == "recording":
                _dibujar_escuchando(self, cr, width, height)
            elif est == "processing":
                _dibujar_escribiendo(self, cr, width, height)
            elif est == "success":
                _dibujar_pegado(self, cr, width, height)
            else:
                # ERROR / PAUSED: lo de hoy, barras oscuras sobre vidrio claro.
                orig_draw(self, _Negro(cr, getattr(self, "num_bars", 13)), width, height)
        except Exception as e:
            print(f"[Lexa] píldora draw: {e}", file=sys.stderr)
            orig_draw(self, _Negro(cr, getattr(self, "num_bars", 13)), width, height)

    P.update = update
    P.set_state = set_state
    P._pill_geometry = _pill_geometry
    P.draw_background = draw_background
    P.draw = draw


class _Reloj:
    def __getattr__(self, nombre):
        return getattr(time, nombre)

    def monotonic(self):
        return time.monotonic() * RAPIDEZ


class _Negro:
    """Barras #1d1d1f: opacidad 1.0 al centro y ~0.35 en los extremos."""

    def __init__(self, cr, n_barras=13):
        self._cr = cr
        self._i = 0
        self._centro = max((n_barras - 1) / 2.0, 1.0)

    def __getattr__(self, nombre):
        return getattr(self._cr, nombre)

    def set_source_rgba(self, r, g, b, a=1.0):
        if r > 0.9 and g > 0.9 and b > 0.9:
            dist = abs(self._i - self._centro) / self._centro
            fade = 0.35 + 0.65 * (1.0 - dist)
            factor = a / 0.94 if a else 0.0
            r, g, b = INK
            a = fade * factor
            self._i += 1
        self._cr.set_source_rgba(r, g, b, a)


class _Gancho(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname != MODULO:
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(fullname)
        finally:
            sys.meta_path.insert(0, self)
        if spec is None or spec.loader is None:
            return spec
        original = spec.loader.exec_module

        def exec_module(mod):
            original(mod)
            try:
                _ajustar(mod)
            except Exception as e:  # si hyprwhspr cambia, queda la píldora original
                print(f"[Lexa] píldora sin ajustar: {e}", file=sys.stderr)

        spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, _Gancho())
