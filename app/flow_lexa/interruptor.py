"""Interruptor de vidrio tipo iOS. Gtk.Switch no deja estilar la perilla.

Pista 44×24 (escala ESCALA_FUENTE), perilla blanca 20 px, sin borde, acento marino
#2A2145 encendido / gris medio apagado (contraste ≥ 3:1 contra la tarjeta).
"""
import math
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, GObject, Graphene, Gtk

from flow_lexa.css import px
from flow_lexa import dibujo as _dib
from flow_lexa.dibujo import _redondeada
from flow_lexa.motion import (
    SWITCH_MS,
    clamp01,
    debe_animar,
    gtk_animaciones_activas,
    t_switch,
)

try:
    import cairo
except ImportError:
    cairo = None

PISTA_W = 44
PISTA_H = 24
PERILLA = 20
FOCO_PAD = 4

ON_HEX = "#2A2145"
OFF_HEX = "#7c818c"
OFF_BORDE_HEX = "#5f6168"
KNOB_HEX = "#ffffff"
TARJETA_HEX = "#e8eaee"
ON_HOVER_HEX = "#3D3263"
OFF_HOVER_HEX = "#6a6e78"

TECLAS_TOGGLE = frozenset(("space", "Return", "KP_Enter", "ISO_Enter", " ", "Enter"))


def tamano():
    """(pista_w, pista_h, perilla) ya escalados."""
    return px(PISTA_W), px(PISTA_H), px(PERILLA)


def tecla_alterna(nombre):
    return str(nombre or "") in TECLAS_TOGGLE


def _rgb(hex_color):
    h = str(hex_color or "").lstrip("#")
    if len(h) != 6:
        return (0.0, 0.0, 0.0)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _mezcla(a, b, t):
    t = clamp01(t)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(min(len(a), len(b))))


def perilla_xy(t, pista_w, pista_h, perilla, tx, ty):
    """Esquina superior-izquierda de la perilla dentro de la pista."""
    t = clamp01(t)
    pad = max(1.0, (pista_h - perilla) / 2.0)
    x = tx + pad + t * (pista_w - perilla - 2.0 * pad)
    y = ty + pad
    return x, y


def pintar_interruptor(
    cr, w, h, t,
    hover=False, pressed=False, focus=False, disabled=False,
    pista_w=None, pista_h=None, perilla=None,
):
    """Dibuja pista + perilla. t 0=apagado, 1=encendido."""
    if w <= 0 or h <= 0:
        return
    pista_w = float(pista_w if pista_w is not None else px(PISTA_W))
    pista_h = float(pista_h if pista_h is not None else px(PISTA_H))
    perilla = float(perilla if perilla is not None else px(PERILLA))
    t = clamp01(t)
    tx = (w - pista_w) / 2.0
    ty = (h - pista_h) / 2.0

    if cairo is not None:
        cr.push_group()

    if focus:
        extra = 3.0
        _redondeada(
            cr, tx - extra, ty - extra,
            pista_w + extra * 2, pista_h + extra * 2,
            (pista_h + extra * 2) / 2.0,
        )
        cr.set_line_width(2.0)
        cr.set_source_rgb(*_dib._acento())
        cr.stroke()

    off_c = _rgb(OFF_HOVER_HEX if hover else OFF_HEX)
    on_c = _dib._acento()
    if hover:
        on_c = _mezcla(on_c, (1.0, 1.0, 1.0), 0.12)
    pista_c = _mezcla(off_c, on_c, t)
    radio = pista_h / 2.0
    _redondeada(cr, tx, ty, pista_w, pista_h, radio)
    cr.set_source_rgb(*pista_c)
    cr.fill()

    knob = perilla
    kx, ky = perilla_xy(t, pista_w, pista_h, perilla, tx, ty)
    if pressed:
        s = 0.92
        kx += knob * (1.0 - s) / 2.0
        ky += knob * (1.0 - s) / 2.0
        knob *= s
    cx, cy = kx + knob / 2.0, ky + knob / 2.0
    cr.arc(cx, cy + 0.5, knob / 2.0, 0, 2 * math.pi)
    cr.set_source_rgba(16 / 255, 18 / 255, 27 / 255, 0.16)
    cr.fill()
    cr.arc(cx, cy, knob / 2.0, 0, 2 * math.pi)
    cr.set_source_rgb(*_rgb(KNOB_HEX))
    cr.fill()

    if cairo is not None:
        cr.pop_group_to_source()
        cr.paint_with_alpha(0.45 if disabled else 1.0)


class Interruptor(Gtk.DrawingArea):
    """Switch accesible: Espacio/Enter, role switch, notify::active."""

    __gtype_name__ = "FlowLexaInterruptor"

    active = GObject.Property(type=bool, default=False)

    def __init__(self, active=False, reducir=None, **kwargs):
        self._t = 1.0 if active else 0.0
        self._t_desde = self._t
        self._t0 = None
        self._tid = 0
        self._hover = False
        self._pressed = False
        self._reducir = reducir
        super().__init__(**kwargs)
        pw, ph, _k = tamano()
        pad = FOCO_PAD
        self.set_content_width(pw + pad * 2)
        self.set_content_height(ph + pad * 2)
        self.set_size_request(pw + pad * 2, ph + pad * 2)
        self.set_hexpand(False)
        self.set_vexpand(False)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.CENTER)
        self.set_focusable(True)
        try:
            self.set_can_focus(True)
        except Exception:
            pass
        self.add_css_class("interruptor")
        self.set_draw_func(self._dibujar)
        try:
            self.set_cursor_from_name("pointer")
        except Exception:
            pass
        try:
            self.set_accessible_role(Gtk.AccessibleRole.SWITCH)
        except Exception:
            pass
        if active:
            GObject.Object.set_property(self, "active", True)
        self._sync_a11y()

        click = Gtk.GestureClick()
        click.connect("pressed", self._al_pressed)
        click.connect("released", self._al_released)
        click.connect("cancel", lambda *_: self._set_pressed(False))
        self.add_controller(click)

        mot = Gtk.EventControllerMotion()
        mot.connect("enter", lambda *_: self._set_hover(True))
        mot.connect("leave", lambda *_: self._set_hover(False))
        self.add_controller(mot)

        teclas = Gtk.EventControllerKey()
        teclas.connect("key-pressed", self._al_key)
        self.add_controller(teclas)

        self.connect("notify::active", self._al_notify_active)
        self.connect("notify::sensitive", lambda *_: self.queue_draw())
        self.connect("unmap", lambda *_: self._parar_tick())
        try:
            self.connect("state-flags-changed", lambda *_a: self.queue_draw())
        except Exception:
            pass

    def get_active(self):
        return bool(self.get_property("active"))

    def set_active(self, v):
        v = bool(v)
        if v == self.get_active():
            return
        self.set_property("active", v)

    def t_visual(self):
        return float(self._t)

    def set_etiqueta(self, texto):
        texto = texto or ""
        try:
            self.set_tooltip_text(texto)
        except Exception:
            pass
        try:
            self.update_property([Gtk.AccessibleProperty.LABEL], [texto])
        except Exception:
            pass

    def al_tecla(self, keyval):
        """True si Espacio/Enter alternó. Para tests y el controller."""
        if not self.get_sensitive():
            return False
        nombre = ""
        try:
            nombre = Gdk.keyval_name(keyval) or ""
        except Exception:
            nombre = str(keyval or "")
        if not tecla_alterna(nombre):
            return False
        self.set_active(not self.get_active())
        return True

    def _al_key(self, _c, keyval, _code, _state):
        return self.al_tecla(keyval)

    def _al_notify_active(self, *_a):
        dest = 1.0 if self.get_active() else 0.0
        if abs(self._t - dest) > 0.001:
            self._animar_hacia(dest)
        self._sync_a11y()

    def _sync_a11y(self):
        try:
            estado = 1 if self.get_active() else 0
            self.update_state([Gtk.AccessibleState.CHECKED], [estado])
        except Exception:
            pass

    def _debe_animar(self):
        if self._reducir is True:
            return False
        try:
            root = self.get_root()
            if root is not None and root.has_css_class("reducir-movimiento"):
                return False
        except Exception:
            pass
        if self._reducir is None:
            try:
                from flow_lexa import ajustes
                if ajustes.reducir_movimiento():
                    return False
            except Exception:
                pass
        return debe_animar(
            reducir=False,
            gtk_anim=gtk_animaciones_activas(),
            visible=True,
        )

    def _parar_tick(self):
        if self._tid:
            try:
                GLib.source_remove(self._tid)
            except Exception:
                pass
            self._tid = 0
        self._t0 = None

    def _animar_hacia(self, dest):
        dest = clamp01(dest)
        self._parar_tick()
        if not self._debe_animar():
            self._t = dest
            self.queue_draw()
            return
        self._t_desde = self._t
        self._t0 = time.monotonic()
        self._tid = GLib.timeout_add(16, self._tick)

    def _tick(self):
        if self._t0 is None:
            self._tid = 0
            return False
        elapsed = (time.monotonic() - self._t0) * 1000.0
        dest_on = self.get_active()
        self._t = t_switch(
            dest_on, elapsed, t_desde=self._t_desde, reducir=False)
        self.queue_draw()
        if elapsed >= SWITCH_MS:
            self._t = 1.0 if dest_on else 0.0
            self._t0 = None
            self._tid = 0
            return False
        return True

    def _focus_visible(self):
        try:
            return bool(self.get_state_flags() & Gtk.StateFlags.FOCUS_VISIBLE)
        except Exception:
            try:
                return bool(self.has_focus())
            except Exception:
                return False

    def _dibujar(self, _area, cr, w, h):
        pintar_interruptor(
            cr, w, h, self._t,
            hover=self._hover,
            pressed=self._pressed,
            focus=self._focus_visible(),
            disabled=not self.get_sensitive(),
        )

    def _set_hover(self, v):
        v = bool(v)
        if self._hover == v:
            return
        self._hover = v
        self.queue_draw()

    def _set_pressed(self, v):
        v = bool(v)
        if self._pressed == v:
            return
        self._pressed = v
        self.queue_draw()

    def _al_pressed(self, *_a):
        if not self.get_sensitive():
            return
        self._set_pressed(True)

    def _al_released(self, gest, n_press, _x, _y):
        self._set_pressed(False)
        if not self.get_sensitive() or n_press != 1:
            return
        try:
            if gest.get_current_button() not in (0, 1):
                return
        except Exception:
            pass
        self.set_active(not self.get_active())


def conectar_fila(fila, sw, zona=None):
    """Hace clickeable la fila (o `zona`) sin doble-toggle sobre la perilla."""
    destino = zona if zona is not None else fila
    click = Gtk.GestureClick()

    def al_click(gest, n_press, x, y):
        if n_press != 1 or not sw.get_sensitive():
            return
        try:
            if gest.get_current_button() not in (0, 1):
                return
        except Exception:
            pass
        try:
            ok, rect = sw.compute_bounds(destino)
        except Exception:
            ok, rect = False, None
        if ok and rect is not None:
            try:
                if rect.contains_point(Graphene.Point().init(x, y)):
                    return
            except Exception:
                pass
        sw.set_active(not sw.get_active())

    click.connect("released", al_click)
    destino.add_controller(click)
    try:
        fila.set_cursor_from_name("pointer")
        destino.set_cursor_from_name("pointer")
    except Exception:
        pass
    return click
