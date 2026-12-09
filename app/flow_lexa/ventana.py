"""Ventana principal: sidebar + secciones (Inicio, Lexa, Agenda, Grabaciones, …)."""
import datetime
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gtk, Pango

from flow_lexa import (
    borrar_datos,
    agenda,
    actualizar,
    ajustes,
    arranque,
    atajos,
    buscar,
    cal_parse,
    cerebro,
    claves,
    clipboard,
    diario,
    diccionario,
    dictado,
    estadisticas,
    arreglar,
    estado_sistema,
    exportar,
    gasto,
    gcal,
    grabador,
    hablantes,
    historial,
    hoy,
    memoria,
    lexa,
    llamadas,
    modo_audio,
    motion,
    nav,
    papelera,
    paths,
    recordatorios,
    resumen,
    store,
    tareas,
)
from flow_lexa import barra_lexa, perf, presupuesto, tecla_lexa, teclas
from flow_lexa import textos as tx
from flow_lexa.css import CONTENIDO_MAX, MARGEN_LATERAL, SEPARACION_PAGINA, px
from flow_lexa import dibujo as _dib
from flow_lexa.dibujo import (
    anillo_progreso, anillo_tareas, barra_apilada, barra_pedido, linea_tendencia, onda_escucha, check_exito, mapa_calor, minigrafico, tira_horas, esfera, esfera_viva, grafico_7dias, grafico_barras,
)
from flow_lexa.interruptor import Interruptor, conectar_fila
from flow_lexa import teclado
from flow_lexa.motion import (
    BARRA_MS,
    CHECK_MS,
    CONTEO_MS,
    INDICADOR_MS,
    PAGINA_MS,
    TOAST_HOLD_MS,
    TOAST_IN_MS,
    TOAST_OUT_MS,
    transicion_stack,
)
from flow_lexa.util import (
    cuando_relativo,
    error_humano,
    fecha_larga,
    formatear_bytes,
    formatear_duracion,
    formatear_fecha,
    formatear_hora,
    formatear_usd,
    grupo_dia,
    markdown_a_pango,
    miles,
    saludo,
    tiempo_ahorrado,
    truncar,
)

BUSCA_MS = 180
VENTANA_MIN_W, VENTANA_MIN_H = 640, 480
_RE_HORA = re.compile(r"^\d{1,2}[:.]\d{2}$")
_RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}")


PAGINAS_NAV = tx.NAV
PAGINAS_PIE = tx.NAV_PIE
PAGINAS = tuple((c, t) for c, t, _i in PAGINAS_NAV + PAGINAS_PIE)


perf.instalar()  # no-op sin FLOW_LEXA_PERF=1


class TextoWrap(Gtk.Widget):
    """Texto que se ajusta al ancho asignado (Gtk.Label no envuelve: pide
    el ancho sin cortar y pinta una sola línea). HEIGHT_FOR_WIDTH, min 0.
    lineas=N recorta con '…'. Sin hexpand: empuja el ancho y no baja de renglón."""

    __gtype_name__ = "FlowLexaTextoWrap"

    def __init__(self, texto="", max_lineas=None, **kwargs):
        super().__init__(**kwargs)
        self._texto = texto or ""
        self._max_lineas = int(max_lineas) if max_lineas else None
        self._hits = []
        self._hit_activo = None
        self.set_halign(Gtk.Align.FILL)
        # min 0: no empuja la ventana. hexpand: toma el ancho de la tarjeta.
        self.set_hexpand(True)
        try:
            self.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def set_texto(self, texto):
        self._texto = texto or ""
        self.queue_resize()

    def set_hits(self, hits, activo=None):
        self._hits = list(hits or [])
        self._hit_activo = activo
        self.queue_draw()

    def _layout(self, width):
        layout = self.create_pango_layout(self._texto)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        if width and width > 0:
            layout.set_width(int(width) * Pango.SCALE)
        else:
            layout.set_width(-1)
        if self._max_lineas:
            layout.set_ellipsize(Pango.EllipsizeMode.END)
            layout.set_height(-self._max_lineas)
        if self._hits:
            attrs = Pango.AttrList()
            def _b(i):
                i = max(0, min(int(i), len(self._texto)))
                return len(self._texto[:i].encode("utf-8"))
            for n, par in enumerate(self._hits):
                a, z = par[0], par[1]
                if n == self._hit_activo:
                    r, g, b = 255, 193, 74
                else:
                    r, g, b = 255, 224, 138
                attr = Pango.attr_background_new(r * 257, g * 257, b * 257)
                attr.start_index = _b(a)
                attr.end_index = _b(z)
                attrs.insert(attr)
                fg = Pango.attr_foreground_new(0x1d1d, 0x1d1d, 0x1f1f)
                fg.start_index = attr.start_index
                fg.end_index = attr.end_index
                attrs.insert(fg)
            layout.set_attributes(attrs)
        return layout

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return 0, 0, -1, -1
        width = for_size if for_size > 0 else 0
        _ink, log = self._layout(width).get_pixel_extents()
        h = max(1, int(log.height))
        return h, h, -1, -1

    def do_snapshot(self, snapshot):
        w = max(0, int(self.get_width()))
        h = max(0, int(self.get_height()))
        if w <= 0 or h <= 0:
            return
        layout = self._layout(w)
        try:
            color = self.get_color()
        except AttributeError:
            color = Gdk.RGBA()
            color.parse("#1d1d1f")
        snapshot.push_clip(Graphene.Rect().init(0, 0, w, h))
        snapshot.append_layout(layout, color)
        snapshot.pop()


def _lab(texto, clase, wrap=False, chars=None, lineas=None):
    if wrap:
        lab = TextoWrap(texto or "", max_lineas=lineas)
        lab.add_css_class(clase)
        return lab
    lab = Gtk.Label(label=texto or "")
    lab.add_css_class(clase)
    lab.set_xalign(0)
    return lab


def _lab_corta(texto, clase, chars=24):
    """Etiqueta de una línea que corta con … en vez de ensanchar la fila."""
    lab = Gtk.Label(label=texto or "")
    lab.add_css_class(clase)
    lab.set_xalign(0)
    lab.set_ellipsize(Pango.EllipsizeMode.END)
    lab.set_max_width_chars(chars)
    return lab


HIST_FILAS = 50  # filas de Dictado antes de "Ver más"


def _flujo(hijos, max_cols, sep=18, homogeneo=True):
    """Columnas que bajan de renglón cuando no entran (ventana angosta)."""
    fb = Gtk.FlowBox()
    fb.set_selection_mode(Gtk.SelectionMode.NONE)
    fb.set_homogeneous(homogeneo)
    fb.set_min_children_per_line(1)
    fb.set_max_children_per_line(max_cols)
    fb.set_column_spacing(sep)
    fb.set_row_spacing(sep)
    fb.set_hexpand(True)
    fb.set_focusable(False)
    for h in hijos:
        h.set_valign(Gtk.Align.FILL)
        fb.append(h)
    return fb


def _boton(texto, clases, al_clic, accion=True):
    """Crea un botón con handler. accion=False solo para stubs deliberados (deshabilitados)."""
    b = Gtk.Button(label=texto)
    for c in clases.split():
        b.add_css_class(c)
    b.set_halign(Gtk.Align.START)
    b.set_valign(Gtk.Align.CENTER)
    try:
        b.set_cursor_from_name("pointer")
    except Exception:
        pass
    b._flow_accion = bool(accion)
    b._flow_al_clic = al_clic
    b.connect("clicked", lambda *_: al_clic())
    return b


def _marcar_accion(btn, al_clic=None):
    """Marca un Gtk.Button creado a mano como cableado (para el test de botones)."""
    btn._flow_accion = True
    if al_clic is not None:
        btn._flow_al_clic = al_clic
    return btn


def _tarjeta(clase="tarjeta"):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.add_css_class(clase)
    box.set_hexpand(True)
    box.set_halign(Gtk.Align.FILL)
    box.set_size_request(0, -1)
    try:
        box.set_overflow(Gtk.Overflow.HIDDEN)
    except AttributeError:
        pass
    return box


def _sep():
    s = Gtk.Box()
    s.add_css_class("sep")
    return s


def _entry(placeholder, texto=""):
    e = Gtk.Entry()
    e.add_css_class("campo")
    e.set_placeholder_text(placeholder)
    if texto:
        e.set_text(texto)
    e.set_hexpand(True)
    e.set_size_request(-1, px(40))
    e.set_valign(Gtk.Align.CENTER)
    return e


def _caja_texto(view, alto=80):
    caja = Gtk.Box()
    caja.add_css_class("caja-campo")
    caja.set_hexpand(True)
    caja.set_vexpand(False)
    caja.set_valign(Gtk.Align.START)
    caja.set_size_request(-1, px(alto))
    try:
        caja.set_overflow(Gtk.Overflow.HIDDEN)
    except AttributeError:
        pass
    view.set_hexpand(True)
    view.set_vexpand(True)
    view.add_css_class("campo")
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_hexpand(True)
    scroll.set_vexpand(False)
    scroll.set_size_request(-1, px(alto) - px(16))
    scroll.set_child(view)
    caja.append(scroll)
    return caja


def _fila_nav(clave, titulo, icono):
    row = Gtk.ListBoxRow()
    row.clave = clave
    try:
        row.set_cursor_from_name("pointer")
    except Exception:
        pass
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    box.add_css_class("fila-nav")
    img = Gtk.Image.new_from_icon_name(icono)
    img.set_pixel_size(px(20))
    box.append(img)
    box.append(_lab(titulo, "nav"))
    row.set_child(box)
    return row


def _burbuja_abierta():
    """¿Está abierta la burbuja de Lexa en el escritorio?"""
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    try:
        with open(os.path.join(run, "voz", "esfera.pid"), encoding="utf-8") as f:
            os.kill(int(f.read().strip()), 0)
        return True
    except (OSError, ValueError):
        return False


def _monitor_tamano():
    """(ancho, alto) del primer monitor, o None si no se puede saber."""
    try:
        mons = Gdk.Display.get_default().get_monitors()
        g = mons.get_item(0).get_geometry() if mons.get_n_items() else None
        return (g.width, g.height) if g else None
    except Exception:
        return None


def entrar_en_pantalla(w, h, monitor, margen_w=160, margen_h=180):
    """Achica el tamaño pedido para que la ventana entera (con su sombra y el panel del escritorio) entre en el
    monitor. Sin esto, en X11 (Cinnamon, 1600x900) una de 800 de alto queda con el título y el aviso de
    actualización fuera de la pantalla, arriba."""
    if not monitor:
        return w, h
    mw, mh = monitor
    return max(VENTANA_MIN_W, min(w, mw - margen_w)), max(VENTANA_MIN_H, min(h, mh - margen_h))


def reabrir_isla_tras_actualizar(run_dir=None, lanzar=None):
    """La burbuja abierta sigue con el código viejo hasta reiniciar la compu: si está viva, se cierra y se abre de
    nuevo (ya con la versión nueva). Devuelve True si la reabrió."""
    import signal
    import subprocess
    d = os.path.join(run_dir or os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz")
    try:
        with open(os.path.join(d, "isla.pid"), encoding="utf-8") as f:
            pid = int(f.read().split()[0])
        os.kill(pid, 0)
    except (OSError, ValueError, IndexError):
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    for _ in range(30):            # hasta 3 s a que suelte la pantalla
        try:
            os.kill(pid, 0)
        except OSError:
            break
        time.sleep(0.1)
    isla = os.path.expanduser("~/.local/bin/voz-isla")
    try:
        (lanzar or (lambda cmd: subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))([isla])
    except OSError:
        return False
    return True


class Ventana(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=tx.VENTANA)
        ancho_env = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        alto_env = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if ancho_env.isdigit():
            self.set_default_size(int(ancho_env), int(alto_env) if alto_env.isdigit() else 900)
        else:
            self.set_default_size(*self._tamano_guardado())
        self.add_css_class("flow-lexa")
        try:
            self.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        self._tema_chips = []
        self._tema_sig = None
        self._aplicar_tema(ajustes.tema(), aviso=False, inicial=True)
        self._pagina = "inicio"
        self._tareas_modo_sel = False
        self._tareas_elegidas = set()
        self._tareas_marcas = {}
        self._pestana = {}  # seccion → clave de pestaña
        self._stacks_pestana = {}  # seccion → Gtk.Stack interno
        self._hist_q = ""
        self._llamada_q = ""
        self._grab_filtro = "todas"
        self._llamada_sel = None
        self._grab_chips = []
        self._visibles_override = None
        self._modo_lista = "grabaciones"
        self._mis_notas_tid = 0
        self._mis_notas_lid = None
        self._titulo_tid = 0
        self._mis_notas_buf = None
        self._arranque_paso = 0
        self._arranque_forzar = False
        self._grabando = False
        self._lab_grabar = None
        self._plantilla = ajustes.plantilla_default()
        self._hist_tid = 0
        self._llamada_tid = 0
        self._lid_proceso = None
        self._tick_firma = None
        self._tick_msg = ""
        self._cols_llamada = None
        self._undo_ids = []
        self._deshacer_tid = 0
        self._inicio_animado = False
        self._kpi_labs = []
        self._graf_semana = None
        self._anims = []
        self._ind_anim = None
        self._ind_listo = False
        self._ids_llamadas_vistos = set()
        self._ids_hist_vistos = set()
        self._pila_logica = motion.PilaAvisos()
        self._aviso_widgets = {}
        self._punto_grabar = None
        self._buscar_abierto = False
        self._buscar_tid = 0
        self._buscar_q = ""
        self._lab_estado_lexa = None
        self._punto_estado = None
        self._labs_estado_lexa = []
        self._lexa_filtro = "todas"
        self._graf_gasto = None
        self._graf_ordenes = None
        self._lexa_animado = False
        self._tareas_filtro = (os.environ.get("FLOW_LEXA_TAREAS_VISTA") or "hoy").strip().lower() or "hoy"
        if self._tareas_filtro in ("prox", "próximas"):
            self._tareas_filtro = "proximas"
        self._tareas_sel = None
        self._tareas_proyecto_id = None
        self._tareas_q = ""
        self._tareas_uids = []
        self._tareas_alta = None
        self._tareas_busca = None
        self._tareas_notas = None
        self._cal_vista = "semana"
        self._gasto_detalle_abierto = False
        self._lab_grab_tiempo = None
        self._barra_nivel = None
        self._nivel_fila = None
        self._t0_grab = None
        self._atajo_captura = None
        self._cal_preview = None
        self._cal_orden = None
        self._agenda_tid = 0
        self._rec_tid = 0
        self._hist_sel = set()
        self._nota_abierto = False
        self._resumir_abierto = False
        self._diario_abierto = False
        self._estrecho = False
        self._lado_abierto = False

        tv = Adw.ToolbarView()
        try:
            tv.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        try:
            tv.set_extend_content_to_top_edge(True)
        except AttributeError:
            pass
        try:
            tv.set_extend_content_to_bottom_edge(True)
        except AttributeError:
            pass

        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        split.add_css_class("cuerpo-ventana")
        try:
            split.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        self._lado = self._armar_lado()
        split.append(self._lado)

        self._stack = Gtk.Stack()
        self._stack.set_hexpand(True)
        self._stack.set_vexpand(True)
        self._stack.set_hhomogeneous(False)
        self._stack.set_vhomogeneous(False)
        self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_transition_duration(PAGINA_MS)
        try:
            self._stack.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)
        try:
            overlay.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        overlay.set_child(self._stack)
        overlay.add_overlay(self._armar_pila_avisos())
        # Controles de Lexa (Oído, Hablar, campo, Charlar): viven en la página Lexa.
        self._barra = barra_lexa.crear_barra(self)
        self._b_charla = self._barra._b_charla
        self._cuerpo_ov = overlay
        split.append(overlay)

        # Ventana angosta: la barra lateral se esconde y este botón la muestra/oculta.
        self._barra_estrecha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._barra_estrecha.set_margin_start(px(10))
        self._barra_estrecha.set_margin_end(px(10))
        self._barra_estrecha.set_margin_top(px(6))
        self._barra_estrecha.set_margin_bottom(px(2))
        self._barra_estrecha.set_visible(False)
        self._btn_menu_lado = Gtk.Button.new_from_icon_name("open-menu-symbolic")
        self._btn_menu_lado.add_css_class("boton-ghost")
        self._btn_menu_lado.set_tooltip_text(tx.NAV_MENU)
        self._btn_menu_lado.update_property([Gtk.AccessibleProperty.LABEL], [tx.NAV_MENU])
        self._btn_menu_lado.connect("clicked", lambda *_a: self._alternar_lado())
        self._barra_estrecha.append(self._btn_menu_lado)
        cuerpo_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        cuerpo_col.set_hexpand(True)
        cuerpo_col.set_vexpand(True)
        cuerpo_col.append(self._barra_estrecha)
        cuerpo_col.append(split)
        split.set_vexpand(True)

        root_ov = Gtk.Overlay()
        root_ov.set_hexpand(True)
        root_ov.set_vexpand(True)
        try:
            root_ov.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        root_ov.set_child(cuerpo_col)
        root_ov.add_overlay(self._armar_buscar())
        root_ov.add_overlay(self._armar_nota())
        root_ov.add_overlay(self._armar_gasto())
        root_ov.add_overlay(self._armar_resumir())
        root_ov.add_overlay(self._armar_diario())
        root_ov.add_overlay(self._armar_arranque())
        self._root_ov = root_ov

        self._toasts = Adw.ToastOverlay()
        try:
            self._toasts.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        caja_banner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        caja_banner.set_hexpand(True)
        caja_banner.set_vexpand(True)
        caja_banner.append(self._armar_banner_actualizar())
        caja_banner.append(root_ov)
        self._toasts.set_child(caja_banner)
        tv.set_content(self._toasts)
        self.set_content(tv)

        self._armar_breakpoint_estrecho()
        self.connect("close-request", self._al_cerrar_ventana)
        self.connect("map", self._al_map_win)
        self.connect("unmap", self._al_unmap_win)
        teclas = Gtk.EventControllerKey()
        teclas.connect("key-pressed", self._al_tecla)
        self.add_controller(teclas)
        # Antes que los widgets: flechas entre barra y contenido.
        teclas_nav = Gtk.EventControllerKey()
        teclas_nav.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        teclas_nav.connect("key-pressed", self._al_tecla_nav)
        self.add_controller(teclas_nav)

        try:
            grabador.recuperar_incompletas()
        except Exception:
            pass
        self._recargar()
        self._arranque_en_hilo()
        inicial = (os.environ.get("FLOW_LEXA_PAGINA") or "inicio").strip() or "inicio"
        self.mostrar(inicial)
        GLib.timeout_add(400, self._tick_grabacion)
        GLib.timeout_add_seconds(3600, self._tick_purga)
        GLib.timeout_add(200, self._al_abrir_agenda)
        GLib.timeout_add_seconds(1800, self._tick_agenda)
        GLib.timeout_add_seconds(20, self._tick_recordatorios)
        self._aplicar_reducir()
        if not paths.es_test():
            GLib.timeout_add(4000, lambda: self._buscar_actualizacion_auto() and False)
            GLib.timeout_add_seconds(24 * 3600, self._buscar_actualizacion_auto)
        if os.environ.get("FLOW_LEXA_MOSTRAR_DESHACER") == "1":
            self._mostrar_deshacer()
        if os.environ.get("FLOW_LEXA_MOSTRAR_AVISOS") == "1":
            self.aviso(tx.COPIADO, check=True)
            self._mostrar_deshacer()
        if os.environ.get("FLOW_LEXA_MOSTRAR_BUSCAR") == "1":
            q0 = os.environ.get("FLOW_LEXA_BUSCAR_Q") or "reunión"
            GLib.idle_add(lambda: self._abrir_buscar(q0) or False)
        if os.environ.get("FLOW_LEXA_MOSTRAR_NOTA") == "1":
            qn = os.environ.get("FLOW_LEXA_NOTA_TEXTO") or "idea para Plan Lexa"
            GLib.idle_add(lambda: self._abrir_nota(qn) or False)
        if os.environ.get("FLOW_LEXA_MOSTRAR_RESUMIR") == "1":
            GLib.idle_add(lambda: self._abrir_resumir(origen="hoy") or False)
        if os.environ.get("FLOW_LEXA_MOSTRAR_DIARIO") == "1":
            GLib.idle_add(lambda: self._abrir_diario() or False)
        if os.environ.get("FLOW_LEXA_ABRIR_MENU") == "1":
            GLib.timeout_add(700, self._abrir_menu_captura)
        forzar_arr = os.environ.get("FLOW_LEXA_ARRANQUE") == "1"
        if forzar_arr or (not paths.es_test() and arranque.debe_mostrar()):
            GLib.timeout_add(500, self._abrir_arranque)
        cap = (os.environ.get("FLOW_LEXA_CAPTURAR_DIR") or "").strip()
        cap_nom = (os.environ.get("FLOW_LEXA_CAPTURAR_NOMBRE") or "").strip()
        if cap and cap_nom:
            GLib.timeout_add(1100, lambda d=cap, n=cap_nom: self._capturar_uno(d, n) or False)
        elif cap:
            GLib.timeout_add(1200, lambda d=cap: self._capturar_obrero(d) or False)

    # ------------------------------------------------------------------ actualizaciones con un botón
    def _armar_banner_actualizar(self):
        b = Adw.Banner.new(tx.ACT_BANNER)
        b.set_button_label(tx.ACT_BOTON)
        b.set_revealed(False)
        b.add_css_class("banner-actualizar")
        b.connect("button-clicked", lambda *_a: self._abrir_actualizar())
        self._banner_act = b
        self._act_version = None
        self._act_ocupada = False
        self._act_manual_en_curso = False
        return b

    def _buscar_actualizacion_auto(self):
        """Al abrir (una vez, ver el lambda de 4 s) y cada 24 h. Devuelve True: el reloj de 24 h sigue."""
        if ajustes.avisar_actualizacion():
            self._buscar_actualizacion()
        return True

    def _buscar_actualizacion(self, manual=False):
        """Mira en un hilo aparte (nunca bloquea la ventana). manual=True: dice qué encontró."""
        def trabajo():
            nueva, estado = None, "sin_comprobar"
            try:
                if manual:
                    estado, _inst, nueva = actualizar.estado_para_doctor(True, 5)
                else:
                    nueva = actualizar.buscar_si_toca()
                    estado = "nueva" if nueva else "al_dia"
                if nueva and not manual:
                    actualizar.avisar_una_vez(nueva, tx.ACT_AVISO_TIT, tx.ACT_AVISO_CUERPO)
            except Exception:
                nueva, estado = None, "sin_comprobar"
            GLib.idle_add(self._tras_buscar_actualizacion, nueva, estado, manual)
        threading.Thread(target=trabajo, daemon=True).start()

    def _tras_buscar_actualizacion(self, nueva, estado, manual):
        self._act_version = nueva
        self._banner_act.set_revealed(bool(nueva))
        if manual:
            if nueva:
                self.aviso(tx.ACT_BANNER, check=True)
            elif estado == "desarrollo":
                self.aviso(tx.ACT_DESARROLLO)
            elif estado == "al_dia":
                self.aviso(tx.ACT_AL_DIA, check=True)
            else:
                self.aviso(tx.ACT_NO_COMPROBO)
        btn = getattr(self, "_btn_buscar_act", None)
        if btn is not None and (manual or not self._act_manual_en_curso):
            self._act_manual_en_curso = False
            btn.set_sensitive(True)
            btn.set_label(tx.ACT_BUSCAR)
        return False

    def _al_buscar_actualizacion(self, *_a):
        btn = getattr(self, "_btn_buscar_act", None)
        if btn is not None:
            btn.set_sensitive(False)
            btn.set_label(tx.ACT_BUSCANDO)
        self._act_manual_en_curso = True
        self._buscar_actualizacion(manual=True)

    def _al_avisar_actualizacion(self, sw, *_a):
        try:
            ajustes.guardar("avisar_actualizacion", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        if not sw.get_active():
            self._banner_act.set_revealed(False)

    def _abrir_actualizar(self):
        """Diálogo con barra de progreso: Bajando… Instalando… Listo."""
        if self._act_ocupada:
            return
        self._act_ocupada = True
        dlg = Adw.AlertDialog(heading=tx.ACT_TIT, body=tx.ACT_BAJANDO)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        barra = Gtk.ProgressBar()
        barra.set_fraction(0.0)
        caja.append(barra)
        dlg.set_extra_child(caja)
        dlg.add_response("cerrar", tx.ACT_CERRAR)
        dlg.set_response_enabled("cerrar", False)
        dlg.set_close_response("cerrar")
        self._act_dlg = dlg
        textos = {"bajando": tx.ACT_BAJANDO, "instalando": tx.ACT_INSTALANDO, "listo": tx.ACT_LISTO}

        def pintar(frac, clave):
            barra.set_fraction(max(0.0, min(1.0, float(frac))))
            dlg.set_body(textos.get(clave, tx.ACT_INSTALANDO))
            return False

        def terminado(ok, msg):
            self._act_ocupada = False
            barra.set_fraction(1.0 if ok else barra.get_fraction())
            dlg.set_response_enabled("cerrar", True)
            if ok:
                self._act_version = None
                self._banner_act.set_revealed(False)
                dlg.set_heading(tx.ACT_OK_TIT)
                dlg.set_body(tx.ACT_OK_DET)
                dlg.add_response("reiniciar", tx.ACT_REINICIAR)
                dlg.set_response_appearance("reiniciar", Adw.ResponseAppearance.SUGGESTED)
                dlg.set_default_response("reiniciar")
            else:
                dlg.set_heading(tx.ACT_FALLO_TIT)
                dlg.set_body(msg or tx.ACT_NO_COMPROBO)
                dlg.add_response("reintentar", tx.ACT_REINTENTAR)
                dlg.set_response_appearance("reintentar", Adw.ResponseAppearance.SUGGESTED)
                dlg.set_default_response("reintentar")
            return False

        def al_responder(_d, resp):
            if resp == "reiniciar":
                self._reiniciar_lexa()
            elif resp == "reintentar":
                GLib.idle_add(self._abrir_actualizar)

        dlg.connect("response", al_responder)

        def trabajo():
            try:
                ok, msg = actualizar.actualizar(lambda f, c: GLib.idle_add(pintar, f, c))
            except Exception:
                ok, msg = False, actualizar.ERR_INSTALAR
            GLib.idle_add(terminado, ok, msg)
        threading.Thread(target=trabajo, daemon=True).start()
        dlg.present(self)

    def _reiniciar_lexa(self):
        """Arranca Lexa de nuevo con lo mismo con que arrancó (la versión nueva ya está en disco)."""
        reabrir_isla_tras_actualizar()
        try:
            os.execv(sys.executable, [sys.executable] + list(sys.argv))
        except OSError:
            self.aviso(tx.ACT_OK_DET)

    def _tamano_guardado(self):
        we = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        he = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if we.isdigit() and he.isdigit():
            return max(int(we), VENTANA_MIN_W), max(int(he), VENTANA_MIN_H)
        try:
            w = int(ajustes.leer("ventana_w") or 0)
            h = int(ajustes.leer("ventana_h") or 0)
        except (TypeError, ValueError):
            w = h = 0
        if not (w >= VENTANA_MIN_W and h >= VENTANA_MIN_H):
            w, h = 1200, 800
        return entrar_en_pantalla(w, h, _monitor_tamano())

    def _al_cerrar_ventana(self, *_a):
        try:
            w, h = int(self.get_width()), int(self.get_height())
            if w >= VENTANA_MIN_W and h >= VENTANA_MIN_H:
                ajustes.guardar("ventana_w", str(w))
                ajustes.guardar("ventana_h", str(h))
        except Exception:
            pass
        return False

    # --- Navegación por teclado: barra lateral <-> contenido ---

    def _filas_nav(self):
        filas = []
        for lista in (self._lista, self._lista_pie):
            i = 0
            while (row := lista.get_row_at_index(i)) is not None:
                filas.append(row)
                i += 1
        return filas

    ANCHO_ESTRECHO = 720

    def _armar_breakpoint_estrecho(self):
        """Por debajo de ANCHO_ESTRECHO px la barra lateral se esconde (libadwaita 1.4+)."""
        try:
            bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(
                f"max-width: {self.ANCHO_ESTRECHO}px"))
            bp.connect("apply", lambda *_a: self._aplicar_estrecho(True))
            bp.connect("unapply", lambda *_a: self._aplicar_estrecho(False))
            self.add_breakpoint(bp)
        except Exception:
            # Sin Adw.Breakpoint: se mira el ancho cada tanto.
            GLib.timeout_add(300, self._vigilar_ancho)

    def _vigilar_ancho(self):
        w = int(self.get_width() or 0)
        if w > 0:
            est = w < self.ANCHO_ESTRECHO
            if est != self._estrecho:
                self._aplicar_estrecho(est)
        return True

    def _aplicar_estrecho(self, estrecho):
        self._estrecho = bool(estrecho)
        if not self._estrecho:
            self._lado_abierto = False
        self._barra_estrecha.set_visible(self._estrecho)
        self._sincronizar_lado()

    def _sincronizar_lado(self):
        """Ancho normal: barra a la izquierda. Angosto: o la barra o la página, según el botón."""
        if not self._estrecho:
            self._lado.set_visible(True)
            self._lado.set_hexpand(False)
            self._cuerpo_ov.set_visible(True)
            return
        self._lado.set_visible(self._lado_abierto)
        self._lado.set_hexpand(True)
        self._cuerpo_ov.set_visible(not self._lado_abierto)

    def _alternar_lado(self, abrir=None):
        if not self._estrecho:
            return
        self._lado_abierto = (not self._lado_abierto) if abrir is None else bool(abrir)
        self._sincronizar_lado()
        if self._lado_abierto:
            # Tarde: al mostrarse la barra, GTK reparte el foco solo y no hay que pisarlo.
            GLib.idle_add(lambda: self._foco_a_barra() and False)

    def _foco_a_barra(self):
        if self._estrecho and not self._lado_abierto:
            self._lado_abierto = True
            self._sincronizar_lado()
        row = self._lista.get_selected_row() or self._lista_pie.get_selected_row()
        if row is not None:
            row.grab_focus()
        return True

    def _foco_a_contenido(self, ultimo=False):
        if self._estrecho and self._lado_abierto:
            self._lado_abierto = False
            self._sincronizar_lado()
        pagina = self._stack.get_visible_child()
        lista = teclado.paradas(pagina) if pagina is not None else []
        if lista:
            teclado.enfocar(lista[-1 if ultimo else 0])
        return True

    def _mover_en_barra(self, foco, paso):
        filas = self._filas_nav()
        i = filas.index(foco) if foco in filas else 0
        destino = filas[(i + paso) % len(filas)]
        self._nav_teclado = True
        try:
            destino.get_parent().select_row(destino)
        finally:
            self._nav_teclado = False
        destino.grab_focus()
        return True

    def _desplazar_pagina(self, dy):
        """True si la página se movió."""
        foco = self.get_focus()
        sw = foco.get_ancestor(Gtk.ScrolledWindow) if foco is not None else None
        if sw is None:
            return False
        adj = sw.get_vadjustment()
        antes = adj.get_value()
        adj.set_value(antes + dy)
        return adj.get_value() != antes

    @staticmethod
    def _lista_de(w):
        """La lista con selección (menú de Ajustes, Grabaciones) a la que pertenece la fila w."""
        if isinstance(w, Gtk.ListBoxRow) and w.get_selectable():
            caja = w.get_parent()
            if isinstance(caja, Gtk.ListBox) \
                    and caja.get_selection_mode() == Gtk.SelectionMode.SINGLE:
                return caja
        return None

    def _entrar_a(self, destino):
        """Entrando a una lista desde afuera se vuelve a la fila elegida, sin cambiarla."""
        caja = self._lista_de(destino)
        elegida = caja.get_selected_row() if caja is not None else None
        foco = self.get_focus()
        if elegida is not None and self._lista_de(foco) is not caja:
            elegida.grab_focus()
        else:
            teclado.enfocar(destino)
        return True

    def _al_tecla_nav(self, _c, keyval, _code, state):
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK
                    | Gdk.ModifierType.SUPER_MASK):
            return False
        foco = self.get_focus()
        if foco is None:
            return False
        if foco.is_ancestor(self._nav_overlay):
            if keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
                return self._mover_en_barra(foco, 1)
            if keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
                return self._mover_en_barra(foco, -1)
            if keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right, Gdk.KEY_Return,
                          Gdk.KEY_KP_Enter, Gdk.KEY_Tab):
                return self._foco_a_contenido()
            if keyval == Gdk.KEY_ISO_Left_Tab:
                return self._foco_a_contenido(ultimo=True)
            return False
        if not foco.is_ancestor(self._stack):
            return False  # búsqueda, nota, resumen: son paneles propios
        if isinstance(foco, (Gtk.TextView, Gtk.Scale, Gtk.SpinButton)):
            return False
        return self._mover_en_contenido(foco, keyval)

    def _mover_en_contenido(self, foco, keyval):
        texto = isinstance(foco, Gtk.Text)
        if keyval == Gdk.KEY_Escape:
            if texto and foco.get_text() and foco.get_ancestor(Gtk.SearchEntry) is not None:
                return False  # primero borra la búsqueda
            return self._foco_a_barra()
        tab = keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab)
        baja = keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down)
        sube = keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up)
        izq = keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left)
        der = keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right)
        if not (tab or baja or sube or izq or der):
            return False
        if texto:
            # Las flechas mueven el cursor; en la punta del texto, salen del campo.
            pos = foco.get_position()
            if (izq and pos > 0) or (der and pos < foco.get_text_length()):
                return False
        if (baja or sube) and self._pagina == "agenda" \
                and self._pestana.get("agenda") == "tareas":
            return False  # sus flechas eligen tarea
        pagina = self._stack.get_visible_child()
        lista = teclado.paradas(pagina)
        if foco not in lista:
            return self._foco_a_barra() if izq else False
        i = lista.index(foco)
        caja = self._lista_de(foco)
        if caja is not None and not tab:
            if der:
                # Al panel: la primera parada que no sea de esta lista.
                for w in lista:
                    if w.get_parent() is not caja:
                        teclado.enfocar(w)
                        break
                return True
            if baja or sube:
                vecina = caja.get_row_at_index(foco.get_index() + (1 if baja else -1))
                if vecina is not None:
                    teclado.enfocar(vecina)
                    return True
                if baja:
                    return True  # el final de la lista no salta a otro panel
        if tab:
            j = i - 1 if keyval == Gdk.KEY_ISO_Left_Tab else i + 1
            if 0 <= j < len(lista):
                teclado.enfocar(lista[j])
                return True
            return self._foco_a_barra()
        direccion = "abajo" if baja else "arriba" if sube else "izq" if izq else "der"
        rects = [teclado.rectangulo(w, pagina) for w in lista]
        otros = [k for k, r in enumerate(rects) if r is not None and k != i]
        if (baja or sube) and rects[i] is not None:
            # Una lista al costado no es lo que está arriba o abajo de este control.
            x0, ancho = rects[i][0], rects[i][2]
            otros = [k for k in otros
                     if self._lista_de(lista[k]) is None or self._lista_de(lista[k]) is caja
                     or (rects[k][0] < x0 + ancho and x0 < rects[k][0] + rects[k][2])]
        n = None
        if rects[i] is not None:
            n = teclado.elegir(rects[i], [rects[k] for k in otros], direccion)
        if n is not None:
            actual, destino = rects[i], rects[otros[n]]
            lejos = abs(destino[1] - actual[1]) > pagina.get_height() * 0.8
            if (baja or sube) and lejos:
                self._desplazar_pagina(90 if baja else -90)
                return True
            return self._entrar_a(lista[otros[n]])
        if izq:
            return self._foco_a_barra()
        if baja or sube:
            if self._desplazar_pagina(90 if baja else -90) or baja:
                return True
            # Arriba de todo del panel: vuelve a su lista, si la página tiene una.
            for w in lista:
                if self._lista_de(w) is not None:
                    return self._entrar_a(w)
        return True

    def _al_tecla(self, _c, keyval, _code, state):
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        if ctrl and keyval in (Gdk.KEY_l, Gdk.KEY_L):
            if self._pagina != "lexa":
                self._ir("lexa")
            GLib.idle_add(lambda: self._barra.enfocar_campo() or False)
            return True
        if keyval == Gdk.KEY_Escape and self._barra.panel_abierto() and not self._buscar_abierto:
            self._barra.cerrar_panel()
            return True
        if ctrl and keyval in (Gdk.KEY_f, Gdk.KEY_F):
            busca = getattr(self, "_trans_busca", None)
            if self._pagina == "grabaciones" and busca is not None:
                busca.grab_focus()
                return True
            # Ctrl+F en Dictado = buscar dictados (no la paleta Ctrl+K)
            if self._pagina == "dictado":
                hist = getattr(self, "_hist_busca", None)
                if hist is not None:
                    self.mostrar("dictado", pestana="historial")
                    hist.grab_focus()
                    return True
        if keyval in (Gdk.KEY_F3,) or (ctrl and keyval in (Gdk.KEY_g, Gdk.KEY_G)):
            if self._pagina == "grabaciones" and getattr(self, "_trans_hits", None):
                atrás = bool(state & Gdk.ModifierType.SHIFT_MASK)
                self._trans_siguiente(-1 if atrás else 1)
                return True
        if ctrl and keyval in (Gdk.KEY_k, Gdk.KEY_K):
            if self._buscar_abierto:
                self._cerrar_buscar()
            else:
                self._abrir_buscar()
            return True
        if ctrl and keyval in (Gdk.KEY_n, Gdk.KEY_N):
            if self._nota_abierto:
                self._cerrar_nota()
            else:
                self._abrir_nota()
            return True
        if ctrl and keyval in (Gdk.KEY_z, Gdk.KEY_Z):
            if self._buscar_abierto:
                return False
            foco = self.get_focus()
            if isinstance(foco, (Gtk.Entry, Gtk.TextView, Gtk.SearchEntry)):
                return False
            self._deshacer()
            return True
        if keyval == Gdk.KEY_Escape:
            if self._buscar_abierto:
                self._cerrar_buscar()
                return True
            if self._nota_abierto:
                self._cerrar_nota()
                return True
            if self._resumir_abierto:
                self._cerrar_resumir()
                return True
            if self._diario_abierto:
                self._cerrar_diario()
                return True
            return False
        tecla = None
        if keyval in (Gdk.KEY_n, Gdk.KEY_N):
            tecla = "n"
        elif keyval in (Gdk.KEY_x, Gdk.KEY_X):
            tecla = "x"
        elif keyval == Gdk.KEY_slash:
            tecla = "/"
        elif keyval == Gdk.KEY_Up:
            tecla = "Up"
        elif keyval == Gdk.KEY_Down:
            tecla = "Down"
        elif keyval in (Gdk.KEY_e, Gdk.KEY_E):
            tecla = "e"
        elif keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            tecla = "Delete"
        elif keyval == Gdk.KEY_question:
            tecla = "?"
        if tecla is None:
            return False
        foco = self.get_focus()
        tipo = type(foco).__name__ if foco is not None else ""
        pag_atajo = self._pagina
        if self._pagina == "agenda" and self._pestana.get("agenda") == "tareas":
            pag_atajo = "agenda"
        elif self._pagina == "agenda":
            pag_atajo = "calendario"  # no aplica atajos de tareas
        r = atajos.interpretar(
            tecla,
            foco_texto=atajos.foco_es_texto(tipo),
            pagina=pag_atajo,
            hay_seleccion=bool(self._tareas_sel),
            ctrl=ctrl,
        )
        if not r:
            return False
        return self._al_atajo_tareas(r["accion"])

    def _quiere_animar(self):
        # En tests el slide del stack deja X intermedias y rompe medidas de margen.
        if paths.es_test():
            return False
        if ajustes.reducir_movimiento():
            return False
        return motion.gtk_animaciones_activas()

    def _debe_animar(self):
        if not self._quiere_animar():
            return False
        try:
            if not self.get_mapped():
                return False
        except Exception:
            pass
        try:
            if not self.is_visible():
                return False
        except Exception:
            pass
        return True

    def _aplicar_reducir(self):
        if ajustes.reducir_movimiento() or not motion.gtk_animaciones_activas():
            self.add_css_class("reducir-movimiento")
            self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
            self._stack.set_transition_duration(0)
        else:
            self.remove_css_class("reducir-movimiento")
            self._stack.set_transition_duration(PAGINA_MS)

    def _al_map_win(self, *_a):
        self._aplicar_reducir()
        for a in list(self._anims):
            try:
                if a.get_state() == Adw.AnimationState.PAUSED:
                    a.resume()
            except Exception:
                pass
        if not self._inicio_animado:
            GLib.idle_add(self._lanzar_anims_inicio)
        GLib.idle_add(lambda: self._mover_indicador(animar=False) or False)
        return False

    def _al_unmap_win(self, *_a):
        for a in list(self._anims):
            try:
                a.pause()
            except Exception:
                pass
        return False

    def _animar(self, widget, inicio, fin, ms, aplicar, easing=None):
        aplicar(fin if not self._debe_animar() else inicio)
        if not self._debe_animar():
            aplicar(fin)
            return None
        prev = getattr(widget, "_adw_anim", None)
        if prev is not None:
            try:
                prev.pause()
            except Exception:
                pass
        def cb(value):
            aplicar(value)
        try:
            target = Adw.CallbackAnimationTarget.new(cb)
            anim = Adw.TimedAnimation.new(
                widget, float(inicio), float(fin), int(ms), target)
            anim.set_easing(easing or Adw.Easing.EASE_OUT_CUBIC)
            anim.set_follow_enable_animations_setting(True)
        except Exception:
            aplicar(fin)
            return None
        widget._adw_anim = anim
        self._anims.append(anim)

        def _limpio(*_):
            if anim in self._anims:
                self._anims.remove(anim)
        try:
            anim.connect("done", _limpio)
        except Exception:
            pass
        anim.play()
        return anim

    def aviso(self, msg, check=False, deshacer=False, acciones=None):
        self._empujar_aviso(msg, check=check, deshacer=deshacer, acciones=acciones)

    def _armar_pila_avisos(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        box.add_css_class("pila-avisos")
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.END)
        box.set_margin_bottom(px(18))
        box.set_margin_start(px(16))
        box.set_margin_end(px(16))
        try:
            box.set_can_target(True)
        except AttributeError:
            pass
        self._pila_box = box
        self._aviso_deshacer = box
        return box

    @staticmethod
    def _clamp_dialogo(card, maximo):
        """Diálogo overlay: ancho máximo `maximo`, sin mínimo fijo; en ventana chica deja margen a los lados."""
        card.set_halign(Gtk.Align.FILL)
        clamp = Adw.Clamp()
        try:
            clamp.set_unit(Adw.LengthUnit.PX)
        except (AttributeError, TypeError):
            pass
        clamp.set_maximum_size(int(maximo))
        clamp.set_tightening_threshold(int(maximo))
        clamp.set_halign(Gtk.Align.FILL)
        clamp.set_valign(card.get_valign())
        clamp.set_margin_start(px(16))
        clamp.set_margin_end(px(16))
        clamp.set_child(card)
        return clamp

    def _armar_buscar(self):
        rev = Gtk.Revealer()
        try:
            tipo = Gtk.RevealerTransitionType.CROSSFADE
        except AttributeError:
            tipo = Gtk.RevealerTransitionType.NONE
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS)
        rev.set_reveal_child(False)
        rev.set_hexpand(True)
        rev.set_vexpand(True)
        rev.set_halign(Gtk.Align.FILL)
        rev.set_valign(Gtk.Align.FILL)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_buscar())
        fondo.add_controller(click)

        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("buscar-vidrio")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(72))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)

        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.BUSCAR_PALETA)
        busca.set_hexpand(True)
        busca.connect("search-changed", self._al_buscar_global)
        busca.connect("activate", lambda *_: self._activar_primero_buscar())
        teclas = Gtk.EventControllerKey()
        teclas.connect("key-pressed", self._al_tecla_buscar)
        busca.add_controller(teclas)
        card.append(busca)
        self._buscar_entry = busca

        lista = Gtk.ListBox()
        lista.add_css_class("lista-buscar")
        lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        lista.connect("row-activated", self._al_activar_buscar)
        teclas_l = Gtk.EventControllerKey()
        teclas_l.connect("key-pressed", self._al_tecla_lista_buscar)
        lista.add_controller(teclas_l)
        # Sin scroll la lista (hasta 50 filas) alargaba la card más que la ventana.
        sw_lista = Gtk.ScrolledWindow()
        sw_lista.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw_lista.set_propagate_natural_height(True)
        sw_lista.set_max_content_height(px(380))
        sw_lista.set_child(lista)
        card.append(sw_lista)
        self._buscar_lista_sw = sw_lista
        self._buscar_lista = lista

        vacio = _lab(tx.BUSCAR_VACIO, "vacio")
        vacio.set_wrap(True)
        card.append(vacio)
        self._buscar_vacio = vacio

        ov.add_overlay(self._clamp_dialogo(card, px(480)))
        rev.set_child(ov)
        self._buscar_rev = rev
        return rev

    def _revealer_overlay(self):
        rev = Gtk.Revealer()
        try:
            tipo = Gtk.RevealerTransitionType.CROSSFADE
        except AttributeError:
            tipo = Gtk.RevealerTransitionType.NONE
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS)
        rev.set_reveal_child(False)
        rev.set_hexpand(True)
        rev.set_vexpand(True)
        rev.set_halign(Gtk.Align.FILL)
        rev.set_valign(Gtk.Align.FILL)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass
        return rev

    def _armar_nota(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_nota())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(56))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        card.append(_lab(tx.CAPTURA_RAPIDA, "titulo-seccion"))
        card.append(_lab(tx.NOTA_PISTA, "meta", wrap=True))
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        card.append(_caja_texto(view, alto=120))
        self._nota_view = view
        self._nota_prop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._nota_prop_box.set_visible(False)
        card.append(self._nota_prop_box)
        self._nota_aviso = Gtk.Label(label="")
        self._nota_aviso.add_css_class("alerta")
        self._nota_aviso.set_xalign(0)
        self._nota_aviso.set_wrap(True)
        self._nota_aviso.set_visible(False)
        card.append(self._nota_aviso)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.BTN_GUARDAR, "boton-principal", self._al_guardar_nota))
        acc.append(_boton(tx.CAL_ORDENAR_IA, "boton-vidrio", self._al_ordenar_nota))
        acc.append(_boton(tx.BTN_CERRAR, "boton-vidrio", self._cerrar_nota))
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(520)))
        rev.set_child(ov)
        self._nota_rev = rev
        self._nota_propuesta = None
        return rev

    def _abrir_nota(self, texto=""):
        if not paths.cerebro_activo():
            self.aviso(tx.OBSIDIAN_SIN_CARPETA)
            return
        self._nota_abierto = True
        self._nota_propuesta = None
        rev = getattr(self, "_nota_rev", None)
        if rev is None:
            return
        animar = self._debe_animar()
        try:
            rev.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE if animar
                else Gtk.RevealerTransitionType.NONE
            )
        except Exception:
            pass
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        buf = self._nota_view.get_buffer()
        if texto:
            buf.set_text(texto)
        prop = getattr(self, "_nota_prop_box", None)
        if prop is not None:
            self._vaciar(prop)
            prop.set_visible(False)
        av = getattr(self, "_nota_aviso", None)
        if av is not None:
            av.set_visible(False)
        if os.environ.get("FLOW_LEXA_NOTA_PROPUESTA") == "1":
            self._al_ordenar_nota()
        GLib.idle_add(lambda: self._nota_view.grab_focus() or False)
        return False

    def _cerrar_nota(self):
        self._nota_abierto = False
        rev = getattr(self, "_nota_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _texto_nota(self):
        buf = self._nota_view.get_buffer()
        start, end = buf.get_start_iter(), buf.get_end_iter()
        return buf.get_text(start, end, True) or ""

    def _al_guardar_nota(self):
        texto = self._texto_nota()
        r = cerebro.guardar_nota(
            texto, origen="atajo", propuesta=self._nota_propuesta,
        )
        if not r.get("ok"):
            av = getattr(self, "_nota_aviso", None)
            if av is not None:
                av.set_text(r.get("aviso") or tx.NO_PUDE_GUARDAR)
                av.set_visible(True)
            self.aviso(r.get("aviso") or tx.NO_PUDE_GUARDAR)
            return
        self._cerrar_nota()
        self._nota_undo_path = r.get("path")
        self.aviso(r.get("aviso") or tx.NOTA_OK, check=True, deshacer=True)
        if getattr(self, "_pagina", "") == "inicio":
            self._recargar()

    def _al_ordenar_nota(self):
        texto = self._texto_nota()
        self.aviso(tx.ORDENANDO)

        def work():
            try:
                r = cerebro.ordenar_ia(texto)
            except Exception as e:
                r = {"ok": False, "aviso": str(e), "propuesta": None}
            GLib.idle_add(self._fin_ordenar_nota, r)

        threading.Thread(target=work, daemon=True).start()

    def _fin_ordenar_nota(self, r):
        if not r.get("ok"):
            av = getattr(self, "_nota_aviso", None)
            if av is not None:
                av.set_text(r.get("aviso") or tx.NO_PUDE_ORDENAR)
                av.set_visible(True)
            self.aviso(r.get("aviso") or tx.NO_PUDE_ORDENAR)
            return False
        prop = r.get("propuesta") or {}
        self._nota_propuesta = prop
        box = getattr(self, "_nota_prop_box", None)
        if box is None:
            return False
        self._vaciar(box)
        box.append(_lab(tx.PROPUESTA_NOTA, "etiqueta"))
        box.append(_lab(tx.ROT_TITULO + str(prop.get("titulo") or tx.GRABACIONES_SUB), "cuerpo", wrap=True))
        tags = prop.get("etiquetas") or []
        if tags:
            box.append(_lab(tx.ROT_ETIQUETAS + ", ".join(tags), "meta", wrap=True))
        box.append(_lab(tx.ROT_CARPETA + str(prop.get("carpeta") or "Inbox"), "cuerpo"))
        box.set_visible(True)
        self.aviso(tx.PROPUESTA_LISTA, check=True)
        return False

    def _armar_resumir(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_resumir())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(48))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        card.append(_lab(tx.RESUMIR_TIT, "titulo-seccion"))
        card.append(_lab(
            tx.RESUMIR_PISTA,
            "meta", wrap=True,
        ))
        tipos = [t[1] for t in resumen.TIPOS_TEXTO]
        combo = Gtk.DropDown.new_from_strings(tipos)
        combo.add_css_class("combo-vidrio")
        combo.set_halign(Gtk.Align.START)
        card.append(combo)
        self._resumir_combo = combo
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        card.append(_caja_texto(view, alto=140))
        self._resumir_view = view
        self._resumir_costo = Gtk.Label(label="")
        self._resumir_costo.add_css_class("meta")
        self._resumir_costo.set_xalign(0)
        self._resumir_costo.set_wrap(True)
        card.append(self._resumir_costo)
        self._resumir_out = Gtk.Label(label="")
        self._resumir_out.add_css_class("cuerpo")
        self._resumir_out.set_xalign(0)
        self._resumir_out.set_wrap(True)
        self._resumir_out.set_selectable(True)
        card.append(self._resumir_out)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.RESUMIR_TIT, "boton-principal", lambda: self._al_resumir(False)))
        acc.append(_boton(tx.CONFIRMAR_COSTO_BTN, "boton-vidrio", lambda: self._al_resumir(True)))
        acc.append(_boton(tx.BTN_COPIAR, "boton-vidrio", self._al_copiar_resumir))
        acc.append(_boton(tx.BTN_CERRAR, "boton-vidrio", self._cerrar_resumir))
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(560)))
        rev.set_child(ov)
        self._resumir_rev = rev
        self._resumir_texto = ""
        self._resumir_confirmar = False
        return rev

    def _abrir_resumir(self, origen="sel", lid=None, tipo="ejecutivo", pegado=""):
        self._resumir_abierto = True
        rev = getattr(self, "_resumir_rev", None)
        if rev is None:
            return
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        claves = [t[0] for t in resumen.TIPOS_TEXTO]
        tipo = resumen.clave_tipo_texto(tipo)
        try:
            self._resumir_combo.set_selected(max(0, claves.index(tipo)))
        except Exception:
            self._resumir_combo.set_selected(0)
        texto = pegado or self._texto_para_resumir(origen, lid=lid)
        buf = self._resumir_view.get_buffer()
        buf.set_text(texto or "")
        self._resumir_out.set_text("")
        costo = resumen.estimado_usd(texto or "")
        if costo > resumen.USD_AVISO_TEXTO - 1e-12:
            self._resumir_costo.set_text(
                tx.COSTO_RESUMIR.format(usd=formatear_usd(costo, 2))
            )
        else:
            self._resumir_costo.set_text(
                tx.COSTO_ESTIMADO.format(usd=formatear_usd(costo, 4))
            )
        if os.environ.get("FLOW_LEXA_MOSTRAR_RESUMIR") == "1" and texto:
            GLib.idle_add(lambda: self._al_resumir(True) or False)
        return False

    def _cerrar_resumir(self):
        self._resumir_abierto = False
        rev = getattr(self, "_resumir_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _texto_para_resumir(self, origen, lid=None):
        origen = origen or "sel"
        if origen == "llamada" and lid is not None:
            c = llamadas.obtener(lid)
            if not c:
                return ""
            from flow_lexa import transcribir as tr
            return tr.como_texto(c.get("transcripcion"))
        entradas = historial.leer()
        if origen == "hoy":
            dia = paths.hoy().isoformat()
            ped = [e for e in entradas if str(e.get("fecha") or "")[:10] == dia]
            return "\n\n".join(e.get("texto") or "" for e in ped)
        if origen == "sel":
            ids = self._hist_sel
            ped = [e for e in entradas if e.get("_i") in ids]
            return "\n\n".join(e.get("texto") or "" for e in ped)
        return ""

    def _al_resumir(self, confirmar):
        buf = self._resumir_view.get_buffer()
        start, end = buf.get_start_iter(), buf.get_end_iter()
        texto = buf.get_text(start, end, True) or ""
        claves = [t[0] for t in resumen.TIPOS_TEXTO]
        i = int(self._resumir_combo.get_selected() or 0)
        tipo = claves[i] if 0 <= i < len(claves) else "ejecutivo"
        self.aviso(tx.RESUMIENDO)

        def work():
            try:
                r = resumen.resumir_texto(
                    texto, tipo=tipo, confirmar_usd=True if confirmar else None,
                    umbral=resumen.USD_AVISO_TEXTO,
                )
            except Exception as e:
                r = {"ok": False, "aviso": str(e), "texto": ""}
            GLib.idle_add(self._fin_resumir, r)

        threading.Thread(target=work, daemon=True).start()

    def _fin_resumir(self, r):
        if r.get("pide_confirmar"):
            self._resumir_costo.set_text(r.get("aviso") or "")
            self.aviso(tx.CONFIRMA_COSTO)
            return False
        if not r.get("ok"):
            self._resumir_out.set_text(r.get("aviso") or tx.NO_PUDE_RESUMIR)
            self.aviso(r.get("aviso") or tx.NO_PUDE_RESUMIR)
            return False
        self._resumir_texto = r.get("texto") or ""
        self._resumir_out.set_text(self._resumir_texto)
        self.aviso(tx.RESUMEN_LISTO, check=True)
        return False

    def _al_copiar_resumir(self):
        t = getattr(self, "_resumir_texto", "") or ""
        if not t:
            buf = self._resumir_view.get_buffer()
            start, end = buf.get_start_iter(), buf.get_end_iter()
            t = buf.get_text(start, end, True) or ""
        self._copiar(t)

    def _armar_diario(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_diario())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(48))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        card.append(_lab(tx.DIARIO_TIT, "titulo-seccion"))
        card.append(_lab(tx.DIARIO_DET, "meta", wrap=True))
        self._diario_lab = Gtk.Label(label="")
        self._diario_lab.add_css_class("cuerpo")
        self._diario_lab.set_xalign(0)
        self._diario_lab.set_wrap(True)
        self._diario_lab.set_selectable(True)
        card.append(self._diario_lab)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.DIARIO_ESCRIBIR, "boton-principal", self._al_escribir_diario))
        acc.append(_boton(tx.BTN_CERRAR, "boton-vidrio", self._cerrar_diario))
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(560)))
        rev.set_child(ov)
        self._diario_rev = rev
        return rev

    def _abrir_diario(self):
        self._diario_abierto = True
        rev = getattr(self, "_diario_rev", None)
        if rev is None:
            return
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        self._al_escribir_diario()
        return False

    def _cerrar_diario(self):
        self._diario_abierto = False
        rev = getattr(self, "_diario_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _al_escribir_diario(self):
        self.aviso(tx.ESCRIBIENDO_DIARIO)

        def work():
            try:
                dest = diario.escribir()
                try:
                    txt = dest.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    txt = str(dest)
                err = None
            except Exception as e:
                dest, txt, err = None, "", str(e)
            GLib.idle_add(self._fin_diario, dest, txt, err)

        threading.Thread(target=work, daemon=True).start()

    def _fin_diario(self, dest, txt, err):
        if err:
            self.aviso(error_humano(err) if not isinstance(err, str) else err)
            return False
        lab = getattr(self, "_diario_lab", None)
        if lab is not None:
            mostrado = (txt or "").replace(diario.MARCA_INICIO, "").replace(diario.MARCA_FIN, "")
            lineas = [ln for ln in mostrado.splitlines()]
            lab.set_text("\n".join(lineas[:36]).strip())
        nombre = dest.name if dest is not None else "diario"
        self.aviso(tx.DIARIO_OK.format(nombre=nombre), check=True)
        return False

    def _abrir_buscar(self, q=""):
        self._buscar_abierto = True
        rev = getattr(self, "_buscar_rev", None)
        if rev is None:
            return
        animar = self._debe_animar()
        try:
            rev.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE if animar
                else Gtk.RevealerTransitionType.NONE
            )
            rev.set_transition_duration(TOAST_IN_MS if animar else 0)
        except Exception:
            pass
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        q = q if q is not None else ""
        if q:
            self._buscar_entry.set_text(q)
        self._buscar_entry.grab_focus()
        self._llenar_buscar()

    def _cerrar_buscar(self):
        if not self._buscar_abierto:
            return
        self._buscar_abierto = False
        rev = getattr(self, "_buscar_rev", None)
        if rev is None:
            return
        animar = self._debe_animar()
        try:
            rev.set_transition_duration(TOAST_OUT_MS if animar else 0)
        except Exception:
            pass
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _al_tecla_buscar(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self._cerrar_buscar()
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_ISO_Left_Tab):
            row = self._buscar_lista.get_row_at_index(0)
            if row is not None:
                self._buscar_lista.select_row(row)
                row.grab_focus()
            return True
        if keyval == Gdk.KEY_Up:
            return True
        return False

    def _al_tecla_lista_buscar(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self._cerrar_buscar()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._activar_primero_buscar()
            return True
        if keyval == Gdk.KEY_Up:
            row = self._buscar_lista.get_selected_row()
            if row is not None:
                i = row.get_index()
                if i <= 0:
                    self._buscar_entry.grab_focus()
                    return True
                prev = self._buscar_lista.get_row_at_index(i - 1)
                if prev is not None:
                    self._buscar_lista.select_row(prev)
                    prev.grab_focus()
            return True
        if keyval == Gdk.KEY_Down:
            row = self._buscar_lista.get_selected_row()
            i = 0 if row is None else row.get_index() + 1
            nxt = self._buscar_lista.get_row_at_index(i)
            if nxt is not None:
                self._buscar_lista.select_row(nxt)
                nxt.grab_focus()
            return True
        return False

    def _al_buscar_global(self, entry):
        self._buscar_q = entry.get_text() or ""
        if self._buscar_tid:
            GLib.source_remove(self._buscar_tid)
        self._buscar_tid = GLib.timeout_add(BUSCA_MS, self._flush_buscar)

    def _flush_buscar(self):
        self._buscar_tid = 0
        self._llenar_buscar()
        return False

    def _llenar_buscar(self):
        lista = getattr(self, "_buscar_lista", None)
        if lista is None:
            return
        hijo = lista.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            lista.remove(hijo)
            hijo = nxt
        q = (getattr(self, "_buscar_entry", None) and self._buscar_entry.get_text()) or self._buscar_q
        hits = buscar.buscar(q)
        vacio = getattr(self, "_buscar_vacio", None)
        if not hits:
            if vacio is not None:
                vacio.set_text(tx.BUSCAR_VACIO if not str(q).strip() else tx.BUSCAR_NADA)
                vacio.set_visible(True)
            return
        if vacio is not None:
            vacio.set_visible(False)
        for h in hits:
            row = Gtk.ListBoxRow()
            row.hit = h
            try:
                row.set_cursor_from_name("pointer")
            except Exception:
                pass
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.add_css_class("fila-buscar")
            tipo = {
                "llamada": tx.NOTAS_TIPO_LLAMADA, "dictado": tx.DICTADO,
                "snippet": tx.PESTANA_ATAJOS, "nota": tx.CEREBRO,
                "tarea": tx.TAREAS_EDITAR_TEXTO, "ir": tx.TIPO_IR, "accion": tx.TIPO_ACCION,
            }.get(h.get("tipo"), h.get("tipo") or "")
            box.append(_lab(tipo, "meta"))
            box.append(_lab(h.get("titulo") or "", "cuerpo", wrap=True, lineas=1))
            if h.get("sub"):
                box.append(_lab(h.get("sub") or "", "meta", wrap=True, lineas=1))
            row.set_child(box)
            lista.append(row)

    def _activar_primero_buscar(self):
        row = self._buscar_lista.get_selected_row() or self._buscar_lista.get_row_at_index(0)
        if row is None:
            return
        self._ir_hit(getattr(row, "hit", None))

    def _al_activar_buscar(self, _lista, row):
        if row is None:
            return
        self._ir_hit(getattr(row, "hit", None))

    def _ir_hit(self, hit):
        if not hit:
            return
        self._cerrar_buscar()
        tipo = hit.get("tipo")
        if tipo == "accion":
            self._ejecutar_accion_paleta(hit.get("accion"))
            return
        if tipo == "nota" or hit.get("pagina") == "cerebro":
            p = hit.get("path") or hit.get("id")
            if p and cerebro.abrir(p):
                self.aviso(tx.ABRI_NOTA, check=True)
            else:
                self.aviso(tx.NO_PUDE_ABRIR_NOTA)
            return
        pagina = hit.get("pagina") or "inicio"
        pestana = hit.get("pestana")
        if (pagina in ("grabaciones", "llamadas", "notas")
                and hit.get("id") is not None and tipo == "llamada"):
            self._llamada_sel = hit["id"]
            self._grab_filtro = "todas"
        if tipo == "dictado" and hit.get("titulo"):
            self._hist_q = (hit.get("titulo") or "")[:40]
            pestana = pestana or "historial"
        if tipo == "tarea" and hit.get("id"):
            self._tareas_sel = hit["id"]
            pestana = pestana or "tareas"
        self.mostrar(pagina, pestana=pestana)
        if (nav.seccion_de(pagina) == "grabaciones"
                and getattr(self, "_lista_llamadas", None) is not None):
            self._llenar_lista_llamadas()
            self._llenar_detalle_llamada()
        if (pagina in ("historial", "dictado") or pestana == "historial") and getattr(self, "_hist_card", None) is not None:
            self._llenar_hist()

    def _ejecutar_accion_paleta(self, accion):
        if accion == "nueva_tarea":
            self.mostrar("agenda", pestana="tareas")
            alta = getattr(self, "_tareas_alta", None)
            if alta is not None:
                alta.grab_focus()
            return
        if accion == "grabar":
            self.mostrar("grabaciones")
            self._al_grabar()
            return
        if accion == "detener":
            self.mostrar("grabaciones")
            if getattr(self, "_grabando", False):
                self._al_grabar()
            return
        if accion == "captura":
            self._abrir_nota()
            return
        if accion:
            self.mostrar(accion)

    def _widget_aviso(self, texto, check, deshacer, aid, acciones=None):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.add_css_class("aviso-deshacer")
        if check:
            chk = check_exito(Gtk, px(22))
            chk.set_progreso(1.0 if not self._debe_animar() else 0.0)
            box.append(chk)
            if self._debe_animar():
                self._animar(chk, 0, 1, CHECK_MS, chk.set_progreso)
        lab_txt = Gtk.Label(label=texto, xalign=0, wrap=True)
        lab_txt.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lab_txt.set_max_width_chars(46)
        lab_txt.set_hexpand(True)
        lab_txt.add_css_class("aviso-deshacer-txt")
        box.append(lab_txt)
        if deshacer:
            box.append(_boton(tx.BTN_DESHACER, "boton-vidrio", self._deshacer))
        for nom, fn in (acciones or ()):
            box.append(_boton(nom, "boton-vidrio", fn))
        return box

    def _empujar_aviso(self, texto, check=False, deshacer=False, dura=None, acciones=None):
        if deshacer:
            dura = papelera.UNDO_MS
        elif dura is None:
            dura = TOAST_HOLD_MS
        ahora = int(GLib.get_monotonic_time() / 1000)
        aid = self._pila_logica.empujar(
            texto, ahora_ms=ahora, dura_ms=dura,
            con_deshacer=deshacer, check=check,
        )
        animar = self._debe_animar()
        rev = Gtk.Revealer()
        try:
            tipo = (Gtk.RevealerTransitionType.FADE_SLIDE_UP
                    if animar else Gtk.RevealerTransitionType.NONE)
        except AttributeError:
            tipo = (Gtk.RevealerTransitionType.SLIDE_UP
                    if animar else Gtk.RevealerTransitionType.NONE)
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS if animar else 0)
        rev.set_child(self._widget_aviso(texto, check, deshacer, aid, acciones=acciones))
        rev.set_reveal_child(False)
        self._pila_box.append(rev)
        self._aviso_widgets[aid] = rev
        GLib.idle_add(lambda r=rev: r.set_reveal_child(True) or False)
        GLib.timeout_add(int(dura), lambda i=aid: self._cerrar_aviso(i) or False)
        while len(self._aviso_widgets) > motion.MAX_AVISOS:
            viejo = next(iter(self._aviso_widgets))
            self._cerrar_aviso(viejo)
        return aid

    def _cerrar_aviso(self, aid):
        rev = self._aviso_widgets.pop(aid, None)
        ahora = int(GLib.get_monotonic_time() / 1000)
        self._pila_logica.quitar(aid, ahora)
        if rev is None:
            return False
        animar = self._debe_animar()
        if animar:
            try:
                rev.set_transition_duration(TOAST_OUT_MS)
            except Exception:
                pass
            rev.set_reveal_child(False)
            GLib.timeout_add(TOAST_OUT_MS + 20, lambda r=rev: self._sacar_aviso(r) or False)
        else:
            self._sacar_aviso(rev)
        return False

    def _sacar_aviso(self, rev):
        try:
            parent = rev.get_parent()
            if parent is not None:
                parent.remove(rev)
        except Exception:
            pass
        return False

    def _mostrar_deshacer(self):
        self._empujar_aviso(tx.BORRADO_PUNTO, deshacer=True)
        if self._deshacer_tid:
            GLib.source_remove(self._deshacer_tid)
        self._deshacer_tid = GLib.timeout_add(papelera.UNDO_MS, self._ocultar_deshacer)

    def _ocultar_deshacer(self):
        self._deshacer_tid = 0
        for x in list(self._pila_logica.items):
            if x.get("con_deshacer"):
                self._cerrar_aviso(x["id"])
        return False

    def _tras_borrar(self, pid):
        if not pid:
            self.aviso(tx.NO_PUDE_BORRAR)
            return
        self._undo_ids.append(int(pid))
        self._mostrar_deshacer()
        self._recargar()

    def _deshacer(self):
        p = getattr(self, "_nota_undo_path", None)
        if p:
            self._nota_undo_path = None
            try:
                pid_n = papelera.tirar_nota(p)
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self._ocultar_deshacer()
            if pid_n:
                self._undo_ids.append(int(pid_n))
                self._mostrar_deshacer()
                self.aviso(tx.NOTA_PAPELERA, check=True)
                if self._pagina == "inicio":
                    self._recargar()
            else:
                self.aviso(tx.NO_DESHACER_NOTA)
            return
        pid = None
        if self._undo_ids:
            pid = self._undo_ids.pop()
        else:
            ult = papelera.ultimo()
            if ult:
                pid = ult["id"]
        if not pid:
            return
        try:
            # Un borrado en lote se deshace entero.
            ok = all([papelera.restaurar(x) for x in pid]) if isinstance(pid, list) else papelera.restaurar(pid)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._ocultar_deshacer()
        if ok:
            self.aviso(tx.RESTAURADO, check=True)
            self._recargar()
        else:
            self.aviso(tx.NO_DESHACER)

    def _arranque_en_hilo(self):
        """Gasto, exportación y purga de papelera: disco, fuera del hilo de GTK."""
        def trabajo():
            for fn in (gasto.snapshot_diario,):
                try:
                    fn()
                except Exception:
                    pass
            try:
                from flow_lexa.export_dictado import exportar_si_puede
                exportar_si_puede()
            except Exception:
                pass
            try:
                n = papelera.purgar()
            except Exception:
                n = 0
            if n:
                GLib.idle_add(lambda: self._recargar() or False)
        threading.Thread(target=trabajo, daemon=True).start()

    def _tick_purga(self):
        try:
            n = papelera.purgar()
        except Exception:
            n = 0
        if n:
            self._recargar()
        return True

    def _al_abrir_agenda(self):
        def trabajo():
            try:
                agenda.refrescar_url(forzar=True)
            except Exception:
                pass
            try:
                if gcal.logueado():
                    gcal.sincronizar(forzar=True)
            except Exception:
                pass
            GLib.idle_add(self._tras_agenda)
        threading.Thread(target=trabajo, daemon=True).start()
        try:
            perd = recordatorios.perdidos()
        except Exception:
            perd = []
        n = len(perd)
        frase = recordatorios.frase_perdidos(n)
        if frase:
            self.aviso(frase)
        return False

    def _tras_agenda(self):
        if self._pagina in ("inicio", "agenda"):
            self._recargar()
        return False

    def _tick_agenda(self):
        def trabajo():
            try:
                agenda.refrescar_url(forzar=True)
            except Exception:
                pass
            try:
                if gcal.logueado():
                    gcal.sincronizar(forzar=False)
            except Exception:
                pass
            GLib.idle_add(self._tras_agenda)
        threading.Thread(target=trabajo, daemon=True).start()
        return True

    def _tick_recordatorios(self):
        def trabajo():
            try:
                recordatorios.tick()
            except Exception:
                pass
        threading.Thread(target=trabajo, daemon=True).start()
        return True

    def _armar_lado(self):
        lado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        lado.add_css_class("lado")
        lado.set_size_request(px(248), -1)
        lado.set_hexpand(False)
        try:
            lado.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass

        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        cabeza.set_margin_start(px(10))
        cabeza.set_margin_end(px(8))
        cabeza.set_margin_top(px(4))
        cabeza.set_margin_bottom(px(18))
        cabeza.append(esfera(Gtk, px(28)))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        col.set_valign(Gtk.Align.CENTER)
        col.append(_lab(tx.APP, "marca"))
        cabeza.append(col)
        lado.append(cabeza)

        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.set_hexpand(True)
        col.set_vexpand(True)

        self._lista = Gtk.ListBox()
        self._lista.add_css_class("barra-lado")
        self._lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        for clave, titulo, icono in PAGINAS_NAV:
            self._lista.append(_fila_nav(clave, titulo, icono))
        self._lista.connect("row-selected", self._al_lado)
        self._lista.connect("row-activated", lambda *_a: self._alternar_lado(False))
        col.append(self._lista)

        hueco = Gtk.Box()
        hueco.set_vexpand(True)
        col.append(hueco)

        col.append(self._bloque_uso_gasto_nav())

        self._lista_pie = Gtk.ListBox()
        self._lista_pie.add_css_class("barra-lado")
        self._lista_pie.set_selection_mode(Gtk.SelectionMode.SINGLE)
        for clave, titulo, icono in PAGINAS_PIE:
            self._lista_pie.append(_fila_nav(clave, titulo, icono))
        self._lista_pie.connect("row-selected", self._al_lado)
        self._lista_pie.connect("row-activated", lambda *_a: self._alternar_lado(False))
        col.append(self._lista_pie)

        fondo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        self._indicador = Gtk.Box()
        self._indicador.add_css_class("indicador-nav")
        self._indicador.set_halign(Gtk.Align.FILL)
        self._indicador.set_valign(Gtk.Align.START)
        self._indicador.set_hexpand(True)
        try:
            self._indicador.set_can_target(False)
        except AttributeError:
            pass
        fondo.append(self._indicador)
        overlay.set_child(fondo)
        try:
            col.set_can_target(True)
        except AttributeError:
            pass
        overlay.add_overlay(col)
        self._nav_overlay = overlay
        lado.append(overlay)
        return lado

    def _bloque_uso_gasto_nav(self):
        """Fila compacta con el gasto del mes; al hacer clic abre el detalle completo."""
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.add_css_class("uso-gasto-fila")
        fila.set_hexpand(True)
        tit = _lab(tx.USO_GASTO_NAV, "meta")
        tit.set_hexpand(True)
        tit.set_halign(Gtk.Align.START)
        val = _lab("—", "uso-gasto-val")
        fila.append(tit)
        fila.append(val)
        fila.set_tooltip_text(tx.VER_DETALLE_GASTO)
        try:
            fila.set_cursor_from_name("pointer")
        except Exception:
            pass
        click = Gtk.GestureClick()
        click.set_button(1)
        click.connect("pressed", lambda *_: self._abrir_detalle_gasto())
        fila.add_controller(click)

        def refrescar():
            if fila.get_root() is None and getattr(fila, "_visto", False):
                return False
            fila._visto = fila.get_root() is not None or getattr(fila, "_visto", False)
            try:
                usd = float(gasto.leer_gasto_mes().get("usd_mes") or 0)
            except Exception:
                usd = 0.0
            val.set_text(f"{formatear_usd(usd, 2 if abs(usd) < 0.01 else 4)} USD")
            return True

        refrescar()
        GLib.timeout_add_seconds(60, refrescar)
        return fila

    def _abrir_detalle_gasto(self):
        """Abre el detalle de uso/gasto como overlay de vidrio."""
        rev = getattr(self, "_gasto_rev", None)
        if rev is None:
            try:
                self.aviso(tx.USO_GASTO_TIT)
            except Exception:
                pass
            return
        box = getattr(self, "_gasto_box", None)
        if box is not None:
            self._vaciar(box)
            try:
                box.append(self._ajustes_uso())
            except Exception as err:
                box.append(_lab(error_humano(err), "alerta", wrap=True))
        animar = self._debe_animar()
        try:
            rev.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE if animar
                else Gtk.RevealerTransitionType.NONE
            )
        except Exception:
            pass
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)

    def _cerrar_gasto(self):
        rev = getattr(self, "_gasto_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _armar_gasto(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_gasto())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.FILL)
        card.set_margin_top(px(48))
        card.set_margin_bottom(px(48))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tit = _lab(tx.USO_GASTO_TIT, "titulo-seccion")
        tit.set_hexpand(True)
        cab.append(tit)
        cab.append(_boton(tx.BTN_CERRAR, "boton-ghost", self._cerrar_gasto))
        card.append(cab)
        card.append(_lab(tx.USO_GASTO_SUB, "meta", wrap=True))
        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        cuerpo.set_hexpand(True)
        self._gasto_box = cuerpo
        # El detalle es más alto que la pantalla: scroll interno con la rueda.
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.set_child(cuerpo)
        card.append(scroll)
        ov.add_overlay(self._clamp_dialogo(card, px(520)))
        rev.set_child(ov)
        self._gasto_rev = rev
        return rev

    def _al_lado(self, lista, row):
        if row is None:
            return
        otra = self._lista_pie if lista is self._lista else self._lista
        if otra.get_selected_row() is not None:
            otra.unselect_all()
        if row.clave == self._pagina and self._stack.get_visible_child_name() == row.clave:
            # mostrar() ya navegó: no repetir _ir (doble trabajo al cambiar de página)
            return
        self._ir(row.clave)

    def _ir(self, clave, pestana=None):
        if self._lado_abierto:
            foco = self.get_focus()
            if foco is None or not foco.is_ancestor(self._lado):
                self._alternar_lado(False)
        seccion, pest = nav.resolver(clave)
        if pestana:
            pest = pestana
        if pest:
            self._pestana[seccion] = pest
        elif seccion in nav.PESTANAS and seccion not in self._pestana:
            self._pestana[seccion] = nav.PESTANAS[seccion][0][0]
        prev = self._pagina
        self._pagina = seccion
        if seccion != prev:
            self._tareas_modo_sel = False
            self._tareas_elegidas = set()
        if self._stack.get_child_by_name(seccion) is None:
            return
        self._asegurar_pagina(seccion)
        rapido = getattr(self, "_nav_teclado", False)
        kind, dur = transicion_stack(prev, seccion,
                                     reducir=rapido or not self._debe_animar())
        if kind == "slide-left":
            self._stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
        elif kind == "slide-right":
            self._stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
        elif kind == "crossfade":
            self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        else:
            self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_transition_duration(int(dur))
        self._stack.set_visible_child_name(seccion)
        self._aplicar_pestana(seccion)
        if prev != seccion and not rapido:
            pag = self._stack.get_child_by_name(seccion)
            self._repetir_entrada(getattr(pag, "_raiz", None))
            if seccion == "inicio" and self._inicio_animado:
                GLib.idle_add(lambda: self._lanzar_anims_inicio(True) and False)
        tit_clave = pest or seccion
        try:
            self.set_title(tx.titulo_ventana(tit_clave if tit_clave in tx.TITULO_PAGINA else seccion))
        except Exception:
            pass
        GLib.idle_add(lambda a=not rapido: self._mover_indicador(animar=a) or False)

    def _aplicar_pestana(self, seccion):
        st = self._stacks_pestana.get(seccion)
        if st is None:
            return
        pest = self._pestana.get(seccion)
        if seccion == "ajustes" and pest in ("notas", "grabaciones"):
            pest = "dictado"
            self._pestana[seccion] = pest
        if seccion == "ajustes" and pest == "atajos":
            pest = "lexa_voz"
            self._pestana[seccion] = pest
        if not pest:
            return
        if st.get_child_by_name(pest) is not None:
            cambio = st.get_visible_child_name() != pest
            st.set_visible_child_name(pest)
            if cambio and self.get_mapped():
                hijo = st.get_visible_child()
                self._repetir_entrada(getattr(hijo, "_raiz", hijo)
                                      if isinstance(getattr(hijo, "_raiz", hijo), Gtk.Box) else None)
        chips = getattr(self, f"_chips_{seccion}", None)
        if chips:
            for clave, btn in chips:
                if clave == pest:
                    btn.add_css_class("activo")
                else:
                    btn.remove_css_class("activo")
        if seccion == "agenda" and getattr(self, "_acc_cal", None) is not None:
            self._acc_cal.set_visible(pest == "calendario")
        if seccion == "ajustes":
            lista = getattr(self, "_ajustes_lista", None)
            if lista is not None:
                child = lista.get_first_child()
                while child is not None:
                    if getattr(child, "clave", None) == pest:
                        lista.select_row(child)
                        break
                    child = child.get_next_sibling()

    def _mover_indicador(self, animar=True):
        ind = getattr(self, "_indicador", None)
        overlay = getattr(self, "_nav_overlay", None)
        if ind is None or overlay is None:
            return False
        row = self._lista.get_selected_row() or self._lista_pie.get_selected_row()
        if row is None:
            return False
        try:
            ok, rect = row.compute_bounds(overlay)
        except Exception:
            return False
        if not ok or rect is None:
            return False
        y = float(rect.get_y())
        h = float(rect.get_height())
        if h <= 1:
            return False
        ind.set_size_request(-1, int(round(h)))
        y0 = float(ind.get_margin_top() or 0)
        if (not animar) or (not self._ind_listo) or (not self._debe_animar()):
            ind.set_margin_top(int(round(y)))
            self._ind_listo = True
            return False
        self._ind_listo = True
        self._animar(ind, y0, y, INDICADOR_MS,
                     lambda v: ind.set_margin_top(int(round(v))),
                     easing=Adw.Easing.EASE_OUT_CUBIC)
        return False

    def mostrar(self, clave, pestana=None, filtro=None):
        """Cambia de sección (y pestaña). Acepta claves viejas (tareas, historial…).

        llamadas/notas → Grabaciones con el filtro que corresponda.
        """
        f = filtro if filtro is not None else nav.filtro_grabaciones(clave)
        if f:
            self._grab_filtro = f
        seccion, pest = nav.resolver(clave)
        if pestana:
            pest = pestana
        if seccion == "ajustes" and pest == "notas":
            pest = "grabaciones"
        self._ir(clave if not pestana else seccion, pestana=pest)
        if seccion == "grabaciones" and f:
            self._sync_filtro_grab_ui()
        for lista in (self._lista, self._lista_pie):
            i = 0
            while True:
                row = lista.get_row_at_index(i)
                if row is None:
                    break
                if getattr(row, "clave", None) == seccion:
                    lista.select_row(row)
                    row.grab_focus()
                    GLib.idle_add(lambda: self._mover_indicador() or False)
                    return
                i += 1

    def _construir_pagina(self, clave):
        return {
            "inicio": self._pag_inicio, "lexa": self._pag_lexa,
            "agenda": self._pag_agenda, "grabaciones": self._pag_grabaciones,
            "dictado": self._pag_dictado, "ajustes": self._pag_ajustes,
        }[clave]()

    def _asegurar_pagina(self, clave):
        """Construye una página pendiente (perezosa) justo antes de mostrarla."""
        pend = getattr(self, "_paginas_pend", None)
        if not pend or clave not in pend:
            return
        pend.discard(clave)
        vieja = self._stack.get_child_by_name(clave)
        if vieja is not None:
            self._stack.remove(vieja)
        with perf.medir(f"primera visita: {clave}", "NAV"):
            nueva = self._construir_pagina(clave)
        self._stack.add_named(nueva, clave)

    def _recargar(self):
        foco = self.get_focus()
        en_contenido = foco is not None and foco.is_ancestor(self._stack)
        self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_transition_duration(0)
        visible = self._pagina
        pest = dict(self._pestana)
        self._stacks_pestana = {}
        # Reconstruir manda el scroll arriba: se guarda para restaurarlo después.
        scroll_val = 0.0
        try:
            sw_vis = self._scroll_de(self._stack.get_child_by_name(visible))
            if sw_vis is not None:
                scroll_val = sw_vis.get_vadjustment().get_value()
        except Exception:
            scroll_val = 0.0
        for clave, _t in PAGINAS:
            vieja = self._stack.get_child_by_name(clave)
            if vieja is not None:
                self._stack.remove(vieja)
        # Solo se construye la página a la vista; el resto, al navegar a ella (_asegurar_pagina).
        self._paginas_pend = set()
        for clave, _t in PAGINAS:
            if clave == visible:
                self._stack.add_named(self._construir_pagina(clave), clave)
            else:
                self._stack.add_named(Gtk.Box(), clave)
                self._paginas_pend.add(clave)
        self._pestana.update(pest)
        self.mostrar(visible)
        if en_contenido:
            self._foco_a_contenido()
        if scroll_val > 0:
            def _restaurar(v=scroll_val, pag=visible):
                try:
                    sw = self._scroll_de(self._stack.get_child_by_name(pag))
                    if sw is not None:
                        adj = sw.get_vadjustment()
                        adj.set_value(min(v, max(0.0, adj.get_upper() - adj.get_page_size())))
                except Exception:
                    pass
                return False
            GLib.idle_add(_restaurar)
            GLib.timeout_add(120, _restaurar)

    @staticmethod
    def _scroll_de(w):
        """El ScrolledWindow de una página (ella misma o el primero que contiene)."""
        if w is None:
            return None
        if isinstance(w, Gtk.ScrolledWindow):
            return w
        hijo = w.get_first_child()
        while hijo is not None:
            r = Ventana._scroll_de(hijo)
            if r is not None:
                return r
            hijo = hijo.get_next_sibling()
        return None

    def _scroll(self, hijo):
        sw = Gtk.ScrolledWindow()
        sw.add_css_class("pagina")
        # AUTOMATIC también a lo ancho: si la ventana queda más angosta que la página (Sway en mosaico, pantallas
        # chicas) se desplaza en vez de cortarse a la derecha (y con ella el botón «Actualizar» del aviso).
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        try:
            sw.set_propagate_natural_width(False)
        except AttributeError:
            pass
        hijo.set_hexpand(True)
        hijo.set_halign(Gtk.Align.FILL)
        hijo.set_size_request(0, -1)
        clamp = Adw.Clamp()
        clamp.add_css_class("contenido-lexa")
        # PX: sin esto Adw 1.4+ usa SP y CONTENIDO_MAX no limita en pantallas anchas.
        try:
            clamp.set_unit(Adw.LengthUnit.PX)
        except (AttributeError, TypeError):
            pass
        clamp.set_maximum_size(CONTENIDO_MAX)
        clamp.set_tightening_threshold(CONTENIDO_MAX)
        clamp.set_hexpand(True)
        clamp.set_halign(Gtk.Align.FILL)
        clamp.set_size_request(0, -1)
        clamp.set_child(hijo)
        sw.set_child(clamp)
        sw.set_vexpand(True)
        sw.set_hexpand(True)
        sw._raiz = hijo
        return sw

    def _repetir_entrada(self, caja):
        """Reinicia la entrada escalonada de los hijos de `caja` (sube y aparece).

        Alterna entra-bloque / entra-bloque-b (mismo movimiento, otro nombre de
        animación): GTK reinicia al cambiar de nombre y no hay parpadeo.
        """
        if caja is None or not self._debe_animar():
            return
        hijo, i = caja.get_first_child(), 0
        while hijo is not None:
            if hijo.get_visible():
                b = bool(getattr(hijo, "_entra_b", False))
                hijo.remove_css_class("entra-bloque-b" if b else "entra-bloque")
                hijo._entra_b = not b
                hijo.add_css_class("entra-bloque-b" if not b else "entra-bloque")
                for k in range(1, 7):
                    hijo.remove_css_class(f"entra-d{k}")
                hijo.add_css_class(f"entra-d{min(i, 6)}")
                i += 1
            hijo = hijo.get_next_sibling()

    def _cabecera_pagina(self, clave, sub=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_hexpand(True)
        box.set_size_request(0, -1)
        box.append(_lab(tx.TITULO_PAGINA.get(clave) or clave, "titulo-pagina"))
        if (sub or "").strip():
            box.append(_lab(sub.strip(), "sub-pagina", wrap=True))
        return box

    def _switcher_vidrio(self, seccion, pestanas):
        """Chips de vidrio para pestañas internas (Agenda / Dictado)."""
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila.add_css_class("switcher-vidrio")
        chips = []
        activa = self._pestana.get(seccion) or (pestanas[0][0] if pestanas else None)
        self._pestana[seccion] = activa

        def ir(clave):
            self._pestana[seccion] = clave
            self._aplicar_pestana(seccion)
            try:
                self.set_title(tx.titulo_ventana(clave))
            except Exception:
                pass

        for clave, titulo in pestanas:
            b = Gtk.Button(label=titulo)
            b.add_css_class("chip")
            if clave == activa:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: ir(c))
            _marcar_accion(b, lambda c=clave: ir(c))
            fila.append(b)
            chips.append((clave, b))
        setattr(self, f"_chips_{seccion}", chips)
        return fila

    def _pagina_con_pestanas(self, seccion, sub, builders, franja=None):
        """builders: [(clave, titulo_ui, callable→widget), …]."""
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        root.add_css_class("pagina")
        root.append(self._cabecera_pagina(seccion, sub))
        if franja is not None:
            root.append(franja)
        pestanas = [(c, t) for c, t, _b in builders]
        stack = Gtk.Stack()
        stack.set_hexpand(True)
        stack.set_vexpand(True)
        # Solo la página visible manda el ancho: una página ancha no recorta las demás.
        stack.set_hhomogeneous(False)
        stack.set_vhomogeneous(False)
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_duration(140 if self._debe_animar() else 0)
        self._acc_cal = None
        for clave, _t, builder in builders:
            w = builder()
            stack.add_named(w, clave)
        sw = self._switcher_vidrio(seccion, pestanas)
        acc_w = self._acc_cal if seccion == "agenda" else None
        if acc_w is not None:
            # Dos filas: pestañas arriba, acciones abajo (cada una acomoda sola).
            fila_sw = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            sw.set_hexpand(True)
            sw.set_halign(Gtk.Align.START)
            fila_sw.append(sw)
            acc_w.set_halign(Gtk.Align.START)
            acc_w.set_hexpand(True)
            fila_sw.append(acc_w)
            root.append(fila_sw)
        else:
            root.append(sw)
        self._stacks_pestana[seccion] = stack
        root.append(stack)
        self._aplicar_pestana(seccion)
        return root

    def _pag_agenda(self):
        if "agenda" not in self._pestana:
            self._pestana["agenda"] = "calendario"
        pag = self._pagina_con_pestanas(
            "agenda",
            tx.AGENDA_SUB,
            (
                ("calendario", tx.AJUSTES_CAT_CAL, lambda: self._pag_calendario(embebido=True)),
                ("tareas", tx.HOY_TAREAS, lambda: self._pag_tareas(embebido=True)),
            ),
            franja=self._franja_agenda(),
        )
        if not getattr(self, "_agenda_animada", False) and self._debe_animar():
            self._agenda_animada = True
            self._entrada_bloques(pag)
        return self._scroll(pag)

    def _franja_agenda(self):
        """Hoy de un vistazo: eventos del día a la izquierda, tres métricas a la derecha."""
        try:
            evs = sorted(agenda.eventos_hoy(), key=lambda e: e["start"])
        except Exception:
            evs = []
        try:
            pend = tareas.pendientes_hoy(n=200)
            hechas = tareas.hechas_hoy()
        except Exception:
            pend, hechas = [], 0
        ahora = datetime.datetime.now().astimezone()
        venc = len(tareas.vencidas_de(pend))
        total = len(pend) + hechas
        reducir = lambda: not self._debe_animar()
        hoy_d = ahora.date()
        sem = [0] * 7
        try:
            d0 = datetime.datetime.combine(hoy_d, datetime.time(), tzinfo=ahora.tzinfo)
            for e in agenda.eventos(desde=d0, hasta=d0 + datetime.timedelta(days=7), ahora=ahora):
                k = (e["start"].date() - hoy_d).days
                if 0 <= k < 7:
                    sem[k] += 1
        except Exception:
            sem = [0] * 7

        izq = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        izq.set_hexpand(True)
        izq.set_valign(Gtk.Align.CENTER)
        izq.set_margin_end(px(24))
        izq.add_css_class("hoy-lista")
        izq.append(_lab(tx.FILTRO_HOY, "etiqueta"))
        proximo_visto = False
        if not evs:
            izq.append(_lab(tx.HOY_NADA_AGENDADO, "vacio"))
        for e in evs[:4]:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fila.add_css_class("hoy-fila")
            fin = e.get("end")
            paso = bool(fin and fin <= ahora)
            if paso:
                fila.add_css_class("pasado")
            st = e.get("start")
            h = tx.CAL_TODO_EL_DIA if e.get("todo_el_dia") else formatear_hora(
                st.isoformat() if hasattr(st, "isoformat") else str(st or ""))
            hl = _lab(h, "meta")
            hl.add_css_class("hoy-hora")
            hl.set_size_request(px(64), -1)
            hl.set_ellipsize(Pango.EllipsizeMode.END)
            hl.set_max_width_chars(12)
            hl.set_halign(Gtk.Align.START)
            fila.append(hl)
            tl = _lab(hoy.sin_emoji(e.get("titulo")) or tx.EVENTO, "cuerpo", wrap=True, lineas=1)
            tl.set_hexpand(True)
            fila.append(tl)
            if not paso:
                cuando = agenda.en_cuanto(st, ahora, fin)
                bd = _lab(cuando, "meta")
                if not proximo_visto:
                    bd.add_css_class("hoy-badge")
                    proximo_visto = True
                fila.append(bd)
            else:
                fila.append(_lab(tx.PASO, "meta"))
            izq.append(fila)
        if len(evs) > 4:
            izq.append(_lab(tx.MAS_N.format(n=len(evs) - 4), "meta"))

        tiles = []
        for tit_s, num, sub in (
            (tx.KPI_TAREAS_HOY, len(pend), tx.VENCIDAS_N.format(n=venc) if venc else tx.AL_DIA),
            (tx.KPI_HECHAS_HOY, hechas, tx.DE_TOTAL_DIA.format(total=total) if total else tx.SIN_TAREAS_AUN),
            (tx.PROXIMOS_7, sum(sem), tx.POR_DIA),
        ):
            t_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            t_box.add_css_class("stat-lexa")
            t_box.set_valign(Gtk.Align.CENTER)
            t_box.append(_lab(tit_s, "etiqueta"))
            lab_n = _lab(str(num), "numero")
            t_box.append(lab_n)
            meta_s = _lab(sub, "meta", wrap=True, lineas=1)
            if tit_s == tx.KPI_TAREAS_HOY and venc:
                meta_s.add_css_class("delta-baja")
            t_box.append(meta_s)
            if tit_s == tx.KPI_HECHAS_HOY and total:
                barra = barra_pedido(
                    Gtk, hechas / total, retraso_ms=200, reducir_fn=reducir,
                    color=_dib._verde if hechas == total else _dib._acento)
                barra.set_margin_top(px(6))
                t_box.append(barra)
            if tit_s == tx.PROXIMOS_7 and sum(sem) > 1:
                mini = minigrafico(Gtk, sem, alto=px(28), reducir_fn=reducir)
                t_box.append(mini)
            if num:
                self._contar_al_mapear(lab_n, num, "")
            tiles.append(t_box)
        stats = _flujo(tiles, 3, 0)
        heroe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        heroe.add_css_class("heroe-lexa")
        heroe.set_hexpand(True)
        heroe.append(self._par(izq, stats, umbral=1180, homogeneo=False, sep=8))
        izq.set_valign(Gtk.Align.CENTER)
        return heroe

    def _pag_dictado(self):
        if "dictado" not in self._pestana:
            self._pestana["dictado"] = "historial"
        pag = self._pagina_con_pestanas(
            "dictado",
            tx.DICTADO_SUB,
            (
                ("historial", tx.TITULO_PAGINA["historial"],
                 lambda: self._pag_historial(embebido=True)),
                ("diccionario", tx.TITULO_PAGINA["diccionario"],
                 lambda: self._pag_diccionario(embebido=True)),
                ("snippets", tx.TITULO_PAGINA["snippets"],
                 lambda: self._pag_snippets(embebido=True)),
                ("estilos", tx.TITULO_PAGINA["estilos"],
                 lambda: self._pag_estilos(embebido=True)),
            ),
        )
        return self._scroll(pag)
    def _scroll_al_fondo(self, w):
        try:
            if isinstance(w, Gtk.ScrolledWindow):
                adj = w.get_vadjustment()
                if adj is not None:
                    lo = max(0.0, float(adj.get_upper() or 0) - float(adj.get_page_size() or 0))
                    adj.set_value(lo)
        except Exception:
            pass
        hijo = None
        try:
            hijo = w.get_first_child()
        except Exception:
            hijo = None
        while hijo is not None:
            self._scroll_al_fondo(hijo)
            try:
                hijo = hijo.get_next_sibling()
            except Exception:
                break

    def _scroll_al_tope(self, w):
        try:
            if isinstance(w, Gtk.ScrolledWindow):
                adj = w.get_vadjustment()
                if adj is not None:
                    adj.set_value(0)
        except Exception:
            pass
        hijo = None
        try:
            hijo = w.get_first_child()
        except Exception:
            hijo = None
        while hijo is not None:
            self._scroll_al_tope(hijo)
            try:
                hijo = hijo.get_next_sibling()
            except Exception:
                break

    def _capturar_uno(self, dest, nombre):
        we = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        he = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if we.isdigit() and not getattr(self, "_cap_sized", False):
            self._cap_sized = True
            w = int(we)
            h = int(he) if he.isdigit() else 980
            try:
                self.set_default_size(w, h)
                self.set_size_request(w, h)
                self.allocate(w, h, -1, None)
            except Exception:
                pass
            GLib.timeout_add(280, lambda: self._capturar_uno(dest, nombre) or False)
            return False
        if not getattr(self, "_cap_tope", False):
            self._cap_tope = True
            try:
                self.set_focus(None)
            except Exception:
                pass
            if os.environ.get("FLOW_LEXA_TAREAS_DETALLE") == "1":
                self._scroll_al_fondo(self)
            else:
                self._scroll_al_tope(self)
            GLib.timeout_add(160, lambda: self._capturar_uno(dest, nombre) or False)
            return False
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / nombre
        try:
            self.set_focus(None)
            if os.environ.get("FLOW_LEXA_TAREAS_DETALLE") == "1":
                self._scroll_al_fondo(self)
            else:
                self._scroll_al_tope(self)
        except Exception:
            pass
        self._shot_ventana(path, usar_grim=False)
        if not path.is_file() or path.stat().st_size < 800:
            self._shot_ventana(path, usar_grim=True)
        try:
            self.close()
        except Exception:
            pass
        app = self.get_application()
        if app is not None:
            GLib.idle_add(app.quit)
        return False

    def _bin_flow(self):
        return Path(__file__).resolve().parent.parent / "bin" / "flow-lexa"

    def _texto_btn_grabar(self, grabando=None):
        if grabando is None:
            grabando = bool(self._grabando)
        if grabando:
            return tx.BTN_DETENER
        return tx.BTN_GRABAR

    def _boton_grabar(self):
        b = Gtk.Button()
        b.add_css_class("boton-principal")
        b.add_css_class("boton-grabar")
        b.set_halign(Gtk.Align.END)
        b.set_valign(Gtk.Align.CENTER)
        b.set_hexpand(False)
        b.set_tooltip_text(tx.TIP_GRABAR)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.set_halign(Gtk.Align.CENTER)
        fila.set_valign(Gtk.Align.CENTER)
        fila.set_hexpand(False)
        punto = Gtk.Box()
        punto.add_css_class("punto-rojo")
        if self._grabando:
            punto.add_css_class("pulso")
        punto.set_halign(Gtk.Align.CENTER)
        punto.set_valign(Gtk.Align.CENTER)
        fila.append(punto)
        self._punto_grabar = punto
        lab = Gtk.Label(label=self._texto_btn_grabar())
        lab.set_valign(Gtk.Align.CENTER)
        lab.set_xalign(0.5)
        fila.append(lab)
        b.set_child(fila)
        b.connect("clicked", lambda *_: self._al_grabar())
        _marcar_accion(b, self._al_grabar)
        try:
            b.set_cursor_from_name("pointer")
        except Exception:
            pass
        self._lab_grabar = lab
        return b

    def _shot_ventana(self, path, usar_grim=False):
        import json
        import subprocess
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        w, h = int(self.get_width() or 0), int(self.get_height() or 0)
        if w < 40 or h < 40:
            w, h = 1200, 800
        we = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        he = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if we.isdigit():
            w = int(we)
        if he.isdigit():
            h = int(he)
        if not usar_grim:
            try:
                paintable = Gtk.WidgetPaintable.new(self)
                snapshot = Gtk.Snapshot()
                paintable.snapshot(snapshot, float(w), float(h))
                node = snapshot.to_node()
                native = self.get_native()
                renderer = native.get_renderer() if native is not None else None
                if node is not None and renderer is not None:
                    rect = Graphene.Rect().init(0, 0, float(w), float(h))
                    tex = renderer.render_texture(node, rect)
                    tex.save_to_png(str(path))
                    if path.is_file() and path.stat().st_size > 1000:
                        return True
            except Exception:
                pass
        if os.environ.get("FLOW_LEXA_TEST") == "1":
            return path.is_file() and path.stat().st_size > 800
        geo = None
        env = os.environ.copy()
        real_run = os.environ.get("FLOW_LEXA_GRIM_RUNTIME")
        if real_run:
            env["XDG_RUNTIME_DIR"] = real_run
        try:
            r = subprocess.run(
                ["hyprctl", "clients", "-j"],
                capture_output=True, text=True, timeout=4, check=False, env=env,
            )
            for c in json.loads(r.stdout or "[]"):
                cls = str(c.get("class") or "")
                if cls in ("ar.lexa.flow", "flow-lexa"):
                    at, size = c.get("at") or [0, 0], c.get("size") or [0, 0]
                    geo = f"{int(at[0])},{int(at[1])} {int(size[0])}x{int(size[1])}"
                    break
        except Exception:
            geo = None
        cmd = ["grim"]
        if geo:
            cmd += ["-g", geo]
        cmd.append(str(path))
        try:
            subprocess.run(cmd, timeout=8, check=False, env=env)
        except Exception:
            pass
        return path.is_file()

    def _capturar_obrero(self, dest):
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        self._shot_ventana(dest / "llamadas-cerebro.png", usar_grim=False)
        self._abrir_menu_captura()
        GLib.timeout_add(700, self._capturar_obrero_menu, dest)
        return False

    def _capturar_obrero_menu(self, dest):
        self._shot_ventana(Path(dest) / "llamadas-menu.png", usar_grim=True)
        try:
            self.close()
        except Exception:
            pass
        app = self.get_application()
        if app is not None:
            GLib.idle_add(app.quit)
        return False

    def _abrir_menu_captura(self):
        combo = getattr(self, "_combo_captura", None)
        if combo is None:
            return False
        pop = None
        try:
            pop = combo.get_popover()
        except Exception:
            pop = None
        if pop is None:
            w = combo.get_first_child()
            while w is not None:
                if isinstance(w, Gtk.Popover):
                    pop = w
                    break
                w = w.get_next_sibling()
        if pop is not None:
            try:
                pop.popup()
            except Exception:
                pass
        return False

    def _aviso_export(self, r):
        if not r or not r.get("ok"):
            self.aviso((r or {}).get("aviso") or tx.NO_PUDE_GUARDAR)
            return
        dest = r["path"]
        self.aviso(
            tx.GUARDADO,
            check=True,
            acciones=(
                (tx.BTN_ABRIR, lambda p=dest: exportar.abrir(p)),
                (tx.MOSTRAR_CARPETA, lambda p=dest: exportar.mostrar_carpeta(p)),
            ),
        )

    def _al_grabar(self):
        if grabador.esta_grabando():
            grabador.pedir_detener()
            self.aviso(tx.DETENIENDO)
            return
        try:
            libre = grabador.espacio_libre()
        except Exception:
            libre = grabador.AVISO_LIBRE
        if libre < grabador.STOP_LIBRE:
            self.aviso(tx.SIN_DISCO)
            return
        if libre < grabador.AVISO_LIBRE:
            self.aviso(tx.POCO_DISCO)
        binario = self._bin_flow()
        env = os.environ.copy()
        try:
            import subprocess
            subprocess.Popen(
                [sys.executable, str(binario), "grabar"],
                cwd=str(binario.parent.parent),
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
            )
        except OSError as err:
            self.aviso(error_humano(err) if str(err) else tx.NO_PUDE_GRABAR)
            return
        self._grabando = True
        if self._lab_grabar is not None:
            self._lab_grabar.set_text(self._texto_btn_grabar(True))
        if self._punto_grabar is not None:
            self._punto_grabar.add_css_class("pulso")
        self.aviso(tx.GRABANDO_AVISO)

    def _procesando_ahora(self):
        try:
            return tuple(llamadas.en_proceso_ligero())
        except Exception:
            return ()

    def _refrescar_estado_lexa(self):
        lab = getattr(self, "_lab_estado_lexa", None)
        punto = getattr(self, "_punto_estado", None)
        if lab is None:
            return
        # Corre cada 400 ms: solo vale la pena con la página Lexa a la vista.
        if not self.get_visible() or self._stack.get_visible_child_name() != "lexa":
            return
        est = lexa.estado()
        try:
            lab.set_text(est["texto"])
        except Exception:
            pass
        extras = getattr(self, "_labs_estado_lexa", []) or []
        if len(extras) >= 1:
            try:
                extras[0].set_text((est.get("mic_txt") or "").capitalize())
            except Exception:
                pass
        orbe = getattr(self, "_orbe_lexa", None)
        if orbe is not None:
            orbe.set_estado(est["clave"])
        onda = getattr(self, "_onda_lexa", None)
        if onda is not None:
            onda.set_visible(est["clave"] == "escuchando")
        if punto is None:
            return
        for c in ("activo", "escuchando", "inactivo"):
            punto.remove_css_class(c)
        punto.add_css_class(est["clave"])

    def _actualizar_ui_grabacion(self, ahora):
        if self._lab_grabar is not None:
            self._lab_grabar.set_text(self._texto_btn_grabar(ahora))
        if self._punto_grabar is not None:
            if ahora:
                self._punto_grabar.add_css_class("pulso")
            else:
                self._punto_grabar.remove_css_class("pulso")
        lab_t = getattr(self, "_lab_grab_tiempo", None)
        lab_sub = getattr(self, "_lab_grab_sub", None)
        nivel_fila = getattr(self, "_nivel_fila", None)
        barra = getattr(self, "_barra_nivel", None)
        if lab_t is not None:
            if ahora:
                if self._t0_grab is None:
                    self._t0_grab = time.monotonic()
                elapsed = max(0, int(time.monotonic() - self._t0_grab))
                try:
                    lab_t.set_text(tx.LLAMADAS_ESTADO_ON.format(
                        tiempo=formatear_duracion(elapsed)))
                except Exception:
                    pass
            else:
                self._t0_grab = None
                try:
                    lab_t.set_text(tx.GRABAR_TIT)
                except Exception:
                    pass
        if lab_sub is not None:
            try:
                lab_sub.set_visible(not ahora)
            except Exception:
                pass
        if nivel_fila is not None:
            nivel_fila.set_visible(bool(ahora))
        if barra is not None:
            if ahora:
                nivel = grabador.nivel_mic_vivo()
                if nivel is None:
                    nivel = 0.0
                w = max(8, int(8 + float(nivel) * 160))
                barra.set_size_request(w, -1)
            else:
                barra.set_size_request(0, -1)

    def _refresco_vivo(self):
        """Dictado y Grabaciones muestran lo nuevo al instante, solo si están a la vista."""
        if not self.get_visible():
            return
        if self._pagina == "dictado" and getattr(self, "_hist_card", None) is not None:
            try:
                st = historial.historial_path().stat()
                firma = (st.st_mtime_ns, st.st_size)
            except OSError:
                firma = None
            if firma != getattr(self, "_firma_hist", None):
                self._firma_hist = firma
                self._llenar_hist()
        elif self._pagina == "grabaciones" and getattr(self, "_lista_llamadas", None) is not None:
            firma = llamadas.firma_lista()
            previa = getattr(self, "_firma_llamadas", None)
            self._firma_llamadas = firma
            if previa is not None and firma != previa:
                self._llenar_lista_llamadas()

    def _tick_grabacion(self):
        # Ventana oculta: nada que pintar; comprobamos cada ~2 s (5 ticks) por si arranca/termina algo.
        if not self.get_visible():
            self._tick_oculto = (getattr(self, "_tick_oculto", 0) + 1) % 5
            if self._tick_oculto:
                return True
        else:
            self._tick_oculto = 0
        self._refrescar_estado_lexa()
        try:
            self._barra.refrescar()
        except Exception:
            pass
        self._refresco_vivo()
        ahora = grabador.esta_grabando()
        proc = self._procesando_ahora()
        firma = (ahora, proc)
        if self._tick_firma is None:
            self._tick_firma = firma
            self._grabando = ahora
            self._actualizar_ui_grabacion(ahora)
            if proc:
                self._lid_proceso = proc[0][0]
                self._llamada_sel = self._lid_proceso
            return True
        if firma == self._tick_firma:
            if ahora:
                self._actualizar_ui_grabacion(True)
            from flow_lexa.transcribir import texto_progreso
            prog = texto_progreso()
            if prog and prog != self._tick_msg and proc:
                self.aviso(prog)
                self._tick_msg = prog
            return True
        prev_ahora = self._grabando
        prev_proc = () if self._tick_firma is None else self._tick_firma[1]
        self._grabando = ahora
        self._tick_firma = firma
        self._actualizar_ui_grabacion(ahora)
        if proc:
            self._lid_proceso = proc[0][0]
            self._seleccionar_grabacion(self._lid_proceso)
            est = proc[0][1]
            from flow_lexa.transcribir import texto_progreso
            prog = texto_progreso()
            if est == "transcribiendo":
                msg = prog or tx.TRANSCRIBIENDO
            elif est == "resumiendo":
                msg = tx.LEXA_RESUMIENDO
            else:
                msg = ""
            if msg and msg != self._tick_msg:
                self.aviso(msg)
                self._tick_msg = msg
        elif prev_proc:
            lid = self._lid_proceso
            if lid:
                self._seleccionar_grabacion(lid)
            self.aviso(tx.GRABACION_LISTA, check=True)
            self._tick_msg = ""
        elif prev_ahora and not ahora:
            self.aviso(tx.LLAMADA_GUARDADA, check=True)
            self._tick_msg = ""
        visible = self._pagina
        self._recargar()
        self.mostrar(visible)
        return True

    def _seleccionar_grabacion(self, lid):
        """Marca la grabación en la lista; ajusta el filtro si hace falta."""
        if not lid:
            return
        self._llamada_sel = lid
        c = None
        try:
            c = llamadas.obtener(lid)
        except Exception:
            c = None
        tipo = (c or {}).get("tipo") or ""
        f = getattr(self, "_grab_filtro", None) or "todas"
        if f == "clases" and tipo != "clase":
            self._grab_filtro = "todas"
        elif f in ("llamadas", "llamada") and tipo == "clase":
            self._grab_filtro = "todas"

    def _kpi(self, titulo, valor, unidad="", formato="miles", serie=None):
        card = _tarjeta("tarjeta-kpi")
        card.append(_lab(titulo, "etiqueta"))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila.set_margin_top(8)
        try:
            if formato == "usd":
                n = float(valor or 0)
            else:
                n = int(valor or 0)
        except (TypeError, ValueError):
            n = 0
        mostrar_final = self._inicio_animado or not self._quiere_animar()
        if formato == "tiempo":
            txt, uni = tiempo_ahorrado(int(n) if mostrar_final else 0)
            unidad = uni
            lab = _lab(txt, "numero")
        elif formato == "pct":
            lab = _lab(f"{int(n)} %" if mostrar_final else "0 %", "numero")
        elif formato == "usd":
            txt = formatear_usd(n if mostrar_final else 0, 2 if abs(float(n)) < 0.01 else 4)
            lab = _lab(txt, "numero")
            if not unidad:
                unidad = "USD"
        else:
            lab = _lab(miles(int(n)) if mostrar_final else miles(0), "numero")
        lab._destino = n
        lab._formato = formato
        self._kpi_labs.append(lab)
        fila.append(lab)
        if unidad:
            u = _lab(unidad, "unidad")
            u.set_valign(Gtk.Align.END)
            u.set_margin_bottom(6)
            fila.append(u)
        card.append(fila)
        if serie and len(serie) >= 2:
            ayer, hoy_v = float(serie[-2] or 0), float(serie[-1] or 0)
            if ayer > 0:
                d = int(round(100.0 * (hoy_v - ayer) / ayer))
                if abs(d) > 300:
                    dif = int(round(hoy_v - ayer))
                    cifra = " ".join(tiempo_ahorrado(abs(dif))) if formato == "tiempo" else miles(abs(dif))
                    txt_d = tx.VS_AYER.format(signo="+" if dif >= 0 else "−", cifra=cifra)
                else:
                    txt_d = tx.VS_AYER.format(signo="+" if d >= 0 else "−", cifra=f"{abs(d)} %")
                dl = _lab(txt_d, "meta")
                dl.add_css_class("delta-sube" if d >= 0 else "delta-baja")
                card.append(dl)
            mini = minigrafico(Gtk, serie, alto=px(30), reducir_fn=lambda: not self._debe_animar())
            mini.set_margin_top(6)
            card.append(mini)
        return card

    def _lanzar_anims_inicio(self, repetir=False):
        if self._inicio_animado and not repetir:
            return False
        self._inicio_animado = True
        if not self._debe_animar():
            return False
        for lab in list(self._kpi_labs):
            dest = getattr(lab, "_destino", 0) or 0
            fmt = getattr(lab, "_formato", "miles")

            def apply(v, lab=lab, fmt=fmt):
                if fmt == "usd":
                    lab.set_text(formatear_usd(float(v), 2 if abs(float(v)) < 0.01 else 4))
                    return
                n = int(round(v))
                if fmt == "tiempo":
                    txt, _u = tiempo_ahorrado(n)
                    lab.set_text(txt)
                elif fmt == "pct":
                    lab.set_text(f"{n} %")
                else:
                    lab.set_text(miles(n))

            self._animar(lab, 0, float(dest), CONTEO_MS, apply)
        for graf in (self._graf_semana, self._graf_gasto, self._graf_ordenes):
            if graf is None:
                continue
            n = len(getattr(graf, "_datos", []) or [])
            graf._progresos = [0.0] * max(n, 1)

            def apply_g(t, g=graf, n=n):
                g._progresos = motion.progreso_barras(n, t)
                g.queue_draw()

            self._animar(graf, 0, 1, BARRA_MS, apply_g)
        return False

    def _pag_inicio(self):
        st = estadisticas.calcular()
        ultimos = historial.leer(n=3)
        briefing = hoy.armar()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        root.add_css_class("pagina")

        cabeza_saludo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        txt_saludo = (briefing.get("saludo") or "").strip() or saludo()
        cabeza_saludo.append(_lab(txt_saludo, "titulo-grande", wrap=True))
        cabeza_saludo.append(_lab_corta(briefing.get("fecha") or fecha_larga(paths.hoy()), "fecha-saludo", 40))
        root.append(cabeza_saludo)

        # Grilla 2 columnas: agenda hoy | tareas
        grilla = self._par(self._bloque_agenda_inicio(briefing),
                           self._bloque_tareas_inicio(briefing))
        root.append(grilla)

        # Métricas grandes
        self._kpi_labs = []
        n_lexa = lexa.ordenes_hoy()
        try:
            g_hoy = gasto.leer_gasto_mes().get("usd") or 0
        except Exception:
            g_hoy = 0
        kpis = (
            self._kpi(tx.KPI_DICTADO_HOY, st["palabras_hoy"], tx.UNIDAD_PALABRAS,
                      serie=[x[1] for x in (st.get("por_dia") or [])]),
            self._kpi(tx.KPI_ORDENES_HOY, n_lexa, tx.UNIDAD_ORDENES,
                      serie=[x[1] for x in lexa.ordenes_por_dia(n=7)]),
            self._kpi(tx.KPI_TIEMPO, st["minutos_ahorrados"], formato="tiempo",
                      serie=[estadisticas.minutos_de(x[1]) for x in (st.get("por_dia") or [])]),
        )
        for card in kpis:
            card.set_hexpand(True)
        root.append(_flujo(kpis, 3, 14))

        # Semana compacta + últimos dictados
        gcard = _tarjeta()
        gcard.set_hexpand(True)
        gcab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        gtit = _lab(tx.SEMANA, "titulo-seccion")
        gtit.set_hexpand(True)
        gcab.append(gtit)
        gcab.append(_lab(tx.PALABRAS_N.format(n=miles(st['palabras_semana'])), "meta"))
        gcard.append(gcab)
        graf = grafico_barras(Gtk, st["por_dia"], alto=px(100))
        graf.set_vexpand(True)
        graf.set_valign(Gtk.Align.FILL)
        nbar = len(st["por_dia"] or [])
        if (not self._inicio_animado) and self._quiere_animar():
            graf._progresos = [0.0] * nbar
        self._graf_semana = graf
        gcard.append(graf)

        lcard = _tarjeta()
        lcard.set_hexpand(True)
        lcard.append(_lab(tx.ULTIMOS_DICTADOS, "titulo-seccion"))
        if not ultimos:
            lcard.append(_lab(tx.VACIO_DICTADOS, "vacio", wrap=True))
        else:
            for i, e in enumerate(ultimos):
                if i:
                    lcard.append(_sep())
                fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                fila.set_margin_top(8)
                fila.set_margin_bottom(8)
                meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                chip = Gtk.Box()
                chip.add_css_class("chip-meta")
                chip.append(_lab(e.get("app") or "—", "meta"))
                meta.append(chip)
                hora_l = _lab(formatear_hora(e.get("fecha")), "meta")
                hora_l.set_hexpand(True)
                hora_l.set_xalign(1)
                meta.append(hora_l)
                fila.append(meta)
                fila.append(_lab(e.get("texto") or "", "cuerpo-dictado", wrap=True, lineas=3))
                lcard.append(fila)
        root.append(self._par(gcard, lcard))

        # Resumen de uso / gasto (abre el detalle)
        try:
            root.append(self._tarjeta_resumen_gasto())
        except Exception:
            pass

        if (not self._inicio_animado) and self._debe_animar():
            self._entrada_bloques(root)
        if (not self._inicio_animado) and self.get_mapped() and self._quiere_animar():
            GLib.idle_add(self._lanzar_anims_inicio)
        return self._scroll(root)

    def _entrada_bloques(self, root):
        """Entrada escalonada: cada bloque sube 14 px, 250 ms, 40 ms entre bloques."""
        hijo, i = root.get_first_child(), 0
        while hijo is not None:
            hijo.add_css_class("entra-bloque")
            hijo.add_css_class(f"entra-d{min(i, 6)}")
            hijo, i = hijo.get_next_sibling(), i + 1

    def _contar_al_mapear(self, lab, destino, sufijo=""):
        """Cuenta 0 → destino una vez, 800 ms, al mostrarse la etiqueta."""
        if not self._debe_animar():
            return
        lab.set_text(f"0{sufijo}")
        hecho = {"v": False}

        def al_mapear(*_a):
            if hecho["v"]:
                return
            hecho["v"] = True
            self._animar(lab, 0, float(destino), 800,
                         lambda v: lab.set_text(f"{int(round(v))}{sufijo}"))

        lab.connect("map", al_mapear)

    def _par(self, a, b, umbral=1180, homogeneo=True, sep=18):
        """Dos bloques lado a lado; apilados si la ventana es angosta."""
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=sep)
        caja.set_hexpand(True)
        for h in (a, b):
            h.set_valign(Gtk.Align.FILL)
            caja.append(h)

        st = {"need": 0}

        def ajustar():
            # El ancho de la ventana se infla con el contenido: se decide con el
            # ancho que recibe la caja frente al mínimo que necesita en horizontal.
            ancho = int(caja.get_width() or 0)
            if ancho <= 0 or ancho == st.get("ancho"):
                return True
            st["ancho"] = ancho
            horiz = caja.get_orientation() == Gtk.Orientation.HORIZONTAL
            if horiz:
                st["need"] = caja.measure(Gtk.Orientation.HORIZONTAL, -1)[0]
                pasar = ancho <= st["need"] + 1
            else:
                pasar = st["need"] > 0 and ancho >= st["need"] + 24
            if pasar:
                caja.set_orientation(
                    Gtk.Orientation.VERTICAL if horiz else Gtk.Orientation.HORIZONTAL)
                caja.set_homogeneous((not horiz) and homogeneo)
            return True

        caja.set_homogeneous(homogeneo)
        # Un temporizador y no un tick: el tick obliga a GTK a despertar 60 veces por segundo.
        # Solo mientras se ve. Nunca "destroy": corre dentro del recolector de Python y lo rompe.
        reloj = {"tid": 0}

        def prender(*_a):
            if not reloj["tid"]:
                reloj["tid"] = GLib.timeout_add(250, ajustar)

        def apagar(*_a):
            if reloj["tid"]:
                GLib.source_remove(reloj["tid"])
                reloj["tid"] = 0

        caja.connect("map", prender)
        caja.connect("unmap", apagar)
        return caja

    def _tarjeta_resumen_gasto(self):
        """Tarjeta clickable: hoy, mes, búsquedas y órdenes del mes."""
        card = _tarjeta()
        card.add_css_class("clickable")
        card.add_css_class("tarjeta-inicio-gasto")
        card.set_hexpand(True)
        try:
            card.set_cursor_from_name("pointer")
        except Exception:
            pass
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tit = _lab(tx.USO_GASTO_TIT, "titulo-seccion")
        tit.set_hexpand(True)
        cab.append(tit)
        cab.append(_lab(tx.VER_DETALLE, "meta"))
        card.append(cab)
        try:
            g = gasto.leer_gasto_mes()
        except Exception:
            g = {"usd": 0, "usd_mes": 0}
        try:
            busq = lexa.leer_busquedas()
        except Exception:
            busq = {"n": 0, "tope": 300}
        try:
            k = lexa.kpis()
            ordenes_mes = k.get("mes") or 0
        except Exception:
            ordenes_mes = 0
        def _usd(n):
            n = float(n or 0)
            return formatear_usd(n, 2 if abs(n) < 0.01 else 4)
        grilla = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        grilla.set_homogeneous(True)
        grilla.set_hexpand(True)
        n_b, tope_b = int(busq.get("n") or 0), int(busq.get("tope") or 300) or 300
        for tit_s, val in (
            (tx.FILTRO_HOY, f"{_usd(g.get('usd'))} USD"),
            (tx.MES, f"{_usd(g.get('usd_mes'))} USD"),
        ):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.append(_lab(tit_s, "etiqueta"))
            col.append(_lab(val, "cuerpo"))
            grilla.append(col)
        colb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        colb.append(_lab(tx.BUSQUEDAS, "etiqueta"))
        colb.append(_lab(tx.N_DE_TOPE.format(n=n_b, tope=tope_b), "cuerpo"))
        fr = min(1.0, n_b / float(tope_b))
        colb.append(barra_pedido(
            Gtk, fr, retraso_ms=200, reducir_fn=lambda: not self._debe_animar(),
            color=(229 / 255, 53 / 255, 43 / 255) if fr >= 0.8 else (29 / 255, 29 / 255, 31 / 255),
        ))
        grilla.append(colb)
        colo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        colo.append(_lab(tx.ORDENES, "etiqueta"))
        colo.append(_lab(str(ordenes_mes), "cuerpo"))
        grilla.append(colo)
        card.append(grilla)
        click = Gtk.GestureClick()
        click.set_button(1)
        click.connect("pressed", lambda *_: self._abrir_detalle_gasto())
        card.add_controller(click)
        return card

    def _bloque_agenda_inicio(self, d):
        card = _tarjeta()
        card.add_css_class("tarjeta-hoy")
        card.add_css_class("tarjeta-inicio-agenda")
        card.set_hexpand(True)
        card.append(self._titulo_bloque_hoy("x-office-calendar-symbolic", tx.HOY_AGENDA))
        eventos = list(d.get("eventos") or [])
        vivo_tit = None
        if eventos:
            vivo = self._cuenta_regresiva(eventos)
            if vivo is not None:
                card.append(vivo)
                v = hoy.evento_vivo(eventos)
                vivo_tit = v["titulo"] if v else None
        if not eventos:
            card.append(_lab(tx.HOY_VACIO_AGENDA, "vacio", wrap=True))
            if not agenda.conectado():
                card.append(_boton(tx.HOY_CONECTAR_CAL, "boton-vidrio",
                                   lambda: self.mostrar("calendario")))
            return card
        # El evento destacado ya está arriba: la lista muestra el resto, en una línea cada uno.
        resto = list(eventos)
        if vivo_tit is not None:
            for i, e in enumerate(resto):
                if (e.get("titulo") or "") == vivo_tit:
                    del resto[i]
                    break
        tope = 3
        for e in resto[:tope]:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fila.set_margin_top(2)
            hora = _lab(e.get("hora") or "", "meta")
            hora.set_size_request(px(56), -1)
            fila.append(hora)
            tit = _lab(hoy.sin_emoji(e.get("titulo")), "cuerpo", wrap=True, lineas=1)
            tit.set_hexpand(True)
            if e.get("lugar"):
                tit.set_tooltip_text(e["lugar"])
            fila.append(tit)
            if e.get("cuando"):
                fila.append(_lab(e["cuando"], "en-min"))
            card.append(fila)
        if len(resto) > tope:
            mas = _lab(tx.MAS_HOY_N.format(n=len(resto) - tope), "meta")
            mas.set_margin_top(2)
            card.append(mas)
        return card

    def _cuenta_regresiva(self, eventos):
        """Evento en curso o próximo con tiempo restante que se actualiza solo."""
        v = hoy.evento_vivo(eventos)
        if v is None:
            return None
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        caja.add_css_class("cuenta-regresiva")
        lab_estado = _lab("", "etiqueta")
        lab_tiempo = _lab("", "cuenta-regresiva-num")
        lab_tit = _lab(hoy.sin_emoji(v["titulo"]), "cuerpo", wrap=True, lineas=1)
        barra = Gtk.ProgressBar()
        barra.add_css_class("barra-evento")
        caja.append(lab_estado)
        caja.append(lab_tiempo)
        caja.append(lab_tit)
        caja.append(barra)

        def pintar(v):
            en_curso = v["estado"] == "en_curso"
            lab_estado.set_text(tx.EVENTO_EN_CURSO if en_curso else tx.EVENTO_PROXIMO)
            lab_tiempo.set_text(
                (tx.EVENTO_QUEDAN if en_curso else tx.EVENTO_FALTAN).format(t=hoy.texto_restante(v["restante_s"]))
            )
            lab_tit.set_texto(hoy.sin_emoji(v["titulo"]))
            barra.set_visible(en_curso)
            barra.set_fraction(v["frac"])
            if v["restante_s"] <= 600:
                caja.add_css_class("urgente")
            else:
                caja.remove_css_class("urgente")

        pintar(v)

        def actualizar():
            if caja.get_root() is None:
                return False
            nuevo = hoy.evento_vivo(eventos)
            if nuevo is not None:
                pintar(nuevo)
            return True

        GLib.timeout_add_seconds(15, actualizar)
        return caja

    def _bloque_tareas_inicio(self, d):
        card = _tarjeta()
        card.add_css_class("tarjeta-hoy")
        card.add_css_class("tarjeta-inicio-tareas")
        card.set_hexpand(True)
        card.append(self._titulo_bloque_hoy("view-list-symbolic", tx.HOY_TAREAS))
        n_t = len(d.get("tareas") or [])
        n_h = int(d.get("tareas_hechas") or 0)
        if not n_t and not n_h:
            card.append(_lab(tx.HOY_VACIO_TAREAS, "vacio", wrap=True))
        else:
            cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            cab.append(anillo_tareas(Gtk, n_h, n_h + n_t,
                                     reducir_fn=lambda: not self._debe_animar()))
            col_c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col_c.set_valign(Gtk.Align.CENTER)
            col_c.append(_lab(
                tx.pendientes_hoy(n_t) if n_t else tx.TAREAS_AL_DIA,
                "cuenta-regresiva-num"))
            col_c.append(_lab(tx.hechas_hoy(n_h), "meta"))
            cab.append(col_c)
            card.append(cab)
            tope = 4
            for t in d["tareas"][:tope]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(2)
                fila.append(self._check_tarea(False, t.get("uid")))
                tit = _lab(hoy.sin_emoji(t.get("texto")), "cuerpo", wrap=True, lineas=1)
                tit.set_hexpand(True)
                fila.append(tit)
                if t.get("vencimiento"):
                    fila.append(_lab(t["vencimiento"], "meta"))
                if t.get("responsable"):
                    fila.append(self._badge_responsable(t["responsable"]))
                card.append(fila)
            if n_t > tope:
                mas = _lab(tx.MAS_N.format(n=n_t - tope), "meta")
                mas.set_margin_top(2)
                card.append(mas)
        return card

    def _titulo_bloque_hoy(self, icono, titulo):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.set_valign(Gtk.Align.CENTER)
        img = Gtk.Image.new_from_icon_name(icono)
        img.set_pixel_size(px(16))
        img.add_css_class("ico-bloque")
        fila.append(img)
        fila.append(_lab(titulo, "etiqueta"))
        return fila

    def _tarjeta_hoy(self, d=None):
        d = d if d is not None else hoy.armar()
        card = _tarjeta()
        card.add_css_class("tarjeta-hoy")
        card.add_css_class("tarjeta-inicio-heroe")
        card.set_hexpand(True)
        titcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        titcol.set_hexpand(True)
        titcol.set_size_request(0, -1)
        titcol.append(_lab(d.get("saludo") or saludo(), "titulo-seccion", wrap=True))
        titcol.append(_lab_corta(d.get("fecha") or fecha_larga(paths.hoy()), "fecha-saludo", 40))
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.add_css_class("fila-hoy-acc")
        acc.set_valign(Gtk.Align.CENTER)
        acc.set_halign(Gtk.Align.END)
        b1 = _boton(tx.HOY_RESUMEN, "boton-vidrio boton-hoy", self._abrir_diario)
        b2 = _boton(tx.HOY_LEER, "boton-vidrio boton-hoy", self._al_leer_hoy)
        acc.append(b1)
        acc.append(b2)
        # Los botones bajan debajo del título si no entran.
        cab = _flujo([titcol, acc], 2, sep=10, homogeneo=False)
        cab.set_valign(Gtk.Align.CENTER)
        acc.set_valign(Gtk.Align.CENTER)
        card.append(cab)

        bloque_a = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bloque_a.add_css_class("bloque-hoy")
        bloque_a.append(self._titulo_bloque_hoy("x-office-calendar-symbolic", tx.HOY_AGENDA))
        if not d.get("eventos"):
            bloque_a.append(_lab(tx.HOY_VACIO_AGENDA, "vacio", wrap=True))
            if not agenda.conectado():
                btn = _boton(tx.HOY_CONECTAR_CAL, "boton-vidrio", lambda: self.mostrar("calendario"))
                bloque_a.append(btn)
        else:
            for e in d["eventos"]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(2)
                fila.set_valign(Gtk.Align.START)
                hora = _lab(e.get("hora") or "", "meta")
                hora.set_size_request(px(72), -1)
                fila.append(hora)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(hoy.sin_emoji(e.get("titulo")), "cuerpo", wrap=True))
                meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                if e.get("lugar"):
                    meta.append(_lab(e["lugar"], "meta", wrap=True, lineas=1))
                if e.get("cuando"):
                    meta.append(_lab(e["cuando"], "en-min"))
                col.append(meta)
                fila.append(col)
                bloque_a.append(fila)
        card.append(bloque_a)

        bloque_t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bloque_t.add_css_class("bloque-hoy")
        bloque_t.append(self._titulo_bloque_hoy("view-list-symbolic", tx.HOY_TAREAS))
        if not d.get("tareas"):
            bloque_t.append(_lab(tx.HOY_VACIO_TAREAS, "vacio", wrap=True))
        else:
            for t in d["tareas"]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(2)
                fila.set_valign(Gtk.Align.START)
                fila.append(self._check_tarea(False, t.get("uid")))
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(hoy.sin_emoji(t.get("texto")), "cuerpo", wrap=True))
                meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                if t.get("vencimiento"):
                    meta.append(_lab(t["vencimiento"], "meta"))
                if t.get("responsable"):
                    meta.append(self._badge_responsable(t["responsable"]))
                col.append(meta)
                fila.append(col)
                bloque_t.append(fila)
        card.append(bloque_t)

        bloque_i = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bloque_i.add_css_class("bloque-hoy")
        bloque_i.append(self._titulo_bloque_hoy("mail-unread-symbolic", tx.HOY_INBOX))
        if not d.get("inbox"):
            bloque_i.append(_lab(tx.HOY_VACIO_INBOX, "vacio", wrap=True))
        else:
            for n in d["inbox"]:
                bloque_i.append(_lab(n.get("titulo") or "", "cuerpo", wrap=True, lineas=1))
        card.append(bloque_i)

        ayer = d.get("gasto_ayer") or {}
        usd_n = float(ayer.get("usd") or 0)
        usd = formatear_usd(usd_n, 2 if abs(usd_n) < 0.01 else 4)
        fila_g = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        fila_g.add_css_class("fila-gasto-hoy")
        lab_g = _lab(tx.HOY_GASTO_AYER.format(usd=usd), "meta", wrap=True)
        lab_g.set_hexpand(True)
        fila_g.append(lab_g)
        try:
            fila_g.set_cursor_from_name("pointer")
        except Exception:
            pass
        click_g = Gtk.GestureClick()
        click_g.set_button(1)
        click_g.connect("pressed", lambda *_: self.mostrar("lexa"))
        fila_g.add_controller(click_g)
        card.append(fila_g)
        return card

    def _al_leer_hoy(self):
        texto = hoy.como_texto_corto()

        def trabajo():
            try:
                recordatorios.mostrar_resumen_diario(texto, voz=False)
            except Exception:
                pass
            ok = hoy.leer_en_voz(hoy.texto_completo())
            if not ok:
                GLib.idle_add(lambda: self.aviso(tx.NO_VOZ_HABLAR) or False)
        threading.Thread(target=trabajo, daemon=True).start()

    def _barra_frac(self, frac, alerta=False):
        try:
            frac = max(0.0, min(1.0, float(frac or 0)))
        except (TypeError, ValueError):
            frac = 0.0
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        outer.add_css_class("barra-gasto")
        if alerta:
            outer.add_css_class("alerta")
        outer.set_hexpand(True)
        inner = Gtk.Box()
        inner.add_css_class("barra-gasto-lleno")
        inner.set_hexpand(False)
        inner.set_size_request(max(2, int(round(frac * 240))), -1)
        outer.append(inner)
        return outer

    def _pag_lexa(self):
        est = lexa.estado()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        root.add_css_class("pagina")
        root.append(self._cabecera_pagina("lexa", tx.LEXA_SUB))

        heroe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        heroe.add_css_class("heroe-lexa")
        heroe.set_hexpand(True)
        orbe = esfera_viva(
            Gtk, px(68), reducir_fn=lambda: not self._debe_animar(),
            estado=est["clave"],
        )
        orbe.set_valign(Gtk.Align.CENTER)
        self._orbe_lexa = orbe
        fila_e = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila_e.add_css_class("estado-lexa")
        fila_e.set_valign(Gtk.Align.CENTER)
        punto = Gtk.Box()
        punto.add_css_class("punto-estado")
        punto.add_css_class(est["clave"])
        punto.set_valign(Gtk.Align.CENTER)
        self._punto_estado = punto
        lab_e = _lab(est["texto"], "titulo-seccion")
        self._lab_estado_lexa = lab_e
        lab_d = _lab((est.get("mic_txt") or "").capitalize(), "meta")
        self._labs_estado_lexa = [lab_d]
        col_e = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col_e.append(lab_e)
        col_e.append(lab_d)
        fila_e.append(punto)
        fila_e.append(col_e)
        self._onda_lexa = None
        izq = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(14))
        izq.add_css_class("centro-lexa")
        izq.set_valign(Gtk.Align.CENTER)
        izq.append(orbe)
        izq.append(fila_e)

        k = lexa.kpis()
        por_dia = [x[1] for x in lexa.ordenes_por_dia(n=7)]
        horas = lexa.por_hora_mes()
        pico = horas.index(max(horas)) if any(horas) else None
        reducir = lambda: not self._debe_animar()
        tiles = []
        ayer_n = por_dia[-2] if len(por_dia) >= 2 else 0
        dif = int(k["hoy"]) - int(ayer_n)
        sub_hoy = (tx.VS_AYER.format(signo="+" if dif >= 0 else "−", cifra=abs(dif)) if ayer_n or k["hoy"] else tx.SIN_ORDENES_AUN)
        for tit_s, num, sufijo, sub, serie in (
            (tx.ORDENES_HOY, int(k["hoy"]), tx.GRABACIONES_SUB, sub_hoy, por_dia),
            (tx.ENTENDIO, int(k["resueltas_mes"]), " %", tx.ORDENES_DE_MES.format(n=k['mes']), None),
            (tx.HORA_PICO, pico, " h", (tx.ORDENES_A_HORA.format(n=horas[pico]) if pico is not None else tx.SIN_DATOS), None),
            (tx.SIN_GASTAR_IA, int(k["local_mes"]), " %", tx.SE_RESUELVEN_LOCAL, None),
        ):
            t_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            t_box.add_css_class("stat-lexa")
            t_box.set_valign(Gtk.Align.CENTER)
            t_box.append(_lab(tit_s, "etiqueta"))
            lab_n = _lab(f"{num}{sufijo}" if num is not None else "—", "numero")
            t_box.append(lab_n)
            meta_s = _lab(sub, "meta")
            if tit_s == tx.ORDENES_HOY and dif:
                meta_s.add_css_class("delta-sube" if dif >= 0 else "delta-baja")
            t_box.append(meta_s)
            if serie and len(serie) >= 2:
                mini = minigrafico(Gtk, serie, alto=px(34), reducir_fn=reducir)
                mini.set_margin_top(2)
                t_box.append(mini)
            elif sufijo == " %":
                barra = barra_pedido(
                    Gtk, (num or 0) / 100.0, retraso_ms=200, reducir_fn=reducir,
                    color=_dib._verde if (tit_s == tx.ENTENDIO and (num or 0) >= 80) else _dib._acento)
                barra.set_margin_top(px(14))
                t_box.append(barra)
            elif pico is not None:
                tira = tira_horas(Gtk, horas, alto=px(34), reducir_fn=reducir)
                tira.set_margin_top(2)
                t_box.append(tira)
            if num:
                self._contar_al_mapear(lab_n, num, sufijo)
            tiles.append(t_box)
        stats = _flujo(tiles, 4, 0)
        izq.set_hexpand(False)
        heroe.set_spacing(px(14))
        izq.set_valign(Gtk.Align.START)
        controles, cuerpo = self._barra.montar()
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(14))
        cab.append(izq)
        cab.append(controles)
        heroe.append(cab)
        heroe.append(cuerpo)
        sep_h = _sep()
        heroe.append(sep_h)
        heroe.append(stats)

        tops_box = _tarjeta()
        tops_box.set_hexpand(True)
        tops_box.append(_lab(tx.LO_QUE_MAS, "titulo-seccion"))
        tops = lexa.top_pedidos(n=5)
        if not tops:
            tops_box.append(_lab(tx.SIN_REPETIDOS, "vacio", wrap=True))
        else:
            max_n = max(int(t.get("n") or 1) for t in tops) or 1
            filas_top = []
            for t in tops:
                n = int(t.get("n") or 0)
                fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                fila.add_css_class("top-pedido")
                fila.set_margin_top(6)
                fila.set_margin_bottom(4)
                cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                flab = _lab(t.get("frase") or "", "cuerpo", wrap=True, lineas=1)
                flab.set_hexpand(True)
                cab.append(flab)
                cab.append(_lab(str(n), "meta"))
                fila.append(cab)
                cuenta = cab.get_last_child()
                if self._debe_animar():
                    cuenta.set_text("0")

                def al_valor(k, lab=cuenta, n=n):
                    lab.set_text(str(int(round(n * k))))

                barra = barra_pedido(
                    Gtk, n / max_n, retraso_ms=140 + 70 * len(filas_top),
                    al_valor=al_valor, reducir_fn=lambda: not self._debe_animar(),
                    color=_dib._acento,
                )
                filas_top.append(barra)
                fila.append(barra)
                tops_box.append(fila)
        mcard = _tarjeta()
        mcard.set_hexpand(True)
        mcard.append(_lab(tx.LEXA_MAPA_CALOR, "titulo-seccion"))
        grid = lexa.mapa_calor()
        if not any(any(f) for f in grid):
            mcard.append(_lab(tx.SIN_ORDENES_4S, "vacio", wrap=True))
        else:
            mcard.append(mapa_calor(Gtk, grid, reducir_fn=reducir))
            if any(horas):
                mcard.append(_lab(tx.TOTAL_POR_HORA.format(pico=pico, n=horas[pico]), "meta"))
                graf_h = tira_horas(Gtk, horas, alto=px(70), reducir_fn=reducir)
                mcard.append(graf_h)

        semanas = lexa.acierto_por_semana()
        res = lexa.resolucion_mes()
        jcard = _tarjeta()
        jcard.set_hexpand(True)
        jcab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        jtit = _lab(tx.LEXA_MEJORA, "titulo-seccion")
        jtit.set_hexpand(True)
        jcab.append(jtit)
        if len(semanas) >= 2:
            d_s = semanas[-1]["pct"] - semanas[-2]["pct"]
            jdel = _lab(tx.PTS_VS_SEMANA.format(signo="+" if d_s >= 0 else "−", n=abs(d_s)), "meta")
            jdel.add_css_class("delta-sube" if d_s >= 0 else "delta-baja")
            jcab.append(jdel)
        jcard.append(jcab)
        if len(semanas) < 2:
            jcard.append(_lab(tx.MEJORA_FALTAN, "vacio", wrap=True))
        else:
            jcard.append(_lab(tx.MEJORA_PORCENTAJE, "meta"))
            etiq = []
            for w_ in semanas:
                d_ = w_["lunes"]
                etiq.append(f"{int(d_[8:10])} " + tx.MESES_CORTO[int(d_[5:7]) - 1])
            jcard.append(linea_tendencia(Gtk, [w_["pct"] for w_ in semanas], etiq,
                                         alto=px(110), reducir_fn=reducir))
        if sum(res.values()):
            jcard.append(_lab(tx.COMO_SE_RESOLVIO, "meta"))
            jcard.append(barra_apilada(Gtk, [
                ("Local", res["local"], "acento"), (tx.IA, res["ia"], "claro"),
                (tx.CHARLA, res["charla"], "gris"), (tx.NO_ENTENDIO, res["fallo"], "grafito"),
            ], reducir_fn=reducir))

        ncard = _tarjeta()
        ncard.set_hexpand(True)
        ncard.append(_lab(tx.LEXA_NO_ENTENDI, "titulo-seccion"))
        ncard.append(_lab(tx.LEXA_NO_ENTENDI_DET, "meta", wrap=True))
        perdidas = lexa.no_entendidas(n=3)
        if not perdidas:
            ncard.append(_lab(tx.SIN_NO_ENTENDIDAS, "vacio", wrap=True))
        for i, pe in enumerate(perdidas):
            if i:
                ncard.append(_sep())
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            fila.set_margin_top(8)
            fila.set_margin_bottom(8)
            if self._debe_animar():
                fila.set_opacity(0.0)
                GLib.timeout_add(
                    300 + 60 * i,
                    lambda f=fila: (f.add_css_class("item-entra"), f.set_opacity(1.0), False)[-1],
                )
            flab = _lab(f"“{pe['frase']}”", "cuerpo", wrap=True, lineas=1)
            flab.set_hexpand(True)
            fila.append(flab)
            fila.append(_lab(f"{pe['n']}×", "meta"))
            ref = {}
            b_ens = _boton(
                tx.LEXA_ENSENAR, "boton-vidrio",
                lambda f=pe["frase"], r=ref, fl=fila: self._dialogo_ensenar(f, r.get("b"), fl),
            )
            ref["b"] = b_ens
            fila.append(b_ens)
            ncard.append(fila)

        ncard.append(_sep())
        ncard.append(_lab(tx.LEXA_REPASO, "titulo-seccion"))
        ncard.append(_lab(tx.LEXA_REPASO_DET, "meta", wrap=True))
        cambios = lexa.repaso_cambios()
        if not cambios:
            ncard.append(_lab(tx.LEXA_REPASO_VACIO, "vacio", wrap=True))
        for ca in cambios:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            if ca.get("tipo") == "correccion":
                txt = tx.AHORA_ES.format(mala=ca.get('mala'), buena=ca.get('buena'))
            else:
                txt = tx.OLVIDO_FRASE.format(frase=ca.get('frase'))
            flab = _lab(txt, "cuerpo", wrap=True)
            flab.set_hexpand(True)
            flab.set_valign(Gtk.Align.CENTER)
            fila.append(flab)
            fila.append(_boton(tx.LEXA_REPASO_DESHACER, "boton-vidrio",
                               lambda i=ca.get("id"): self._deshacer_aprendido(i)))
            ncard.append(fila)

        ocard = _tarjeta()
        ocab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        otit = _lab(tx.ULTIMAS_ORDENES, "titulo-seccion")
        otit.set_hexpand(True)
        ocab.append(otit)
        b_mas = Gtk.Button(label=tx.VER_MAS if not getattr(self, "_lexa_ver_mas", False) else tx.VER_MENOS)
        b_mas.add_css_class("boton-vidrio")
        b_mas.set_valign(Gtk.Align.CENTER)

        def alternar(*_a):
            self._lexa_ver_mas = not getattr(self, "_lexa_ver_mas", False)
            b_mas.set_label(tx.VER_MENOS if self._lexa_ver_mas else tx.VER_MAS)
            self._llenar_ordenes_lexa()

        b_mas.connect("clicked", alternar)
        _marcar_accion(b_mas, alternar)
        ocab.append(b_mas)
        ocard.append(ocab)
        chips = Gtk.FlowBox()
        chips.set_selection_mode(Gtk.SelectionMode.NONE)
        chips.set_homogeneous(False)
        chips.set_max_children_per_line(8)
        chips.set_column_spacing(6)
        chips.set_row_spacing(6)
        chips.set_focusable(False)
        self._lexa_chips = []
        for clave, lab in lexa.FILTROS:
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == (self._lexa_filtro or "todas"):
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_filtro_lexa(c))
            _marcar_accion(b, lambda c=clave: self._al_filtro_lexa(c))
            chips.append(b)
            self._lexa_chips.append((clave, b))
        ocard.append(chips)
        self._lexa_ordenes_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        ocard.append(self._lexa_ordenes_box)
        self._llenar_ordenes_lexa()
        ocard.set_hexpand(True)
        for w in (heroe, self._par(ocard, tops_box), self._par(ncard, jcard), mcard):
            root.append(w)
        if self._debe_animar() and not getattr(self, "_lexa_animada", False):
            self._lexa_animada = True
            self._entrada_bloques(root)
        self._graf_gasto = None
        self._graf_ordenes = None
        return self._scroll(root)

    def _deshacer_aprendido(self, cid):
        def trabajo():
            ok = lexa.repaso_deshacer(cid)
            GLib.idle_add(fin, ok)

        def fin(ok):
            self.aviso(tx.LISTO_DESHICE if ok else tx.NO_PUDE, check=ok)
            self._recargar()
            return False

        threading.Thread(target=trabajo, daemon=True).start()

    def _dialogo_ensenar(self, frase, boton=None, fila=None):
        dlg = Adw.AlertDialog(
            heading=tx.LEXA_ENSENAR_TIT,
            body=tx.LEXA_OYO.format(frase=frase),
        )
        entrada = Gtk.Entry()
        entrada.set_placeholder_text(tx.EJ_ABRI_YOUTUBE)
        entrada.set_activates_default(True)
        dlg.set_extra_child(entrada)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.LEXA_ENSENAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("ok")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            buena = entrada.get_text()
            if not buena.strip():
                self.aviso(tx.ESCRIBI_QUE_QUERIAS)
                return
            self.aviso(tx.PROBANDO_SEGUROS)
            if boton is not None:
                boton.set_sensitive(False)

            def work():
                ok, msg = lexa.ensenar(frase, buena)
                GLib.idle_add(fin, ok, msg)

            def fin(ok, msg):
                self.aviso(msg, check=ok)
                if boton is not None:
                    if ok and fila is not None:
                        self._animar(fila, 1.0, 0.0, 260, lambda v: fila.set_opacity(v))
                        GLib.timeout_add(300, lambda: fila.set_visible(False) or False)
                    else:
                        boton.set_sensitive(True)
                return False

            threading.Thread(target=work, daemon=True).start()

        dlg.choose(self, None, done)

    def _al_hablar_lexa(self):
        ok, motivo = lexa.iniciar_escucha()
        if ok:
            self.aviso(tx.LEXA_HABLAR, check=True)
            self._refrescar_estado_lexa()
        else:
            self.aviso(motivo or tx.NO_PUDE_ABRIR_LEXA)
    def _llenar_ordenes_lexa(self):
        box = getattr(self, "_lexa_ordenes_box", None)
        if box is None:
            return
        self._vaciar(box)
        filtro = self._lexa_filtro or "todas"
        ordenes = lexa.leer_ordenes(
            filtro=filtro, n=lexa.N_ORDENES if getattr(self, "_lexa_ver_mas", False) else 5)
        if not ordenes:
            box.append(_lab(
                tx.SIN_ORDENES_LOG
                if filtro == "todas" else tx.NOTAS_VACIO_FILTRO,
                "vacio", wrap=True,
            ))
            return
        for i, o in enumerate(ordenes):
            if i:
                box.append(_sep())
            fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            fila.set_margin_top(8)
            fila.set_margin_bottom(8)
            fila.set_hexpand(True)
            meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            punto_o = Gtk.Box()
            punto_o.add_css_class("punto-orden")
            punto_o.add_css_class("orden-" + {
                "OK": "local", "OK-APR": "aprendido", "OK-IA": "ia", "OK-CHARLA": "charla",
                "CHARLA": "charla", "NOMATCH": "fallo",
            }.get(o.get("tipo") or "", "fallo"))
            punto_o.set_valign(Gtk.Align.CENTER)
            punto_o.set_tooltip_text(lexa._etiqueta_tipo(o.get("tipo") or tx.GRABACIONES_SUB) or "Local")
            meta.append(punto_o)
            meta.append(_lab(o.get("fecha") or "", "meta"))
            rlab = _lab((o.get("resultado") or tx.GRABACIONES_SUB).removesuffix(tx.PUNTO_IA), "meta")
            rlab.set_hexpand(True)
            rlab.set_xalign(1)
            rlab.set_halign(Gtk.Align.FILL)
            rlab.set_ellipsize(Pango.EllipsizeMode.END)   # si no, un resultado largo ensancha todo el bloque
            rlab.set_tooltip_text(o.get("resultado") or "")
            meta.append(rlab)
            fila.append(meta)
            frase = o.get("frase") or ""
            if o.get("sensible") and "diciendo" in frase.lower():
                frase = frase.split("diciendo", 1)[0].strip()
            fila.append(_lab(frase, "cuerpo", wrap=True, lineas=2))
            box.append(fila)
            if self._debe_animar() and i < 12:
                fila.set_opacity(0.0)
                GLib.timeout_add(
                    40 + 32 * i,
                    lambda f=fila: (f.add_css_class("item-entra"), f.set_opacity(1.0), False)[-1],
                )

    def _al_filtro_lexa(self, clave):
        self._lexa_filtro = clave or "todas"
        for c, b in getattr(self, "_lexa_chips", []) or []:
            if c == self._lexa_filtro:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        self._llenar_ordenes_lexa()

    def _al_abrir_log(self):
        r = lexa.abrir_log()
        if r:
            self.aviso(tx.LOG_LEXA, check=True)
        else:
            self.aviso(tx.NO_PUDE_ABRIR_LOG)

    def _al_modo_charla(self):
        cmd = lexa.modo_charla_cmd()
        if cmd is None:
            self.aviso(lexa.modo_charla_motivo() or tx.CHARLA_NO_INSTALADO)
            return
        try:
            import subprocess
            subprocess.Popen(
                [str(cmd)],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as err:
            self.aviso(error_humano(err) if str(err) else tx.NO_PUDE_ABRIR_CHARLA)
            return
        self.aviso(tx.MODO_CHARLA)

    def _pag_grabaciones(self):
        """Grabaciones: tarjeta de grabar + lista (Todas/Llamadas/Clases) + detalle."""
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.set_hexpand(True)
        root.set_vexpand(True)

        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        cuerpo.add_css_class("pagina")
        cuerpo.append(self._cabecera_pagina("grabaciones", tx.GRABACIONES_SUB))

        heroe = _tarjeta()
        heroe.add_css_class("tarjeta-grabar")
        heroe.set_hexpand(True)
        # Sin recorte: con overflow HIDDEN (de _tarjeta) GTK dibuja la fila ~8 px más arriba y la tarjeta queda torcida.
        try:
            heroe.set_overflow(Gtk.Overflow.VISIBLE)
        except AttributeError:
            pass
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        fila.set_hexpand(True)
        fila.set_valign(Gtk.Align.CENTER)

        ico_wrap = Gtk.Box()
        ico_wrap.add_css_class("ico-grabar-mic")
        ico_wrap.set_valign(Gtk.Align.CENTER)
        ico_wrap.set_halign(Gtk.Align.CENTER)
        ico_wrap.set_size_request(px(40), px(40))
        ico_wrap.set_homogeneous(True)
        ico_wrap.set_hexpand(False)
        ico = Gtk.Image.new_from_icon_name("audio-input-microphone-symbolic")
        ico.set_pixel_size(px(18))
        ico.set_halign(Gtk.Align.CENTER)
        ico.set_valign(Gtk.Align.CENTER)
        ico_wrap.append(ico)
        fila.append(ico_wrap)

        col_txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col_txt.set_hexpand(True)
        col_txt.set_valign(Gtk.Align.CENTER)
        col_txt.set_size_request(0, -1)
        tit = _lab(tx.GRABAR_TIT, "grabar-tit")
        self._lab_grab_tiempo = tit
        col_txt.append(tit)
        sub = _lab(tx.GRABAR_SUB, "grabar-sub", wrap=True, lineas=1)
        self._lab_grab_sub = sub
        col_txt.append(sub)
        nivel_fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        nivel_fila.add_css_class("nivel-audio")
        nivel_fila.set_hexpand(True)
        nivel_fila.set_valign(Gtk.Align.CENTER)
        lleno = Gtk.Box()
        lleno.add_css_class("nivel-audio-lleno")
        lleno.set_size_request(0, -1)
        self._barra_nivel = lleno
        nivel_fila.append(lleno)
        nivel_fila.set_visible(False)
        self._nivel_fila = nivel_fila
        col_txt.append(nivel_fila)
        fila.append(col_txt)

        btn = self._boton_grabar()
        try:
            btn.add_css_class("boton-grande")
        except Exception:
            pass
        fila.append(btn)
        heroe.append(fila)
        cuerpo.append(heroe)

        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        split.set_hexpand(True)
        split.set_vexpand(True)

        aside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        aside.add_css_class("lado-llamadas")
        aside.set_size_request(px(300), -1)
        aside.set_hexpand(False)
        try:
            aside.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass

        self._grab_chips = []
        self._grab_filtro = "todas"

        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.NOTAS_BUSCAR)
        busca.set_text(self._llamada_q)
        busca.connect("search-changed", self._al_buscar_llamada)
        busca.connect("activate", lambda *_: self._flush_busca_llamada())
        aside.append(busca)
        self._lista_llamadas = Gtk.ListBox()
        self._lista_llamadas.add_css_class("lista-llamadas")
        self._lista_llamadas.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._lista_llamadas.set_vexpand(True)
        self._lista_llamadas.connect("row-selected", self._al_sel_llamada)
        lista_sw = Gtk.ScrolledWindow()
        lista_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        lista_sw.set_hexpand(True)
        lista_sw.set_vexpand(True)
        lista_sw.set_min_content_height(px(120))
        lista_sw.set_child(self._lista_llamadas)
        aside.append(lista_sw)

        self._llamadas_detalle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._llamadas_detalle.add_css_class("detalle-notas")
        self._llamadas_detalle.set_hexpand(True)
        self._llamadas_detalle.set_vexpand(True)

        self._modo_lista = "grabaciones"
        self._llenar_lista_llamadas()
        self._llenar_detalle_llamada()

        split.append(aside)
        det_sw = Gtk.ScrolledWindow()
        det_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        det_sw.set_hexpand(True)
        det_sw.set_vexpand(True)
        det_sw.add_css_class("detalle-notas")
        det_sw.set_child(self._llamadas_detalle)
        split.append(det_sw)

        # Ventana de menos de ~1000 px: la lista de grabaciones va arriba y el detalle abajo.
        estado_ap = {"apilado": None}

        def _acomodar(_w, _clock):
            ancho = int(self.get_width() or 0)
            if ancho <= 0:
                return GLib.SOURCE_CONTINUE
            apilar = ancho < 1000
            if apilar != estado_ap["apilado"]:
                estado_ap["apilado"] = apilar
                if apilar:
                    split.set_orientation(Gtk.Orientation.VERTICAL)
                    aside.set_size_request(-1, px(260))
                    aside.set_hexpand(True)
                    aside.set_vexpand(False)
                else:
                    split.set_orientation(Gtk.Orientation.HORIZONTAL)
                    aside.set_size_request(px(300), -1)
                    aside.set_hexpand(False)
            return GLib.SOURCE_CONTINUE

        split.add_tick_callback(_acomodar)
        cuerpo.append(split)
        root.append(cuerpo)
        return root

    def _al_filtro_grab(self, clave):
        self._grab_filtro = clave or "todas"
        self._sync_filtro_grab_ui()

    def _sync_filtro_grab_ui(self):
        """Aplica chips + lista al filtro actual (p. ej. al abrir vía llamadas/notas)."""
        if getattr(self, "_lista_llamadas", None) is None:
            return
        for c, b in getattr(self, "_grab_chips", []) or []:
            if c == (self._grab_filtro or "todas"):
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        self._llenar_lista_llamadas()
        self._llenar_detalle_llamada()

    def _visibles_llamadas(self):
        override = getattr(self, "_visibles_override", None)
        if callable(override):
            return override()
        f = getattr(self, "_grab_filtro", None) or "todas"
        q = self._llamada_q
        if f in ("todas", "", "all"):
            return llamadas.listar(q, tipo="")
        if f in ("llamadas", "llamada"):
            # Llamadas = todo lo que no es Clase
            return llamadas.listar(q, tipo="llamadas")
        if f in ("clases", "clase"):
            return llamadas.listar(q, tipo="clases")
        return llamadas.listar(q, tipo="")

    def _llenar_lista_llamadas(self):
        card = self._lista_llamadas
        if card is None:
            return
        hijo = card.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            card.remove(hijo)
            hijo = nxt
        visibles = self._visibles_llamadas()
        if not visibles:
            row = Gtk.ListBoxRow()
            row.set_sensitive(False)
            box = Gtk.Box()
            box.add_css_class("fila-llamada")
            f = getattr(self, "_grab_filtro", None) or "todas"
            msg = tx.NOTAS_VACIO_FILTRO if f != "todas" else tx.GRABACIONES_VACIO
            box.append(_lab(msg, "vacio", wrap=True))
            row.set_child(box)
            card.append(row)
            self._llamada_sel = None
            return
        ids = {c["id"] for c in visibles}
        if self._llamada_sel not in ids:
            self._llamada_sel = visibles[0]["id"]
        primera = not self._ids_llamadas_vistos
        grupo_prev = None
        for c in visibles:
            g = grupo_dia(c.get("fecha"))
            if g != grupo_prev:
                grupo_prev = g
                hrow = Gtk.ListBoxRow()
                hrow.set_selectable(False)
                hrow.set_activatable(False)
                hrow.set_sensitive(False)
                hrow.add_css_class("grupo-header")
                hbox = Gtk.Box()
                hbox.add_css_class("fila-llamada")
                hbox.append(_lab(g, "grupo-dia"))
                hrow.set_child(hbox)
                card.append(hrow)
            row = Gtk.ListBoxRow()
            row.lid = c["id"]
            if (not primera) and c["id"] not in self._ids_llamadas_vistos:
                row.add_css_class("item-entra")
            self._ids_llamadas_vistos.add(c["id"])
            try:
                row.set_cursor_from_name("pointer")
            except Exception:
                pass
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.add_css_class("fila-llamada")
            box.set_valign(Gtk.Align.CENTER)
            ico_wrap = Gtk.Box()
            ico_wrap.add_css_class("ico-tipo-grab")
            ico_wrap.set_valign(Gtk.Align.CENTER)
            ico_wrap.set_halign(Gtk.Align.CENTER)
            ico_wrap.set_size_request(px(32), px(32))
            es_clase = (c.get("tipo") or "") == "clase"
            ico = Gtk.Image.new_from_icon_name(
                "call-start-symbolic"
            )
            ico.set_pixel_size(px(16))
            ico.set_halign(Gtk.Align.CENTER)
            ico.set_valign(Gtk.Align.CENTER)
            # homogeneous: el ícono llena el círculo y halign lo centra, sin expandir la fila.
            ico_wrap.set_homogeneous(True)
            ico_wrap.set_hexpand(False)
            ico_wrap.append(ico)
            box.append(ico_wrap)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            col.set_valign(Gtk.Align.CENTER)
            col.set_size_request(0, -1)
            col.append(_lab(c["titulo"], "fila-titulo", wrap=True, lineas=1))
            prev = (c.get("subtitulo") or "").strip()
            if prev:
                col.append(_lab(prev, "fila-preview", wrap=True, lineas=1))
            hora = formatear_hora(c.get("fecha"))
            dur = formatear_duracion(c.get("duracion"))
            meta_txt = f"{hora} · {dur}" if dur else hora
            col.append(_lab(meta_txt, "fila-meta", wrap=True, lineas=1))
            box.append(col)
            row.set_child(box)
            card.append(row)
            if c["id"] == self._llamada_sel:
                card.select_row(row)

    def _al_buscar_llamada(self, entry):
        self._llamada_q = entry.get_text() or ""
        if self._llamada_tid:
            GLib.source_remove(self._llamada_tid)
        self._llamada_tid = GLib.timeout_add(BUSCA_MS, self._flush_busca_llamada)

    def _flush_busca_llamada(self):
        self._llamada_tid = 0
        self._llenar_lista_llamadas()
        self._llenar_detalle_llamada()
        return False

    def _al_sel_llamada(self, _lista, row):
        if row is None or not hasattr(row, "lid"):
            return
        if row.lid == self._llamada_sel:
            return
        self._llamada_sel = row.lid
        self._llenar_detalle_llamada()

    def _vaciar(self, box):
        hijo = box.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            box.remove(hijo)
            hijo = nxt

    def _check_tarea(self, hecha, tid):
        btn = Gtk.Button()
        btn.add_css_class("check-boton")
        if hecha:
            btn.add_css_class("hecho")
        btn.set_valign(Gtk.Align.CENTER)
        btn.set_can_focus(True)
        try:
            btn.set_cursor_from_name("pointer")
        except Exception:
            pass
        if hecha:
            ok = Gtk.Image.new_from_icon_name("object-select-symbolic")
            ok.set_pixel_size(px(14))
            ok.add_css_class("check-ok")
            ok.set_halign(Gtk.Align.CENTER)
            ok.set_valign(Gtk.Align.CENTER)
            btn.set_child(ok)
        btn.connect("clicked", lambda *_a, i=tid, h=hecha: self._toggle_tarea(i, not h))
        _marcar_accion(btn, lambda i=tid, h=hecha: self._toggle_tarea(i, not h))
        return btn

    def _toggle_tarea(self, tid, hecha):
        s = str(tid or "")
        uid = s if s.startswith(("t:", "l:")) else f"t:{s}"
        if hecha and str(uid).startswith("t:"):
            _o, tid_n = tareas.partir_uid(uid)
            d = tareas.obtener(tid_n) if tid_n is not None else None
            if d and (d.get("rrule") or "").strip():
                self._preguntar_serie(uid)
                return
        if s.startswith("t:") or s.startswith("l:"):
            tareas.marcar(s, hecha)
        else:
            llamadas.marcar_tarea(tid, hecha)
        if self._pagina in ("inicio", "agenda"):
            self._recargar()
            return
        if getattr(self, "_llamadas_detalle", None) is not None:
            self._llenar_detalle_llamada()
            self._llenar_lista_llamadas()

    def _preguntar_serie(self, uid):
        dlg = Adw.AlertDialog(
            heading=tx.TAREAS_SERIE_TIT,
            body=tx.TAREAS_SERIE_BODY,
        )
        dlg.add_response("esta", tx.TAREAS_COMPLETAR_ESTA)
        dlg.add_response("detener", tx.TAREAS_DETENER_SERIE)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.set_response_appearance("esta", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("esta")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r == "esta":
                tareas.marcar(uid, True, serie="esta")
            elif r == "detener":
                tareas.marcar(uid, True, serie="detener")
            else:
                return
            self._recargar()

        dlg.choose(self, None, done)

    def _vacio_amigable(self, titulo, sub=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.add_css_class("vacio-amigable")
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        box.set_hexpand(True)
        box.set_vexpand(True)
        box.append(esfera(Gtk, px(48)))
        tit = _lab(titulo, "vacio-tit")
        try:
            tit.set_halign(Gtk.Align.CENTER)
        except Exception:
            pass
        box.append(tit)
        if sub:
            s = _lab(sub, "vacio", wrap=True)
            try:
                s.set_halign(Gtk.Align.CENTER)
            except Exception:
                pass
            box.append(s)
        return box

    def _md_box(self, texto):
        """Renderiza markdown simple en bloques con encabezado pequeño."""
        out = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        out.set_hexpand(True)
        out.add_css_class("notas-lexa-bloques")
        bruto = (texto or "").strip()
        if not bruto:
            out.append(_lab(tx.SIN_RESUMEN, "vacio", wrap=True))
            return out
        bloque = None
        cuerpo = None

        def _nuevo_bloque(titulo):
            nonlocal bloque, cuerpo
            bloque = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            bloque.add_css_class("bloque-md")
            bloque.set_hexpand(True)
            if titulo:
                lab = Gtk.Label()
                lab.set_markup(markdown_a_pango(titulo))
                lab.add_css_class("md-h2")
                lab.set_xalign(0)
                lab.set_wrap(True)
                bloque.append(lab)
            cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            cuerpo.add_css_class("bloque-md-cuerpo")
            cuerpo.set_hexpand(True)
            bloque.append(cuerpo)
            out.append(bloque)

        for cruda in bruto.splitlines():
            linea = cruda.rstrip()
            if not linea.strip():
                continue
            s = linea.strip()
            if s.startswith("## "):
                _nuevo_bloque(s[3:])
                continue
            if s.startswith("# "):
                _nuevo_bloque(s[2:])
                continue
            if cuerpo is None:
                _nuevo_bloque("")
            if s.startswith("- ") or s.startswith("* "):
                lab = Gtk.Label()
                lab.set_markup("• " + markdown_a_pango(s[2:]))
                lab.add_css_class("md-li")
                lab.set_xalign(0)
                lab.set_wrap(True)
                cuerpo.append(lab)
                continue
            lab = Gtk.Label()
            lab.set_markup(markdown_a_pango(s))
            lab.add_css_class("md-p")
            lab.set_xalign(0)
            lab.set_wrap(True)
            cuerpo.append(lab)
        return out

    def _item_menu_plano(self, pop, icono, lab, fn, peligro=False):
        b = Gtk.Button()
        b.add_css_class("item-menu")
        if peligro:
            b.add_css_class("item-menu-peligro")
        b.set_hexpand(True)
        try:
            b.set_cursor_from_name("pointer")
        except Exception:
            pass
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.set_hexpand(True)
        if icono:
            img = Gtk.Image.new_from_icon_name(icono)
            img.set_pixel_size(16)
            img.set_valign(Gtk.Align.CENTER)
            fila.append(img)
        txt = Gtk.Label(label=lab, xalign=0)
        txt.set_hexpand(True)
        txt.set_xalign(0)
        if peligro:
            txt.add_css_class("menu-peligro")
        fila.append(txt)
        b.set_child(fila)
        b.connect("clicked", lambda *_a, p=pop, f=fn: (p.popdown(), f()))
        _marcar_accion(b, fn)
        return b

    def _boton_con_lista(self, icono, texto, opciones):
        """Botón común con su lista debajo: no se encima con nada. opciones = [(icono, texto, fn, peligro)]."""
        pop = Gtk.Popover()
        pop.add_css_class("menu")
        pop.add_css_class("menu-plano")
        pop.set_has_arrow(False)
        pop.set_position(Gtk.PositionType.BOTTOM)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for ic, lab, fn, peligro in opciones:
            col.append(self._item_menu_plano(pop, ic, lab, fn, peligro=peligro))
        pop.set_child(col)
        def abrir():
            if not b.get_mapped():
                return
            if pop.get_parent() is None:
                pop.set_parent(b)
            pop.popup()

        def soltar(*_a):
            # "unrealize" y no "destroy": destroy corre dentro del recolector de Python y lo rompe.
            if pop.get_parent() is not None:
                pop.unparent()

        b = _boton(texto, "boton-vidrio", abrir)
        if not texto:
            b.set_icon_name(icono)
        b.connect("unrealize", soltar)
        return b

    def _pintar_puntos(self, lid):
        caja = getattr(self, "_puntos_box", None)
        texto = getattr(self, "_puntos_txt", {}).get(lid)
        if caja is None or not texto:
            return
        self._vaciar(caja)
        caja.append(_lab(tx.NOTAS_MENU_PUNTOS, "titulo-seccion"))
        caja.append(self._md_box(texto))
        caja.set_visible(True)

    def _al_puntos_clave(self, lid):
        """Sin ventana ni pasos: los puntos aparecen debajo del resumen y se pagan una sola vez."""
        self._puntos_txt = getattr(self, "_puntos_txt", {})
        if lid in self._puntos_txt:
            self._pintar_puntos(lid)
            return
        d = llamadas.obtener(lid)
        from flow_lexa import transcribir as tr
        texto = tr.como_texto((d or {}).get("transcripcion")) or ""
        if not texto.strip():
            self.aviso(tx.GRAB_SIN_TRANS)
            return
        self.aviso(tx.ARMANDO_PUNTOS)

        def trabajo():
            r = resumen.resumir_texto(texto, tipo="puntos", confirmar_usd=True)

            def listo():
                if r.get("ok") and r.get("texto"):
                    self._puntos_txt[lid] = r["texto"]
                    if self._llamada_sel == lid:
                        self._pintar_puntos(lid)
                else:
                    self.aviso(r.get("aviso") or tx.NO_PUDE_PUNTOS)
                return False

            GLib.idle_add(listo)

        threading.Thread(target=trabajo, daemon=True).start()

    def _acciones_nota(self, c, est_c, tiene_resumen=False):
        """A la vista: puntos clave y descargar. En los tres puntos: resumir, cerebro y borrar."""
        lid = c["id"]
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.set_halign(Gtk.Align.END)
        fila.set_valign(Gtk.Align.CENTER)
        fila.append(_boton(
            tx.NOTAS_MENU_PUNTOS, "boton-vidrio",
            lambda: self._al_puntos_clave(lid),
        ))
        guardar = lambda f: self._aviso_export(exportar.exportar_llamada(lid, formato=f))
        fila.append(self._boton_con_lista("document-save-symbolic", tx.DESCARGAR, [
            ("document-save-symbolic", lab, lambda f=fmt: guardar(f), False)
            for lab, fmt in (("PDF", "pdf"), (tx.FMT_DOCX, "docx"), ("Markdown", "md"),
                             (tx.SOLO_TRANS_TXT, "transcripcion"))
        ]))
        mas = []
        if tiene_resumen:
            mas.append(("view-refresh-symbolic", tx.NOTAS_RERESUMIR,
                        lambda: self._al_reresumir(lid, None), False))
        if not paths.cerebro_activo():
            pass
        elif est_c.get("enviado"):
            mas.append(("view-refresh-symbolic", tx.NOTAS_MENU_ACTUALIZAR,
                        lambda: self._al_cerebro(lid, actualizar=True), False))
            mas.append(("list-remove-symbolic", tx.NOTAS_MENU_QUITAR,
                        lambda: self._al_quitar_cerebro(lid), True))
        else:
            mas.append(("document-send-symbolic", tx.NOTAS_MENU_CEREBRO,
                        lambda: self._al_cerebro(lid), False))
        mas.append(("user-trash-symbolic", tx.NOTAS_MENU_BORRAR,
                    lambda t=c["titulo"]: self._confirmar_borrar_llamada(lid, t), True))
        puntos = self._boton_con_lista("view-more-horizontal-symbolic", "", mas)
        fila.append(puntos)
        return fila

    def _programar_mis_notas(self, lid, buf):
        self._mis_notas_lid = lid
        if self._mis_notas_tid:
            GLib.source_remove(self._mis_notas_tid)
        self._mis_notas_tid = GLib.timeout_add(
            500, self._flush_mis_notas, lid, buf,
        )

    def _flush_mis_notas(self, lid, buf):
        self._mis_notas_tid = 0
        inicio = buf.get_start_iter()
        fin = buf.get_end_iter()
        texto = buf.get_text(inicio, fin, True)
        llamadas.guardar_mis_notas(lid, texto)
        return False

    def _programar_titulo(self, lid, entry):
        if self._titulo_tid:
            GLib.source_remove(self._titulo_tid)
        self._titulo_tid = GLib.timeout_add(
            400, self._flush_titulo, lid, entry,
        )

    def _flush_titulo(self, lid, entry):
        self._titulo_tid = 0
        llamadas.actualizar_titulo(lid, entry.get_text() or "")
        self._llenar_lista_llamadas()
        return False

    def _llenar_detalle_llamada(self):
        box = self._llamadas_detalle
        self._vaciar(box)
        box.set_spacing(0)
        box.add_css_class("detalle-notas")
        box.remove_css_class("pagina")

        c = llamadas.obtener(self._llamada_sel) if self._llamada_sel else None
        if c is None:
            box.append(self._vacio_amigable(tx.NOTAS_VACIO_DETALLE))
            return

        doc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        doc.add_css_class("doc-notas")
        doc.set_hexpand(True)

        tit = Gtk.Entry()
        tit.add_css_class("titulo-doc")
        tit.set_text(c.get("titulo") or "")
        tit.set_hexpand(True)
        tit.connect(
            "changed",
            lambda e, i=c["id"]: self._programar_titulo(i, e),
        )
        tit.set_valign(Gtk.Align.CENTER)
        fila_tit = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        fila_tit.append(tit)
        doc.append(fila_tit)

        meta = (
            f"{cuando_relativo(c.get('fecha'))} · "
            f"{formatear_duracion(c.get('duracion'))}"
        )
        meta_b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        meta_b.add_css_class("meta-doc")
        meta_b.append(_lab(meta, "fecha-saludo", wrap=True))
        doc.append(meta_b)

        estado = c.get("estado") or ""
        from flow_lexa.transcribir import texto_progreso
        segs = c.get("transcripcion") or []
        txt_r = (c.get("resumen") or "").strip()
        sin_voz = (
            not segs
            and estado not in ("transcribiendo", "resumiendo", "interrumpida")
            and txt_r in ("", resumen.AVISO_SIN_VOZ)
            and not (c.get("mis_notas") or "").strip()
        ) or txt_r == resumen.AVISO_SIN_VOZ
        tiene_resumen = bool(txt_r) and txt_r != resumen.AVISO_SIN_VOZ and not sin_voz
        en_proceso = estado in ("transcribiendo", "resumiendo")

        # Nota escrita: enlace chico debajo del título (no botón grande).
        mis = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        mis.add_css_class("seccion-doc")
        mis.add_css_class("seccion-mis-notas")
        tiene_mis = bool((c.get("mis_notas") or "").strip())
        tit_mis = _lab(tx.NOTAS_MIS, "titulo-seccion")
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        try:
            view.set_placeholder_text(tx.NOTAS_MIS_PLACEHOLDER)
        except Exception:
            pass
        buf = view.get_buffer()
        buf.set_text(c.get("mis_notas") or "")
        self._mis_notas_buf = buf
        buf.connect(
            "changed",
            lambda b, i=c["id"]: self._programar_mis_notas(i, b),
        )
        caja = _caja_texto(view, alto=120)
        caja.add_css_class("caja-mis-notas")

        def _abrir_mis():
            btn_mis.set_visible(False)
            tit_mis.set_visible(True)
            caja.set_visible(True)
            try:
                view.grab_focus()
            except Exception:
                pass

        btn_mis = Gtk.Button()
        btn_mis.add_css_class("enlace-nota")
        btn_mis.set_halign(Gtk.Align.START)
        try:
            btn_mis.set_cursor_from_name("pointer")
        except Exception:
            pass
        fila_enlace = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila_enlace.set_valign(Gtk.Align.CENTER)
        lap = Gtk.Image.new_from_icon_name("document-edit-symbolic")
        lap.set_pixel_size(px(14))
        fila_enlace.append(lap)
        fila_enlace.append(_lab(tx.NOTAS_AGREGAR_ESCRITA, "enlace-nota-txt"))
        btn_mis.set_child(fila_enlace)
        btn_mis.connect("clicked", lambda *_: _abrir_mis())
        _marcar_accion(btn_mis, _abrir_mis)
        mis.append(btn_mis)
        mis.append(tit_mis)
        mis.append(caja)
        if tiene_mis:
            btn_mis.set_visible(False)
        else:
            tit_mis.set_visible(False)
            caja.set_visible(False)
        doc.append(mis)

        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        barra.add_css_class("barra-doc")
        barra.set_valign(Gtk.Align.CENTER)
        if not tiene_resumen and not en_proceso and not sin_voz:
            barra.append(_boton(
                tx.NOTAS_RESUMIR, "boton-principal",
                lambda i=c["id"]: self._al_reresumir(i, None),
            ))
        est_c = llamadas.estado_cerebro(c["id"])
        fila_tit.append(self._acciones_nota(c, est_c, tiene_resumen=tiene_resumen))
        if barra.get_first_child() is not None:
            doc.append(barra)

        if est_c.get("enviado"):
            fecha_c = est_c.get("fecha") or ""
            doc.append(_lab(
                tx.ENVIADO_CEREBRO_FECHA.format(fecha=fecha_c) if fecha_c
                else tx.ENVIADO_CEREBRO,
                "cerebro-ok", wrap=True,
            ))

        lex = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        lex.add_css_class("seccion-doc")
        lex.add_css_class("seccion-lexa")
        rcab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        rcab.append(esfera(Gtk, px(20)))
        rcab.append(_lab(tx.NOTAS_LEXA, "titulo-seccion"))
        lex.append(rcab)

        if sin_voz:
            vac = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            vac.add_css_class("panel-sin-voz")
            vac.set_halign(Gtk.Align.CENTER)
            vac.set_valign(Gtk.Align.CENTER)
            vac.set_hexpand(True)
            vac.append(self._vacio_amigable(
                tx.NOTAS_SIN_VOZ, sub=tx.NOTAS_SIN_VOZ_AYUDA,
            ))
            btn_nv = _boton(
                tx.NOTAS_PROCESAR_NUEVO, "boton-principal",
                lambda i=c["id"]: self._al_procesar_incompleta(i),
            )
            btn_nv.set_halign(Gtk.Align.CENTER)
            vac.append(btn_nv)
            lex.append(vac)
        elif estado == "transcribiendo":
            lex.append(self._bloque_estado(texto_progreso() or tx.TRANSCRIBIENDO))
        elif estado == "resumiendo":
            lex.append(self._bloque_estado(
                texto_progreso() or tx.LEXA_RESUMIENDO
            ))
        elif estado == "interrumpida":
            lex.append(_lab(
                c.get("resumen") or tx.GRAB_CORTADA,
                "cuerpo", wrap=True,
            ))
            lex.append(_boton(
                tx.NOTAS_PROCESAR_NUEVO, "boton-principal",
                lambda i=c["id"]: self._al_procesar_incompleta(i),
            ))
        else:
            lex.append(self._md_box(txt_r))
        doc.append(lex)
        self._puntos_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._puntos_box.add_css_class("seccion-doc")
        self._puntos_box.set_visible(False)
        doc.append(self._puntos_box)
        self._pintar_puntos(c["id"])

        tareas_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        tareas_box.add_css_class("seccion-doc")
        tareas_box.append(_lab(tx.HOY_TAREAS, "titulo-seccion"))
        if not c.get("tareas"):
            if not sin_voz:
                tareas_box.append(_lab(tx.NOTAS_SIN_TAREAS, "vacio", wrap=True))
        else:
            for t in c.get("tareas") or []:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(4)
                fila.set_valign(Gtk.Align.START)
                hecho = bool(t.get("hecha"))
                fila.append(self._check_tarea(hecho, t["id"]))
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(
                    t.get("texto") or "",
                    "hecho" if hecho else "cuerpo",
                    wrap=True,
                ))
                if t.get("responsable"):
                    col.append(self._badge_responsable(t.get("responsable")))
                fila.append(col)
                tareas_box.append(fila)
        if c.get("tareas") or not sin_voz:
            doc.append(tareas_box)

        trans_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        trans_inner.add_css_class("seccion-doc")
        tcab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ttit = _lab(tx.NOTAS_TRANS_TIT, "titulo-seccion")
        ttit.set_hexpand(True)
        tcab.append(ttit)
        trans_inner.append(tcab)
        grupos = hablantes.agrupar_intervenciones(segs)
        self._trans_grupos = grupos
        self._trans_filas = []
        self._trans_cuerpos = []
        self._trans_hits = []
        self._trans_hit_i = None
        if estado == "transcribiendo":
            trans_inner.append(self._bloque_estado(
                texto_progreso() or tx.TRANSCRIBIENDO
            ))
            self._trans_busca = None
            self._trans_scroll = None
        elif not segs:
            self._trans_busca = None
            self._trans_scroll = None
        else:
            tcab.append(_boton(
                tx.NOTAS_COPIAR_TRANS, "boton-vidrio",
                lambda s=segs: self._copiar(hablantes.transcripcion_plana(s)),
            ))
            self._trans_busca = None
            self._trans_scroll = None
            for g in grupos:
                fila, cuerpo = self._fila_intervencion(g)
                trans_inner.append(fila)
                self._trans_filas.append(fila)
                self._trans_cuerpos.append(cuerpo)
        if segs or estado == "transcribiendo":
            doc.append(trans_inner)

        box.append(doc)
        self._cols_llamada = None

    def _bloque_estado(self, texto):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.add_css_class("estado-anillo")
        box.set_halign(Gtk.Align.START)
        box.append(anillo_progreso(
            Gtk, GLib, tam=px(36),
            reducir=not self._debe_animar(),
            visible_fn=lambda: self.get_mapped() and self.is_visible(),
        ))
        lab = _lab(texto, "estado-anillo")
        lab.set_valign(Gtk.Align.CENTER)
        box.append(lab)
        return box

    def _al_ancho_cols(self, cols, *_a):
        w = int(cols.get_width() or 0)
        if w <= 1:
            return
        if w < 640:
            cols.set_orientation(Gtk.Orientation.VERTICAL)
            cols.set_homogeneous(False)
        else:
            cols.set_orientation(Gtk.Orientation.HORIZONTAL)
            cols.set_homogeneous(True)

    def _badge_responsable(self, nombre):
        colh = hablantes.color_hablante(nombre)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila.set_halign(Gtk.Align.START)
        lab = _lab(nombre, "quien-habla")
        lab.add_css_class(colh["clase"])
        fila.append(lab)
        return fila

    def _fila_intervencion(self, g):
        colh = hablantes.color_hablante(g.get("quien") or "")
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.add_css_class("intervencion")
        fila.add_css_class(colh["clase"])
        fila.set_hexpand(True)
        barra = Gtk.Box()
        barra.add_css_class("barra-habla")
        barra.add_css_class(colh["clase"])
        barra.set_valign(Gtk.Align.FILL)
        fila.append(barra)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        quien = _lab(g.get("quien") or "", "quien-habla")
        quien.add_css_class(colh["clase"])
        quien.set_hexpand(True)
        cabeza.append(quien)
        if g.get("marca"):
            mb = Gtk.Button(label=g.get("marca"))
            mb.add_css_class("chip")
            try:
                mb.set_cursor_from_name("pointer")
            except Exception:
                pass
            mb.connect("clicked", lambda *_a, m=g.get("marca"): self._saltar_marca(m))
            _marcar_accion(mb, lambda m=g.get("marca"): self._saltar_marca(m))
            cabeza.append(mb)
        col.append(cabeza)
        cuerpo = _lab(g.get("texto") or "", "cuerpo", wrap=True)
        col.append(cuerpo)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        acc.set_halign(Gtk.Align.END)
        acc.append(_boton(tx.BTN_COPIAR, "boton-vidrio",
                          lambda t=g.get("texto") or "": self._copiar(t)))
        col.append(acc)
        fila.append(col)
        return fila, cuerpo

    def _al_busca_trans(self, entry):
        q = (entry.get_text() or "").strip()
        hits = []
        for i, g in enumerate(getattr(self, "_trans_grupos", None) or []):
            texto = g.get("texto") or ""
            for a, z in hablantes.coincidencias(texto, q):
                hits.append((i, a, z))
        self._trans_hits = hits
        self._trans_hit_i = 0 if hits else None
        self._pintar_hits_trans()
        if hits:
            self._scroll_trans_a(hits[0][0])

    def _pintar_hits_trans(self):
        hits = getattr(self, "_trans_hits", None) or []
        activo = self._trans_hit_i
        por_fila = {}
        for n, (i, a, z) in enumerate(hits):
            por_fila.setdefault(i, []).append((a, z, n))
        for i, cuerpo in enumerate(getattr(self, "_trans_cuerpos", None) or []):
            pares = por_fila.get(i) or []
            local = [(a, z) for a, z, _n in pares]
            act = None
            if activo is not None:
                for k, (_a, _z, n) in enumerate(pares):
                    if n == activo:
                        act = k
                        break
            if hasattr(cuerpo, "set_hits"):
                cuerpo.set_hits(local, activo=act)
        filas = getattr(self, "_trans_filas", None) or []
        for i, fila in enumerate(filas):
            if fila is None:
                continue
            if activo is not None and hits and hits[activo][0] == i:
                fila.add_css_class("busca-fila")
            else:
                fila.remove_css_class("busca-fila")

    def _trans_siguiente(self, direccion=1):
        hits = getattr(self, "_trans_hits", None) or []
        if not hits:
            return
        self._trans_hit_i = hablantes.siguiente_hit(hits, self._trans_hit_i, direccion)
        self._pintar_hits_trans()
        i = hits[self._trans_hit_i][0]
        self._scroll_trans_a(i)

    def _saltar_marca(self, marca):
        idx = hablantes.indice_marca(getattr(self, "_trans_grupos", None) or [], marca)
        if idx is None:
            self.aviso(tx.NO_MARCA_TIEMPO)
            return
        self._scroll_trans_a(idx)

    def _scroll_trans_a(self, idx):
        filas = getattr(self, "_trans_filas", None) or []
        scroll = getattr(self, "_trans_scroll", None)
        if scroll is None or not (0 <= idx < len(filas)):
            return
        w = filas[idx]
        parent = getattr(self, "_trans_inner", None) or scroll.get_child()
        try:
            bounds = w.compute_bounds(parent)
            if isinstance(bounds, tuple):
                ok, rect = bounds
                if not ok:
                    return
            else:
                rect = bounds
            if rect is None:
                return
            adj = scroll.get_vadjustment()
            y = float(rect.get_y()) if hasattr(rect, "get_y") else 0.0
            adj.set_value(max(0, y - 8))
        except Exception:
            pass
        for i, fila in enumerate(filas):
            if i == idx:
                fila.add_css_class("busca-fila")
            else:
                fila.remove_css_class("busca-fila")

    def _al_cerebro(self, lid, actualizar=False):
        if ajustes.confirmar_cerebro():
            self._confirmar_cerebro(lid, actualizar=actualizar)
            return
        self._enviar_cerebro(lid, actualizar=actualizar)

    def _confirmar_cerebro(self, lid, actualizar=False):
        preview = llamadas.nota_cerebro(lid) or ""
        dlg = Adw.AlertDialog(
            heading=tx.NOTAS_MENU_ACTUALIZAR if actualizar else tx.NOTAS_MENU_CEREBRO,
            body=tx.VISTA_PREVIA_CEREBRO,
        )
        view = Gtk.TextView()
        view.set_editable(False)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(preview)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(px(180))
        sw.set_max_content_height(px(320))
        sw.set_child(view)
        dlg.set_extra_child(sw)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.ACTUALIZAR if actualizar else tx.ENVIAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            self._enviar_cerebro(lid, actualizar=actualizar)

        dlg.choose(self, None, done)

    def _enviar_cerebro(self, lid, actualizar=False):
        dest = llamadas.enviar_cerebro(lid, actualizar=actualizar)
        if dest is None:
            self.aviso(tx.NO_PUDE_ESCRIBIR_NOTA)
            return
        self.aviso(
            tx.NOTA_ACTUALIZADA if actualizar else tx.NOTA_OK,
            check=True,
        )
        self._llenar_detalle_llamada()

    def _al_quitar_cerebro(self, lid):
        dlg = Adw.AlertDialog(
            heading=tx.QUITAR_CEREBRO_TIT,
            body=(
                tx.QUITAR_CEREBRO_BODY.format(dias=tx.n_dias(papelera.dias_retencion()))
            ),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.QUITAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            pid = llamadas.quitar_cerebro(lid)
            if pid:
                self._tras_borrar(pid)
            else:
                self.aviso(tx.NO_HABIA_NOTA)
            self._llenar_detalle_llamada()

        dlg.choose(self, None, done)

    def _al_procesar_incompleta(self, lid):
        self.aviso(tx.PROCESANDO_INTERRUMPIDA)

        def work():
            try:
                r = grabador.procesar_incompleta(lid)
                err = None
            except Exception as e:
                r, err = None, str(e)
            GLib.idle_add(self._fin_procesar_incompleta, r, err)

        threading.Thread(target=work, daemon=True).start()

    def _fin_procesar_incompleta(self, r, err):
        if err:
            self.aviso(error_humano(err))
            return False
        self.aviso(tx.LLAMADA_LISTA, check=True)
        self._llenar_detalle_llamada()
        self._llenar_lista_llamadas()
        return False

    def _texto_costo_resumen(self, lid):
        c = llamadas.obtener(lid)
        if not c:
            return ""
        from flow_lexa import transcribir as tr
        return resumen.cuerpo_granola(
            tr.como_texto(c.get("transcripcion")),
            c.get("mis_notas") or "",
        )

    def _al_reresumir(self, lid, plantilla):
        if self._mis_notas_tid and self._mis_notas_lid == lid:
            GLib.source_remove(self._mis_notas_tid)
            self._mis_notas_tid = 0
            view_buf = getattr(self, "_mis_notas_buf", None)
            if view_buf is not None:
                self._flush_mis_notas(lid, view_buf)
        texto = self._texto_costo_resumen(lid)
        if resumen.necesita_confirmar(texto):
            self._preguntar_costo_resumen(lid, plantilla)
            return
        self._lanzar_reresumir(lid, plantilla)

    def _preguntar_costo_resumen(self, lid, plantilla):
        texto = self._texto_costo_resumen(lid)
        usd = formatear_usd(resumen.estimado_usd(texto), 2)
        dlg = Adw.AlertDialog(
            heading=tx.RESUMEN_LARGO,
            body=tx.RESUMEN_COSTO_BODY.format(usd=usd),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.RESUMIR_TIT)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            self._lanzar_reresumir(lid, plantilla, confirmar_usd=True)

        dlg.choose(self, None, done)

    def _lanzar_reresumir(self, lid, plantilla, confirmar_usd=None):
        self.aviso(tx.LEXA_RESUMIENDO)

        def work():
            try:
                r = llamadas.re_resumir(
                    lid, plantilla, confirmar_usd=confirmar_usd,
                )
                err = None
            except Exception as e:
                r, err = None, str(e)
            GLib.idle_add(self._fin_reresumir, r, err)

        threading.Thread(target=work, daemon=True).start()

    def _fin_reresumir(self, r, err):
        if err:
            self.aviso(error_humano(err))
            return False
        if not r or not r.get("ok"):
            self.aviso((r or {}).get("motivo") or tx.ERR_NO_RESUMEN)
            return False
        self.aviso(tx.RESUMEN_ACTUALIZADO, check=True)
        self._llenar_detalle_llamada()
        self._llenar_lista_llamadas()
        return False

    def _confirmar_borrar_llamada(self, lid, titulo):
        dlg = Adw.AlertDialog(
            heading=tx.BORRAR_LLAMADA_TIT,
            body=(
                tx.BORRAR_LLAMADA_BODY2.format(
                dias=tx.n_dias(papelera.dias_retencion()), titulo=truncar(titulo, 80))
            ),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BTN_BORRAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            pid = papelera.tirar_llamada(lid)
            if pid:
                self._llamada_sel = None
            self._tras_borrar(pid)

        dlg.choose(self, None, done)

    def _pag_calendario(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if not embebido:
            root.add_css_class("pagina")
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        cabeza.set_hexpand(True)
        cabeza.set_size_request(0, -1)
        if not embebido:
            titc = self._cabecera_pagina("calendario", gcal.frase_estado())
            titc.set_hexpand(True)
            titc.set_size_request(0, -1)
            cabeza.append(titc)
        hijos_acc = []
        if agenda.conectado() or gcal.logueado():
            cls = "boton-vidrio boton-mini" if embebido else "boton-vidrio"
            if embebido:
                frase = gcal.frase_estado()
                hora_sync = ""
                try:
                    est = gcal.estado()
                    if (est.get("logueado") and not est.get("revocado")
                            and not est.get("offline") and est.get("ultima_sync")):
                        try:
                            hora_sync = datetime.datetime.fromisoformat(
                                est["ultima_sync"]).strftime("%H:%M")
                        except ValueError:
                            hora_sync = str(est["ultima_sync"])
                except Exception:
                    hora_sync = ""
                ok_sync = bool(hora_sync)
                corto = tx.CAL_CHIP_SYNC.format(hora=hora_sync) if ok_sync else frase
                chip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                chip.add_css_class("chip-sync")
                chip.set_valign(Gtk.Align.CENTER)
                chip.set_tooltip_text(frase)
                if ok_sync:
                    dot = Gtk.Box()
                    dot.add_css_class("punto-sync")
                    dot.set_valign(Gtk.Align.CENTER)
                    chip.append(dot)
                chip.append(_lab(corto, "meta"))
                hijos_acc.append(chip)
            self._btn_nuevo_cal = _boton(tx.MAS_NUEVO, cls, lambda: None)
            hijos_acc.append(self._btn_nuevo_cal)
            hijos_acc.append(_boton(tx.CAL_SYNC, cls, self._al_sync_gcal))
            hijos_acc.append(_boton(tx.CAL_ORDENAR, cls, self._al_ordenar_gcal))
            if gcal._ultimo_undo():
                hijos_acc.append(_boton(tx.CAL_DESHACER, cls, self._al_deshacer_gcal))
        # Los botones bajan de renglón cuando no entran (ventana angosta).
        acc = _flujo(hijos_acc, 8, sep=8, homogeneo=False)
        for h in hijos_acc:
            h.set_valign(Gtk.Align.CENTER)
        acc.set_valign(Gtk.Align.CENTER)
        acc.set_hexpand(False)
        if embebido:
            self._acc_cal = acc if acc.get_first_child() is not None else None
        else:
            cabeza.append(acc)
            root.append(cabeza)

        if not agenda.conectado() and not gcal.logueado():
            root.append(self._asistente_calendario())
            return root if embebido else self._scroll(root)

        if self._cal_orden is not None:
            root.append(self._tarjeta_ordenar())
            return root if embebido else self._scroll(root)

        alta = _tarjeta()
        entrada = _entry(tx.CAL_PLACEHOLDER)
        prev = _lab(
            (cal_parse.como_humano(self._cal_preview) if self._cal_preview else tx.CAL_PREVIEW),
            "meta", wrap=True,
        )
        self._cal_prev_lab = prev

        def al_enter(*_a):
            t = (entrada.get_text() or "").strip()
            if not t:
                return
            p = cal_parse.parse_evento(t)
            self._cal_preview = p
            prev.set_texto(cal_parse.como_humano(p) if hasattr(prev, "set_texto") else "")
            if hasattr(prev, "set_texto"):
                prev.set_texto(cal_parse.como_humano(p))
            else:
                try:
                    prev.set_text(cal_parse.como_humano(p))
                except Exception:
                    pass
            if p.get("ambiguo") or p.get("falta_hora") or not p.get("ok"):
                self.aviso(p.get("aviso") or tx.CAL_SIN_HORA)
                return
            self._confirmar_alta_gcal(p, entrada)

        entrada.connect("activate", al_enter)
        alta.append(entrada)
        alta.append(prev)
        rev_alta = Gtk.Revealer()
        rev_alta.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        rev_alta.set_transition_duration(200 if self._debe_animar() else 0)
        rev_alta.set_child(alta)
        rev_alta.set_reveal_child(False)

        def alternar_alta(*_a):
            ver = not rev_alta.get_reveal_child()
            rev_alta.set_reveal_child(ver)
            if ver:
                entrada.grab_focus()

        try:
            self._btn_nuevo_cal.connect("clicked", alternar_alta)
        except Exception:
            pass
        root.append(rev_alta)

        card = _tarjeta()
        card.set_size_request(-1, px(560))
        chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chips.add_css_class("segmento")
        chips.set_homogeneous(True)
        chips.set_halign(Gtk.Align.START)
        for clave, lab in (("semana", tx.CAL_SEMANA), ("hoy", tx.CAL_HOY)):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == (self._cal_vista or "semana"):
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_vista_cal(c))
            _marcar_accion(b, lambda c=clave: self._al_vista_cal(c))
            chips.append(b)
        card.append(chips)
        vista = self._cal_vista or "semana"
        try:
            if vista == "semana":
                # 7 días desde hoy; "la semana" por voz sigue siendo de lunes a domingo.
                h0 = datetime.datetime.now().astimezone().replace(
                    hour=0, minute=0, second=0, microsecond=0)
                evs = gcal.eventos_rango(h0, h0 + datetime.timedelta(days=7), refrescar=False)
            else:
                evs = gcal.listar_vista(vista, refrescar=False)
        except Exception:
            evs = []
        if not evs:
            try:
                ahora = datetime.datetime.now().astimezone()
                d0 = ahora.date()
                if vista == "semana":
                    desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
                    hasta = desde + datetime.timedelta(days=7)
                else:
                    desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
                    hasta = desde + datetime.timedelta(days=1)
                evs = agenda.eventos(desde=desde, hasta=hasta, ahora=ahora, refrescar=False)
            except Exception:
                evs = []
        if vista == "semana":
            card.append(self._grilla_semana_cal(evs))
        elif not evs:
            card.append(_lab(tx.CAL_VACIO, "vacio", wrap=True))
        else:
            dia_ant = None
            i = 0
            for e in evs:
                st = e.get("start")
                d = st.date() if hasattr(st, "date") else None
                if d is not None and d != dia_ant:
                    if i:
                        card.append(_sep())
                    card.append(_lab(fecha_larga(d), "etiqueta"))
                    dia_ant = d
                elif i:
                    card.append(_sep())
                i += 1
                card.append(self._fila_evento_cal(e))
        root.append(card)
        return root if embebido else self._scroll(root)

    def _fila_evento_cal(self, e):
        st = e.get("start")
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.set_margin_top(6)
        fila.set_margin_bottom(6)
        fila.set_valign(Gtk.Align.START)
        if e.get("todo_el_dia"):
            hora_txt = tx.CAL_TODO_EL_DIA
        else:
            hora_txt = formatear_hora(
                st.isoformat() if hasattr(st, "isoformat") else str(st or "")
            )
        hora = _lab(hora_txt, "meta")
        hora.set_size_request(px(72), -1)
        fila.append(hora)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        col.append(_lab(hoy.sin_emoji(e.get("titulo")) or tx.EVENTO, "cuerpo", wrap=True))
        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        if e.get("lugar"):
            meta.append(_lab(e["lugar"], "meta", wrap=True, lineas=1))
        col.append(meta)
        accf = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        accf.set_halign(Gtk.Align.END)
        accf.append(_boton(tx.CAL_EDITAR, "boton-vidrio",
                           lambda ev=e: self._editar_gcal(ev)))
        accf.append(_boton(tx.CAL_MOVER, "boton-vidrio",
                           lambda ev=e: self._mover_gcal(ev)))
        accf.append(_boton(tx.CAL_BORRAR, "boton-vidrio boton-peligro",
                           lambda ev=e: self._confirmar_borrar_gcal(ev)))
        col.append(accf)
        fila.append(col)
        return fila

    def _grilla_semana_cal(self, evs):
        """Vista semana ancha: columnas por día con eventos y horas."""
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        wrap.add_css_class("grilla-semana")
        wrap.set_hexpand(True)
        ahora = datetime.datetime.now().astimezone()
        d0 = ahora.date()
        dias = [d0 + datetime.timedelta(days=i) for i in range(7)]  # siempre desde hoy
        por_dia = {d: [] for d in dias}
        for e in evs or []:
            st = e.get("start")
            d = st.date() if hasattr(st, "date") else None
            if d in por_dia:
                por_dia[d].append(e)
        if not any(por_dia.values()):
            wrap.append(_lab(tx.CAL_VACIO, "vacio", wrap=True))
            return wrap
        grilla = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        grilla.set_homogeneous(True)
        grilla.set_hexpand(True)
        nombres = tx.DIAS_CORTO
        for d in dias:
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            col.add_css_class("col-dia-cal")
            if d == d0:
                col.add_css_class("col-hoy")
            col.set_hexpand(True)
            cab = f"{nombres[d.weekday()]} {d.day}"
            col.append(_lab(cab, "etiqueta"))
            items = por_dia.get(d) or []
            if not items:
                col.append(_lab("—", "meta"))
            else:
                for e in items:
                    celda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    celda.add_css_class("evento-cal-celda")
                    fin_e = e.get("end")
                    if hasattr(fin_e, "tzinfo") and fin_e < ahora:
                        celda.add_css_class("evento-pasado")
                    st = e.get("start")
                    if e.get("todo_el_dia"):
                        h = tx.CAL_TODO_EL_DIA
                    else:
                        h = formatear_hora(
                            st.isoformat() if hasattr(st, "isoformat") else str(st or "")
                        )
                    hora_l = _lab(h, "meta")
                    hora_l.add_css_class("hora-evento")
                    hora_l.set_hexpand(True)
                    hora_l.set_halign(Gtk.Align.START)
                    fila_h = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
                    fila_h.append(hora_l)
                    acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
                    acc.add_css_class("acc-evento")
                    for icono, tip, fn, extra in (
                        ("document-edit-symbolic", tx.CAL_EDITAR,
                         lambda *_a, ev=e: self._editar_gcal(ev), ""),
                        ("user-trash-symbolic", tx.CAL_BORRAR,
                         lambda *_a, ev=e: self._confirmar_borrar_gcal(ev), " boton-peligro"),
                    ):
                        bi = Gtk.Button.new_from_icon_name(icono)
                        for c in ("boton-ghost" + extra).split():
                            bi.add_css_class(c)
                        bi.set_tooltip_text(tip)
                        bi.connect("clicked", fn)
                        acc.append(bi)
                    fila_h.append(acc)
                    celda.append(fila_h)
                    celda.append(_lab(hoy.sin_emoji(e.get("titulo")) or tx.EVENTO, "cuerpo", wrap=True, lineas=2))
                    col.append(celda)
            grilla.append(col)
        wrap.append(grilla)
        return wrap

    def _paso_lab(self, hecho, texto):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.add_css_class("paso")
        estado = tx.CAL_PASO_HECHO if hecho else tx.CAL_PASO_PENDIENTE
        lab_e = _lab(estado, "paso-ok" if hecho else "paso-pendiente")
        fila.append(lab_e)
        fila.append(_lab(texto, "cuerpo", wrap=True))
        return fila

    def _asistente_calendario(self):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        wrap.set_hexpand(True)

        ver = _tarjeta()
        ver.append(_lab(tx.CAL_WIZ_VER, "titulo-seccion", wrap=True))
        ver.append(_lab(tx.CAL_WIZ_VER_INTRO, "meta", wrap=True))
        url_hecha = bool(agenda.leer_url_secreta())
        ver.append(self._paso_lab(False, tx.CAL_WIZ_PASO1))
        ver.append(self._paso_lab(False, tx.CAL_WIZ_PASO2))
        ver.append(self._paso_lab(url_hecha, tx.CAL_WIZ_PASO3))
        url_e = Gtk.Entry()
        url_e.add_css_class("campo")
        url_e.set_placeholder_text(tx.CAL_WIZ_URL)
        url_e.set_visibility(False)
        url_e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        try:
            url_e.set_text(agenda.leer_url_secreta())
        except Exception:
            pass
        url_e.set_hexpand(True)
        url_e.set_size_request(-1, px(40))
        ver.append(url_e)
        self._cal_url_e = url_e
        fila_p = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_p.append(_boton(tx.CAL_WIZ_PROBAR, "boton-principal",
                             lambda: self._al_probar_ical(url_e)))
        ver.append(fila_p)
        wrap.append(ver)

        editar = _tarjeta()
        editar.append(_lab(tx.CAL_WIZ_EDITAR, "titulo-seccion", wrap=True))
        editar.append(_lab(tx.CAL_WIZ_EDITAR_INTRO, "meta", wrap=True))
        cl = {}
        try:
            cl = gcal.leer_client() or {}
        except Exception:
            cl = {}
        logueado = False
        try:
            logueado = gcal.logueado()
        except Exception:
            pass
        tiene_client = bool(cl)
        editar.append(self._paso_lab(False, tx.CAL_WIZ_E1))
        editar.append(self._paso_lab(False, tx.CAL_WIZ_E2))
        editar.append(self._paso_lab(False, tx.CAL_WIZ_E3))
        editar.append(self._paso_lab(tiene_client or logueado, tx.CAL_WIZ_E4))
        editar.append(_boton(tx.CAL_WIZ_ABRIR_CLOUD, "boton-vidrio", self._al_abrir_cloud))
        cid_e = _entry(tx.CAL_WIZ_ID, cl.get("client_id") or "")
        sec_e = Gtk.Entry()
        sec_e.add_css_class("campo")
        sec_e.set_placeholder_text(tx.CAL_WIZ_SECRETO)
        sec_e.set_visibility(False)
        sec_e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        if cl.get("client_secret"):
            sec_e.set_text(cl["client_secret"])
        sec_e.set_hexpand(True)
        sec_e.set_size_request(-1, px(40))
        editar.append(cid_e)
        editar.append(sec_e)
        editar.append(_boton(
            tx.CAL_WIZ_CONECTAR, "boton-principal",
            lambda: self._al_conectar_gcal(cid_e.get_text(), sec_e.get_text()),
        ))
        wrap.append(editar)
        return wrap

    def _al_abrir_cloud(self):
        import webbrowser
        try:
            webbrowser.open(tx.CAL_CLOUD_URL, new=1, autoraise=True)
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_probar_ical(self, entry):
        url = (entry.get_text() or "").strip()

        def trabajo():
            try:
                ok, msg, _n = agenda.probar_url(url)
                err = None
            except Exception as e:
                ok, msg, err = False, "", e

            def done():
                if err:
                    self.aviso(error_humano(err))
                else:
                    self.aviso(msg, check=ok)
                    if ok:
                        self._recargar()
                return False
            GLib.idle_add(done)
        threading.Thread(target=trabajo, daemon=True).start()

    def _al_conectar_gcal(self, cid, secret):
        try:
            gcal.guardar_client(cid, secret)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._al_gcal_login()

    def _al_vista_cal(self, clave):
        self._cal_vista = clave
        self._recargar()

    def _al_sync_gcal(self):
        def trabajo():
            err = []
            try:
                gcal.sincronizar(forzar=True)
            except Exception as e:
                err.append(error_humano(e))
            def done():
                self.aviso(err[0] if err else tx.CAL_AL_DIA, check=not err)
                self._recargar()
                return False
            GLib.idle_add(done)
        threading.Thread(target=trabajo, daemon=True).start()

    def _al_deshacer_gcal(self):
        try:
            gcal.deshacer()
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.DESHECHO, check=True)
        self._recargar()

    def _confirmar_alta_gcal(self, p, entrada):
        dlg = Adw.AlertDialog(
            heading=tx.CAL_CREAR_EVENTO,
            body=cal_parse.como_humano(p) or (p.get("titulo") or ""),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_BTN_CREAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("ok")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            try:
                gcal.insertar(
                    p.get("titulo") or tx.EVENTO,
                    p.get("inicio"),
                    fin=p.get("fin"),
                    lugar=p.get("lugar") or "",
                    recordar_min=p.get("recordar_min"),
                    todo_el_dia=bool(p.get("todo_el_dia")),
                )
            except Exception as err:
                self.aviso(error_humano(err))
                return
            entrada.set_text("")
            self._cal_preview = None
            self.aviso(tx.CAL_CREADO, check=True)
            self._recargar()

        dlg.choose(self, None, done)

    def _editar_gcal(self, ev):
        dlg = Adw.AlertDialog(heading=tx.CAL_EDITAR_TIT, body=ev.get("titulo") or tx.GRABACIONES_SUB)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        tit = _entry(tx.CAL_TITULO_CAMPO, ev.get("titulo") or tx.GRABACIONES_SUB)
        lug = _entry("lugar", ev.get("lugar") or "")
        box.append(tit)
        box.append(lug)
        dlg.set_extra_child(box)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.BTN_GUARDAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            try:
                gcal.patch(
                    ev.get("id"), calendar_id=ev.get("calendar_id"),
                    titulo=(tit.get_text() or "").strip() or ev.get("titulo"),
                    lugar=(lug.get_text() or "").strip(),
                )
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self.aviso(tx.CAL_EDITADO, check=True)
            self._recargar()

        dlg.choose(self, None, done)

    def _mover_gcal(self, ev):
        dlg = Adw.AlertDialog(
            heading=tx.CAL_MOVER_TIT,
            body=tx.MOVER_HINT,
        )
        campo = _entry(tx.NUEVO_INICIO)
        dlg.set_extra_child(campo)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_MOVER)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            bruto = (campo.get_text() or "").strip()
            ini = None
            if "T" in bruto or (len(bruto) >= 10 and bruto[4] == "-"):
                try:
                    ini = datetime.datetime.fromisoformat(bruto)
                except ValueError:
                    ini = None
            if ini is None:
                p = cal_parse.parse_evento(bruto)
                if p.get("inicio") is None:
                    self.aviso(p.get("aviso") or tx.NO_ENTENDI_HORA)
                    return
                ini = p["inicio"]
            try:
                gcal.mover(ev.get("id"), ini, calendar_id=ev.get("calendar_id"))
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self.aviso(tx.CAL_MOVIDO, check=True)
            self._recargar()

        dlg.choose(self, None, done)

    def _confirmar_borrar_gcal(self, ev):
        self._dialogo_borrar(
            tx.CAL_BORRAR_TIT,
            ev.get("titulo") or "",
            lambda: self._borrar_gcal(ev),
        )

    def _borrar_gcal(self, ev):
        try:
            gcal.borrar(ev.get("id"), calendar_id=ev.get("calendar_id"), confirmar=False)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.EVENTO_BASURA, check=True)
        self._recargar()

    def _al_ordenar_gcal(self):
        props, aviso, _c = gcal.proponer_orden(con_ia=False)
        self._cal_orden = {"props": props, "sel": {p["id"] for p in props}, "aviso": aviso}
        self._recargar()

    def _tarjeta_ordenar(self):
        data = self._cal_orden or {"props": [], "sel": set()}
        card = _tarjeta()
        card.append(_lab(tx.CAL_PROPUESTAS, "etiqueta"))
        if data.get("aviso"):
            card.append(_lab(data["aviso"], "meta", wrap=True))
        if not data.get("props"):
            card.append(_lab(tx.CAL_NADA_ORDENAR, "vacio", wrap=True))
        else:
            for p in data["props"]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(4)
                fila.set_margin_bottom(4)
                chk = Gtk.CheckButton()
                chk.set_active(p["id"] in data["sel"])
                chk.connect(
                    "notify::active",
                    lambda b, _p, i=p["id"]: self._al_sel_orden(i, b.get_active()),
                )
                fila.append(chk)
                fila.append(_lab(hoy.sin_emoji(p.get("texto")), "cuerpo", wrap=True))
                card.append(fila)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.CAL_APLICAR, "boton-principal", self._aplicar_orden_gcal))
        acc.append(_boton(tx.BTN_CANCELAR, "boton-vidrio", self._cancelar_orden_gcal))
        acc.append(_boton(tx.CAL_ORDENAR_IA, "boton-vidrio", self._ordenar_ia_gcal))
        card.append(acc)
        return card

    def _al_sel_orden(self, pid, on):
        if self._cal_orden is None:
            return
        if on:
            self._cal_orden["sel"].add(pid)
        else:
            self._cal_orden["sel"].discard(pid)

    def _cancelar_orden_gcal(self):
        self._cal_orden = None
        self._recargar()

    def _aplicar_orden_gcal(self):
        data = self._cal_orden or {}
        try:
            n = gcal.aplicar_orden(data.get("props") or [], list(data.get("sel") or []), argv=["--si"])
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._cal_orden = None
        self.aviso(tx.CAL_APLIQUE.format(n=len(n)), check=True)
        self._recargar()

    def _ordenar_ia_gcal(self):
        costo = resumen.USD_TURNO
        dlg = Adw.AlertDialog(
            heading=tx.CAL_ORDENAR_IA_TIT,
            body=tx.CAL_ORDENAR_IA_BODY.format(costo=costo),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_ORDENAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            props, aviso, _c = gcal.proponer_orden(con_ia=True)
            self._cal_orden = {"props": props, "sel": {p["id"] for p in props}, "aviso": aviso}
            self._recargar()

        dlg.choose(self, None, done)

    def _combo_aviso(self, clave="hora", extra_min=None):
        pares = tareas.etiquetas_aviso_combo(extra_min=extra_min)
        claves = [k for k, _ in pares]
        labels = [lab for _, lab in pares]
        combo = Gtk.DropDown.new_from_strings(labels)
        combo.add_css_class("combo-vidrio")
        combo.add_css_class("combo-aviso")
        combo.set_halign(Gtk.Align.FILL)
        combo.set_valign(Gtk.Align.CENTER)
        combo.set_hexpand(True)
        combo._claves_aviso = claves
        try:
            combo.set_cursor_from_name("pointer")
        except Exception:
            pass
        self._set_combo_aviso(combo, clave)
        return combo

    def _set_combo_aviso(self, combo, clave):
        claves = getattr(combo, "_claves_aviso", None) or []
        if clave not in claves and str(clave).isdigit():
            pares = tareas.etiquetas_aviso_combo(extra_min=int(clave))
            claves = [k for k, _ in pares]
            labels = [lab for _, lab in pares]
            combo._claves_aviso = claves
            try:
                modelo = Gtk.StringList.new(labels)
                combo.set_model(modelo)
            except Exception:
                pass
        try:
            combo.set_selected(claves.index(clave) if clave in claves else 1)
        except (ValueError, Exception):
            combo.set_selected(1)

    def _clave_combo_aviso(self, combo):
        claves = getattr(combo, "_claves_aviso", None) or []
        try:
            i = int(combo.get_selected())
        except (TypeError, ValueError):
            i = 1
        if 0 <= i < len(claves):
            return claves[i]
        return "hora"

    def _pag_tareas(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20 if embebido else SEPARACION_PAGINA)
        root.set_hexpand(True)
        root.set_size_request(0, -1)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("tareas", tx.TAREAS_SUB))

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.set_hexpand(True)
        card.set_size_request(0, -1)
        hijos_f = []
        # Control segmentado: se distingue de las pestañas Calendario / Tareas de arriba
        chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chips.add_css_class("segmento")
        chips.set_homogeneous(True)
        chips.set_halign(Gtk.Align.START)
        chips.set_valign(Gtk.Align.CENTER)
        self._tareas_chips = []
        # Solo Hoy / Próximas / Hechas (voice-first; sin proyectos chips de alta)
        filtros = [
            ("hoy", tx.FILTRO_HOY),
            ("proximas", tx.FILTRO_PROXIMAS),
            ("hechas", tx.FILTRO_HECHAS),
        ]
        for clave, lab in filtros:
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == (self._tareas_filtro or "hoy"):
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_filtro_tareas(c))
            _marcar_accion(b, lambda c=clave: self._al_filtro_tareas(c))
            chips.append(b)
            self._tareas_chips.append((clave, b))
        hijos_f.append(chips)

        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.TAREAS_BUSCAR)
        busca.set_text(self._tareas_q or "")
        busca.connect("search-changed", lambda e: setattr(self, "_tareas_q", e.get_text() or ""))
        busca.connect("activate", lambda *_: self._recargar())
        self._tareas_busca = busca
        busca.set_halign(Gtk.Align.FILL)
        busca.set_valign(Gtk.Align.CENTER)
        busca.set_hexpand(True)
        busca.set_size_request(px(140), -1)
        hijos_f.append(busca)
        if not self._tareas_modo_sel:
            hijos_f.append(_boton(tx.TAREAS_SELECCIONAR, "boton-vidrio", self._entrar_seleccion))
        # La fila acomoda: en ventana angosta el buscador baja de renglón.
        fila_f = _flujo(hijos_f, 3, sep=12, homogeneo=False)
        for h in hijos_f:
            h.set_valign(Gtk.Align.CENTER)
        chips.set_halign(Gtk.Align.START)
        root.append(fila_f)

        self._llenar_lista_tareas(card)
        if self._tareas_modo_sel:
            root.append(self._barra_seleccion())
        root.append(card)
        if embebido:
            pie = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            pie.add_css_class("chip-sync")
            pie.set_halign(Gtk.Align.START)
            tecla = Gtk.Label(label=tecla_lexa.etiqueta())
            tecla.add_css_class("tecla-f12")
            pie.append(tecla)
            pista_voz = _lab(tx.PISTA_TAREAS_VOZ, "meta", wrap=True)
            pista_voz.set_hexpand(True)
            pie.append(pista_voz)
            root.append(pie)
            if not getattr(self, "_tareas_animada", False) and self._debe_animar():
                self._tareas_animada = True
                self._entrada_bloques(card)
        # Sin panel Detalle ni campo Nueva / chips de alta
        return root if embebido else self._scroll(root)

    def _subir_a_calendario(self, uid):
        """Crea el evento fuera del hilo de la interfaz (puede tardar si Google tarda)."""
        def trabajo():
            try:
                ok, msg = tareas.subir_a_calendario(uid)
            except Exception as err:
                ok, msg = False, error_humano(err)

            def avisar():
                self.aviso(msg, check=ok)
                if ok:
                    self._recargar()
                return False
            GLib.idle_add(avisar)
        threading.Thread(target=trabajo, daemon=True).start()

    def _sacar_de_calendario(self, uid):
        """Borra el evento vinculado; la tarea queda."""
        def trabajo():
            try:
                _o, tid = tareas.partir_uid(uid)
                ok, msg = tareas.borrar_evento_de_tarea(tid)
            except Exception as err:
                ok, msg = False, error_humano(err)

            def avisar():
                self.aviso(msg or (tx.BTN_OK if ok else tx.NO_PUDE), check=ok)
                self._recargar()
                return False
            GLib.idle_add(avisar)
        threading.Thread(target=trabajo, daemon=True).start()

    def _llenar_lista_tareas(self, card):
        q = self._tareas_q or None
        filtro = self._tareas_filtro or "hoy"
        uids = []
        bloques = []
        if filtro == "hoy":
            v = tareas.vista_hoy(q=q)
            if v["vencidas"]:
                bloques.append((tx.TAREAS_VENCIDAS, v["vencidas"], True))
            if v["hoy"]:
                bloques.append((tx.FILTRO_HOY, v["hoy"], False))
            if v["sin_fecha"]:
                bloques.append((tx.TAREAS_SIN_FECHA, v["sin_fecha"], False))
        elif filtro == "proximas":
            for g in tareas.vista_proximas(q=q):
                bloques.append((g["titulo"], g["items"], False))
        elif filtro == "proyectos":
            if self._tareas_proyecto_id:
                card.append(_boton(tx.TAREAS_VOLVER, "boton-vidrio",
                                   lambda: self._al_proyecto_ver(None)))
                items = tareas.listar(
                    filtro="pendientes", proyecto_id=int(self._tareas_proyecto_id), q=q,
                )
                bloques.append(("", items, False))
            else:
                pros = tareas.listar_proyectos()
                if not pros:
                    card.append(_lab(tx.TAREAS_VACIO_PROY, "vacio", wrap=True))
                    self._tareas_uids = []
                    return
                for p in pros:
                    fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                    fila.set_margin_top(6)
                    fila.set_margin_bottom(6)
                    fila.append(self._punto_proyecto(p.get("color")))
                    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    col.set_hexpand(True)
                    col.append(_lab("#" + (p.get("nombre") or ""), "cuerpo"))
                    col.append(_lab(str(p.get("n") or 0), "meta"))
                    fila.append(col)
                    click = Gtk.GestureClick()
                    click.connect(
                        "released",
                        lambda *_a, i=p.get("id"): self._al_proyecto_ver(i),
                    )
                    fila.add_controller(click)
                    card.append(fila)
                self._tareas_uids = []
                return
        else:
            items = tareas.listar(filtro=filtro, q=q)
            bloques.append(("", items, False))

        hay = any(bl[1] for bl in bloques)
        if not hay:
            card.append(_lab(tx.TAREAS_VACIO, "vacio", wrap=True))
            self._tareas_uids = []
            return
        uids_all = [it.get("uid") for _t, items, _v in bloques for it in items]
        self._tareas_elegidas &= set(uids_all)
        self._tareas_marcas = {}
        if os.environ.get("FLOW_LEXA_TAREAS_DETALLE") == "1" and uids_all and not self._tareas_sel:
            self._tareas_sel = uids_all[0]
        primero = True
        for titulo, items, venc_grupo in bloques:
            if not items:
                continue
            if titulo:
                gl = _lab(f"{titulo} · {len(items)}", "grupo-dia")
                gl.set_margin_top(6)
                gl.set_halign(Gtk.Align.START)
                card.append(gl)
            for it in items:
                primero = False
                card.append(self._fila_item_tarea(it, vencida=venc_grupo or tareas.es_vencida(it)))
                uids.append(it.get("uid"))
        self._tareas_uids = uids

    def _punto_proyecto(self, color):
        punto = Gtk.Box()
        punto.add_css_class("punto-proyecto")
        try:
            punto.set_size_request(10, 10)
            punto.set_valign(Gtk.Align.CENTER)
        except Exception:
            pass
        col = str(color or "#5B8DEF").strip()
        if not col.startswith("#") or len(col) not in (4, 7):
            col = "#5B8DEF"
        try:
            prov = Gtk.CssProvider()
            prov.load_from_string(
                f"box.punto-proyecto {{ background: {col}; }}"
            )
            punto.get_style_context().add_provider(
                prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5
            )
        except Exception:
            pass
        return punto

    def _fila_item_tarea(self, it, vencida=False):
        uid = it.get("uid")
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        fila.add_css_class("fila-tarea")
        fila.add_css_class("tarea-card")
        if vencida:
            fila.add_css_class("vencida")
        if uid and uid == self._tareas_sel:
            fila.add_css_class("sel")
        fila.set_valign(Gtk.Align.START)
        if self._tareas_modo_sel:
            fila.append(self._marca_seleccion(uid, fila))
        else:
            fila.append(self._check_tarea(bool(it.get("hecha")), uid))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.set_hexpand(True)
        col.set_valign(Gtk.Align.CENTER)
        col.set_size_request(0, -1)
        cuerpo = _lab(hoy.sin_emoji(it.get("texto")), "cuerpo", wrap=True)
        cuerpo.add_css_class("titulo-tarea")
        if it.get("hecha"):
            cuerpo.add_css_class("hecho")
        col.append(cuerpo)
        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        et = tareas.etiqueta_vencimiento(it.get("vencimiento"))
        if et:
            lab_et = _lab(et, "vencida" if vencida else "meta")
            if not vencida:
                lab_et.add_css_class("chip-fecha")
            meta.append(lab_et)
        if it.get("proyecto"):
            meta.append(_lab_corta("#" + it["proyecto"], "meta", 24))
        if it.get("rrule") or it.get("rrule_texto"):
            img = Gtk.Image.new_from_icon_name("view-refresh-symbolic")
            img.set_pixel_size(12)
            meta.append(img)
            if it.get("rrule_texto"):
                meta.append(_lab_corta(it["rrule_texto"], "meta", 24))
        rec_en = it.get("recordar_en") or ""
        if rec_en and not it.get("hecha"):
            img = Gtk.Image.new_from_icon_name("alarm-symbolic")
            img.add_css_class("aviso-campana")
            try:
                img.set_pixel_size(14)
            except Exception:
                pass
            img.set_tooltip_text(tareas.etiqueta_aviso(
                rec_en, it.get("recordar_min"), it.get("vencimiento"),
            ))
            meta.append(img)
            hh = tareas.hora_corta(rec_en)
            if hh:
                meta.append(_lab(hh, "aviso-hora"))
        if it.get("responsable"):
            meta.append(self._badge_responsable(it["responsable"]))
        if it.get("llamada"):
            meta.append(_lab(it["llamada"], "meta", wrap=True, lineas=1))
        prio = it.get("prioridad") or "p2"
        if prio == "p1" and not it.get("hecha"):
            meta.append(_lab("p1", "prio-p1"))
        elif prio == "p3":
            meta.append(_lab("p3", "prio-p3"))
        col.append(meta)
        fila.append(col)
        if not self._tareas_modo_sel:
            mb = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic")
            mb.set_always_show_arrow(False)
            mb.set_valign(Gtk.Align.CENTER)
            mb.add_css_class("boton-ghost")
            mb.add_css_class("menu-mas")
            _marcar_accion(mb)
            pop = Gtk.Popover()
            menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            menu.append(_boton(
                tx.TAREAS_EDITAR, "boton-vidrio",
                lambda i=it, p=pop: (p.popdown(), self._dialogo_editar_tarea(i)),
            ))
            menu.append(_boton(
                tx.TAREAS_BORRAR, "boton-vidrio boton-peligro",
                lambda u=uid, p=pop: (p.popdown(), self._al_borrar_tarea(u)),
            ))
            pop.set_child(menu)
            mb.set_popover(pop)
            fila.append(mb)
        return fila

    def _marca_seleccion(self, uid, fila):
        btn = Gtk.Button()
        btn.add_css_class("check-boton")
        btn.set_valign(Gtk.Align.CENTER)
        ok = Gtk.Image.new_from_icon_name("object-select-symbolic")
        ok.set_pixel_size(px(14))
        ok.add_css_class("check-ok")
        ok.set_halign(Gtk.Align.CENTER)
        ok.set_valign(Gtk.Align.CENTER)
        btn.set_child(ok)
        btn.connect("clicked", lambda *_a, u=uid: self._alternar_eleccion(u))
        _marcar_accion(btn, lambda u=uid: self._alternar_eleccion(u))
        click = Gtk.GestureClick()
        click.connect("released", lambda *_a, u=uid: self._alternar_eleccion(u))
        fila.add_controller(click)
        try:
            fila.set_cursor_from_name("pointer")
        except Exception:
            pass
        self._tareas_marcas[uid] = (btn, ok)
        self._pintar_marca(uid)
        return btn

    def _pintar_marca(self, uid):
        par = self._tareas_marcas.get(uid)
        if not par:
            return
        elegida = uid in self._tareas_elegidas
        if elegida:
            par[0].add_css_class("hecho")
        else:
            par[0].remove_css_class("hecho")
        par[1].set_visible(elegida)

    def _barra_seleccion(self):
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        barra.set_hexpand(True)
        self._sel_todo = _boton(tx.TAREAS_SEL_TODO, "boton-vidrio", self._alternar_todas)
        barra.append(self._sel_todo)
        self._sel_cuenta = _lab("", "meta")
        self._sel_cuenta.set_hexpand(True)
        self._sel_cuenta.set_halign(Gtk.Align.START)
        self._sel_cuenta.set_valign(Gtk.Align.CENTER)
        barra.append(self._sel_cuenta)
        self._sel_borrar = _boton(tx.TAREAS_BORRAR, "boton-vidrio boton-peligro", self._borrar_elegidas)
        barra.append(self._sel_borrar)
        barra.append(_boton(tx.TAREAS_SEL_CANCELAR, "boton-vidrio", self._salir_seleccion))
        self._pintar_barra_seleccion()
        return barra

    def _pintar_barra_seleccion(self):
        if getattr(self, "_sel_cuenta", None) is None:
            return
        n = len(self._tareas_elegidas)
        total = len(self._tareas_marcas)
        self._sel_cuenta.set_text(tx.N_DE_TOPE.format(n=n, tope=total))
        self._sel_borrar.set_sensitive(n > 0)
        self._sel_todo.set_label(
            tx.TAREAS_SEL_NINGUNA if total and n == total else tx.TAREAS_SEL_TODO
        )

    def _entrar_seleccion(self):
        self._tareas_modo_sel = True
        self._tareas_elegidas = set()
        self._recargar()

    def _salir_seleccion(self):
        self._tareas_modo_sel = False
        self._tareas_elegidas = set()
        self._recargar()

    def _alternar_eleccion(self, uid):
        if uid in self._tareas_elegidas:
            self._tareas_elegidas.discard(uid)
        else:
            self._tareas_elegidas.add(uid)
        self._pintar_marca(uid)
        self._pintar_barra_seleccion()

    def _alternar_todas(self):
        todas = set(self._tareas_marcas)
        self._tareas_elegidas = set() if self._tareas_elegidas == todas else todas
        for uid in todas:
            self._pintar_marca(uid)
        self._pintar_barra_seleccion()

    def _borrar_elegidas(self):
        uids = list(self._tareas_elegidas)
        if not uids:
            return
        self._sel_borrar.set_sensitive(False)

        def trabajo():
            pids = []
            for uid in uids:
                try:
                    pid = tareas.borrar(uid)
                except Exception:
                    pid = None
                if pid:
                    pids.append(int(pid))
            GLib.idle_add(fin, pids)

        def fin(pids):
            self._tareas_modo_sel = False
            self._tareas_elegidas = set()
            if pids:
                self._undo_ids.append(pids)
                self._mostrar_deshacer()
            if len(pids) < len(uids):
                self.aviso(tx.NO_PUDE_BORRAR_TODAS)
            self._recargar()
            return False

        threading.Thread(target=trabajo, daemon=True).start()

    def _dialogo_editar_tarea(self, it):
        uid = it.get("uid")
        propia = it.get("origen") == "propia"
        dlg = Adw.AlertDialog(heading=tx.TAREAS_EDITAR_TIT)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        tit = _entry(tx.TAREAS_EDITAR_TEXTO, it.get("texto") or "")
        tit.set_activates_default(True)
        caja.append(tit)
        fecha_e = hora_e = None
        if propia:
            fecha_txt, hora_txt = tareas.fecha_para_mostrar(it.get("vencimiento"))
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fecha_e = _entry(tx.TAREAS_EDITAR_FECHA, fecha_txt)
            hora_e = _entry(tx.TAREAS_EDITAR_HORA, hora_txt)
            fecha_e.set_activates_default(True)
            hora_e.set_activates_default(True)
            fila.append(fecha_e)
            fila.append(hora_e)
            caja.append(fila)
        dlg.set_extra_child(caja)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.BTN_GUARDAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("ok")

        def done(d, res):
            try:
                if d.choose_finish(res) != "ok":
                    return
            except Exception:
                return
            texto = " ".join(tit.get_text().split())
            if not texto:
                self.aviso(tx.TAREAS_EDITAR_VACIA)
                return
            campos = {"texto": texto}
            if propia:
                venc = tareas.fecha_de_usuario(fecha_e.get_text(), hora_e.get_text())
                if venc is None:
                    self.aviso(tx.TAREAS_EDITAR_MAL_FECHA)
                    return
                campos["vencimiento"] = venc

            def trabajo():
                try:
                    ok = tareas.actualizar(uid, **campos)
                except Exception:
                    ok = False
                GLib.idle_add(fin, ok)

            def fin(ok):
                self.aviso(tx.TAREAS_EDITADA if ok else tx.NO_PUDE, check=ok)
                self._recargar()
                return False

            threading.Thread(target=trabajo, daemon=True).start()

        dlg.choose(self, None, done)

    def _panel_detalle_tarea(self):
        uid = self._tareas_sel
        card = _tarjeta()
        card.add_css_class("panel-detalle")
        card.append(_lab(tx.TAREAS_DETALLE, "etiqueta"))
        if not uid or not str(uid).startswith("t:"):
            card.append(_lab(tx.TAREAS_SIN_SEL, "vacio", wrap=True))
            return card
        _o, tid = tareas.partir_uid(uid)
        d = tareas.obtener(tid) if tid is not None else None
        if d is None:
            card.append(_lab(tx.TAREAS_SIN_SEL, "vacio", wrap=True))
            return card
        tit = _entry(tx.TAREAS_NUEVA, d.get("texto") or "")
        self._tareas_tit_e = tit
        tit.connect("activate", lambda *_: self._guardar_detalle_tarea(uid, tit=tit.get_text()))
        card.append(tit)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fecha_e = _entry(tx.TAREAS_FECHA, str(d.get("vencimiento") or "")[:10])
        hora_s = ""
        venc = d.get("vencimiento") or ""
        if "T" in venc or (len(venc) > 10 and ":" in venc):
            try:
                dt = datetime.datetime.fromisoformat(venc.replace(" ", "T"))
                hora_s = dt.strftime("%H:%M")
            except ValueError:
                hora_s = ""
        hora_e = _entry(tx.TAREAS_HORA, hora_s)
        quien_e = _entry(tx.TAREAS_RESPONSABLE, d.get("responsable") or "")
        proy_e = _entry(tx.TAREAS_PROYECTO, d.get("proyecto") or "")
        prio_e = _entry(tx.TAREAS_PRIORIDAD, d.get("prioridad") or "p2")
        fila.append(fecha_e)
        fila.append(hora_e)
        card.append(fila)
        fila2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila2.append(quien_e)
        fila2.append(prio_e)
        card.append(fila2)
        card.append(proy_e)
        recu_e = _entry(tx.TAREAS_REPETIR, d.get("rrule_texto") or "")
        recu_e.set_tooltip_text(tx.REPETIR_EJEMPLOS)
        card.append(recu_e)
        fila_av = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lab_av = _lab(tx.TAREAS_RECORDAR, "etiqueta")
        lab_av.set_valign(Gtk.Align.CENTER)
        fila_av.append(lab_av)
        extra = tareas.minutos_antes(
            d.get("vencimiento") or "", d.get("recordar_en") or "", d.get("recordar_min"),
        )
        combo_av = self._combo_aviso(
            tareas.clave_aviso(
                d.get("recordar_en") or "", d.get("recordar_min"), d.get("vencimiento") or "",
            ),
            extra_min=extra if extra not in (None, 0, 5, 10, 15, 30, 60) else None,
        )
        fila_av.append(combo_av)
        card.append(fila_av)
        notas_e = _entry(tx.TAREAS_NOTAS, (d.get("notas") or "").replace("\n", " "))
        self._tareas_notas = notas_e
        card.append(notas_e)

        # Interruptor «En el calendario» si la tarea tiene fecha
        tiene_fecha = bool(str(d.get("vencimiento") or "").strip())
        if tiene_fecha:
            en_cal = bool(str(d.get("calendar_event_id") or "").strip())

            def al_cal(sw, *_a):
                activo = bool(sw.get_active())
                if activo and not en_cal:
                    self._subir_a_calendario(uid)
                elif (not activo) and en_cal:
                    self._sacar_de_calendario(uid)

            fila_cal, _sw_cal = self._fila_sw(
                tx.TAREAS_EN_CAL, tx.TAREAS_EN_CAL_DET, en_cal, al_cal,
            )
            card.append(fila_cal)

        def guardar(*_a):
            self._guardar_detalle_tarea(
                uid, tit=tit.get_text(), fecha=fecha_e.get_text(),
                hora=hora_e.get_text(), proyecto=proy_e.get_text(),
                prioridad=prio_e.get_text(), rrule_texto=recu_e.get_text(),
                recordar=self._clave_combo_aviso(combo_av), notas=notas_e.get_text(),
                responsable=quien_e.get_text(),
            )

        for e in (fecha_e, hora_e, quien_e, proy_e, prio_e, recu_e, notas_e):
            e.connect("activate", guardar)
        accg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        accg.append(_boton(tx.BTN_GUARDAR, "boton-principal", guardar))
        card.append(accg)
        if d.get("rrule"):
            acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            acc.append(_boton(tx.TAREAS_COMPLETAR_ESTA, "boton-vidrio",
                              lambda: (tareas.marcar(uid, True, serie="esta"), self._recargar())))
            acc.append(_boton(tx.TAREAS_DETENER_SERIE, "boton-vidrio",
                              lambda: (tareas.marcar(uid, True, serie="detener"), self._recargar())))
            card.append(acc)
        return card

    def _al_filtro_tareas(self, clave):
        self._tareas_filtro = clave or "hoy"
        self._tareas_elegidas = set()
        self._tareas_proyecto_id = None
        self._recargar()

    def _al_proyecto_ver(self, pid):
        self._tareas_filtro = "proyectos"
        self._tareas_proyecto_id = pid
        self._recargar()

    def _al_sel_tarea(self, uid):
        self._tareas_sel = uid
        self._recargar()

    def _al_borrar_tarea(self, uid):
        pid = tareas.borrar(uid)
        if uid == self._tareas_sel:
            self._tareas_sel = None
        self._tras_borrar(pid)

    def _guardar_detalle_tarea(self, uid, tit=None, fecha=None, hora=None,
                               proyecto=None, prioridad=None, rrule_texto=None,
                               recordar=None, notas=None, responsable=None):
        venc = None
        if fecha is not None:
            f = (fecha or "").strip()
            h = (hora or "").strip()
            if f:
                venc = f[:10]
                if h:
                    venc = f"{venc}T{h.replace('.', ':')}:00"
            else:
                venc = ""
        rrule = None
        rrt = None
        if rrule_texto is not None:
            from flow_lexa import recurrencia
            rrule, rrt, _ = recurrencia.extraer(rrule_texto)
            if not rrule:
                rrt = (rrule_texto or "").strip()
        rec_en = None
        rec_min = None
        if recordar is not None:
            clave = str(recordar or "").strip()
            venc_ref = venc
            if venc_ref is None:
                _o, tid = tareas.partir_uid(uid)
                d0 = tareas.obtener(tid) if tid is not None else None
                venc_ref = (d0 or {}).get("vencimiento") or ""
            if clave in ("", "sin"):
                rec_en = ""
                rec_min = ""
            elif clave in ("hora", "a la hora"):
                rec_min = 0
                rec_en = venc_ref if tareas.tiene_hora(venc_ref) else ""
            elif clave.isdigit():
                rec_min = int(clave)
                rec_en = (
                    tareas._recordar_desde_venc(venc_ref, rec_min)
                    if tareas.tiene_hora(venc_ref) else ""
                ) or ""
            else:
                rec_en = clave.replace(" ", "T")
                rec_min = None
        try:
            tareas.actualizar(
                uid, texto=tit, vencimiento=venc, prioridad=prioridad,
                responsable=responsable, proyecto=proyecto, rrule=rrule, rrule_texto=rrt,
                recordar_en=rec_en if recordar is not None else None,
                recordar_min=rec_min if recordar is not None else None,
                notas=notas,
            )
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.BTN_GUARDAR, check=True)
        self._recargar()

    def _al_atajo_tareas(self, accion):
        if accion == "nueva":
            e = self._tareas_alta
            if e is not None:
                e.grab_focus()
            return True
        if accion == "buscar":
            e = self._tareas_busca
            if e is not None:
                e.grab_focus()
            return True
        if accion == "ayuda":
            self._mostrar_ayuda_tareas()
            return True
        uids = list(self._tareas_uids or [])
        if accion == "abajo":
            if not uids:
                return True
            if self._tareas_sel in uids:
                i = min(len(uids) - 1, uids.index(self._tareas_sel) + 1)
            else:
                i = 0
            self._tareas_sel = uids[i]
            self._recargar()
            return True
        if accion == "arriba":
            if not uids:
                return True
            if self._tareas_sel in uids:
                i = max(0, uids.index(self._tareas_sel) - 1)
            else:
                i = 0
            self._tareas_sel = uids[i]
            self._recargar()
            return True
        if accion == "completar":
            if self._tareas_sel:
                self._toggle_tarea(self._tareas_sel, True)
            return True
        if accion == "editar":
            e = getattr(self, "_tareas_tit_e", None)
            if e is not None:
                e.grab_focus()
            elif self._tareas_sel:
                self._recargar()
            return True
        if accion == "papelera":
            if self._tareas_sel:
                self._al_borrar_tarea(self._tareas_sel)
            return True
        return False

    def _mostrar_ayuda_tareas(self):
        lineas = [f"{k}  {d}" for k, d in atajos.ayuda()]
        dlg = Adw.AlertDialog(
            heading=tx.ATAJOS_TAREAS_TIT,
            body=tx.ATAJOS_TAREAS_SUB + "\n\n" + "\n".join(lineas),
        )
        dlg.add_response("ok", tx.BTN_OK)
        dlg.set_default_response("ok")
        dlg.choose(self, None, lambda *_a: None)

    def _al_rec_listo(self, rid):
        recordatorios.completar(rid)
        self.aviso(tx.REC_LISTO, check=True)
        self._recargar()

    def _al_rec_posponer(self, rid):
        recordatorios.posponer(rid)
        self.aviso(tx.REC_EN_10)
        self._recargar()

    def _pag_historial(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("historial", tx.HIST_SUB))

        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.HIST_BUSCAR)
        busca.set_text(self._hist_q)
        busca.set_hexpand(True)
        busca.connect("search-changed", self._al_buscar)
        busca.connect("activate", lambda *_: self._flush_hist())
        self._hist_busca = busca
        cab.append(busca)
        mb = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic")
        mb.set_always_show_arrow(False)
        mb.add_css_class("boton-ghost")
        mb.add_css_class("menu-mas")
        _marcar_accion(mb)
        pop = Gtk.Popover()
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.append(_boton(tx.HIST_RESUMIR, "boton-vidrio",
                          lambda p=pop: (p.popdown(), self._abrir_resumir(origen="sel"))))
        col.append(_boton(tx.HIST_HOY, "boton-vidrio",
                          lambda p=pop: (p.popdown(), self._abrir_resumir(origen="hoy"))))
        col.append(_boton(tx.HIST_PEGAR, "boton-vidrio",
                          lambda p=pop: (p.popdown(), self._abrir_resumir(origen="pegar"))))
        sub = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for lab, fmt in (("PDF", "pdf"), (tx.FMT_DOCX, "docx"), ("Markdown", "md"),
                         (tx.FMT_TXT, "txt")):
            sub.append(_boton(
                lab, "boton-vidrio",
                lambda f=fmt, p=pop: (p.popdown(), self._exportar_hist(f)),
            ))
        exp = Gtk.Expander(label=tx.NOTAS_MENU_GUARDAR)
        exp.add_css_class("mas-opciones")
        exp.set_child(sub)
        col.append(exp)
        pop.set_child(col)
        mb.set_popover(pop)
        cab.append(mb)
        root.append(cab)

        self._hist_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._hist_card.set_hexpand(True)
        self._hist_card.set_size_request(0, -1)
        self._llenar_hist()
        root.append(self._hist_card)
        return root if embebido else self._scroll(root)
    def _llenar_hist(self):
        card = self._hist_card
        hijo = card.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            card.remove(hijo)
            hijo = nxt
        entradas = historial.buscar(self._hist_q)
        if not entradas:
            if self._hist_q:
                msg = tx.HIST_VACIO_Q
            else:
                msg = tx.HIST_VACIO
            card.append(_lab(msg, "vacio", wrap=True))
            return
        primera = not self._ids_hist_vistos
        # Tope: cientos de filas trababan la página al llegar y al moverse con el teclado.
        limite = getattr(self, "_hist_limite", HIST_FILAS)
        for e in entradas[:limite]:
            fila = self._fila_hist(e)
            hid = e.get("_i")
            if (not primera) and hid not in self._ids_hist_vistos:
                fila.add_css_class("item-entra")
            if hid is not None:
                self._ids_hist_vistos.add(hid)
            card.append(fila)
        if len(entradas) > limite:
            def mas():
                self._hist_limite = limite + HIST_FILAS
                self._llenar_hist()
            card.append(_boton(tx.VER_MAS_N.format(n=len(entradas) - limite), "boton-vidrio", mas))

    def _al_buscar(self, entry):
        self._hist_q = entry.get_text() or ""
        self._hist_limite = HIST_FILAS
        if self._hist_tid:
            GLib.source_remove(self._hist_tid)
        self._hist_tid = GLib.timeout_add(BUSCA_MS, self._flush_hist)

    def _flush_hist(self):
        self._hist_tid = 0
        self._llenar_hist()
        return False

    def _fila_hist(self, e):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.add_css_class("fila-hover-acc")
        fila.add_css_class("tarjeta-hist")
        fila.set_hexpand(True)
        fila.set_halign(Gtk.Align.FILL)
        fila.set_size_request(0, -1)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        col.append(_lab(e.get("texto") or "", "cuerpo", wrap=True, lineas=4))
        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        chip_f = Gtk.Box()
        chip_f.add_css_class("chip-meta")
        chip_f.add_css_class("chip-fecha-hist")
        chip_f.append(_lab(formatear_fecha(e.get("fecha")), "meta"))
        chip_a = Gtk.Box()
        chip_a.add_css_class("chip-meta")
        chip_a.append(_lab(e.get("app") or "—", "meta"))
        meta.append(chip_f)
        meta.append(chip_a)
        col.append(meta)
        fila.append(col)
        texto = e.get("texto") or ""
        idx = e.get("_i")
        # Copiar como ícono (hover)
        try:
            cop = Gtk.Button.new_from_icon_name("edit-copy-symbolic")
        except Exception:
            cop = Gtk.Button(label="⎘")
        cop.add_css_class("boton-icono")
        cop.set_tooltip_text(tx.HIST_COPIAR)
        cop.connect("clicked", lambda *_a, t=texto: self._copiar(t))
        _marcar_accion(cop, lambda t=texto: self._copiar(t))
        fila.append(cop)
        mb = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic")
        mb.set_always_show_arrow(False)
        mb.add_css_class("boton-ghost")
        mb.add_css_class("menu-mas")
        _marcar_accion(mb)
        pop = Gtk.Popover()
        menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        menu.append(_boton(
            tx.HIST_RESUMIR, "boton-vidrio",
            lambda t=texto, p=pop: (p.popdown(), self._abrir_resumir(origen="pegar", pegado=t)),
        ))
        menu.append(_boton(
            tx.HIST_BORRAR, "boton-vidrio boton-peligro",
            lambda i=idx, t=texto, p=pop: (p.popdown(), self._confirmar_borrar(i, t)),
        ))
        pop.set_child(menu)
        mb.set_popover(pop)
        fila.append(mb)
        return fila
    def _exportar_hist(self, fmt):
        if self._hist_sel:
            entradas = [e for e in historial.leer() if e.get("_i") in self._hist_sel]
            titulo = tx.DICTADOS_SEL
        else:
            dia = paths.hoy().isoformat()
            entradas = [
                e for e in historial.leer()
                if str(e.get("fecha") or "").startswith(dia)
            ]
            titulo = tx.DICTADOS_HOY
        r = exportar.exportar_dictados(entradas, formato=fmt, titulo=titulo)
        self._aviso_export(r)

    def _al_sel_hist(self, idx, on):
        if idx is None:
            return
        if on:
            self._hist_sel.add(idx)
        else:
            self._hist_sel.discard(idx)

    def _copiar(self, texto):
        if clipboard.copiar(texto):
            self.aviso(tx.COPIADO, check=True)
        else:
            self.aviso(tx.NO_PUDE_COPIAR_WL)

    def _confirmar_borrar(self, idx, texto):
        dlg = Adw.AlertDialog(
            heading=tx.BORRAR_DICTADO_TIT,
            body=truncar(texto, 180),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BTN_BORRAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            entrada = None
            for e in historial.leer():
                if e.get("_i") == idx:
                    entrada = e
                    break
            if entrada is None:
                entrada = {"_i": idx, "texto": texto}
            self._tras_borrar(papelera.tirar_historial(entrada))

        dlg.choose(self, None, done)

    def _pag_gastos(self):
        u = gasto.unificado()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        root.add_css_class("pagina")
        root.append(self._cabecera_pagina("gastos", tx.GASTOS_SUB))

        total = u.get("mes_p") or {}
        frac = float(u.get("fraccion") or 0)
        alerta = frac >= 1.0
        aviso80 = (not alerta) and frac >= gasto.AVISO_FRAC
        tcard = _tarjeta()
        tcard.append(_lab(tx.GASTOS_PRESU, "etiqueta"))
        usd_mes = formatear_usd(total.get("total") or 0, 2)
        tope = formatear_usd(u.get("presupuesto") or gasto.presupuesto_mes(), 0)
        tcard.append(_lab(tx.GASTOS_DE.format(usd=usd_mes, tope=tope), "cuerpo"))
        tcard.append(self._barra_frac(min(1.0, frac), alerta=alerta or aviso80))
        pct = f"{min(999, int(round(frac * 100)))} %"
        extra = (" · " + tx.GASTOS_TOPE) if alerta else (" · " + tx.GASTOS_AVISO80 if aviso80 else "")
        tcard.append(_lab(pct + extra, "meta"))
        proy = formatear_usd(u.get("proyeccion") or 0, 2)
        tcard.append(_lab(tx.GASTOS_PROY.format(proy=proy), "meta", wrap=True))
        for a in u.get("avisos") or []:
            tcard.append(_lab(a, "alerta", wrap=True))
        tcard.append(_lab(u.get("nota_groq") or "", "meta", wrap=True))
        root.append(tcard)

        def _card_periodo(titulo, bloque):
            card = _tarjeta()
            card.append(_lab(titulo, "etiqueta"))
            filas = (
                (tx.GASTOS_CLAUDE_TEXTO, bloque.get("claude_texto") or 0, False),
                (tx.GASTOS_CLAUDE_VISION, bloque.get("claude_vision") or 0, False),
                (tx.GASTOS_GROQ, bloque.get("groq") or 0, True),
            )
            for i, (nom, usd, est) in enumerate(filas):
                if i:
                    card.append(_sep())
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                lab = _lab(nom, "cuerpo")
                lab.set_hexpand(True)
                lab.set_xalign(0)
                try:
                    lab.set_ellipsize(Pango.EllipsizeMode.END)
                except Exception:
                    pass
                fila.append(lab)
                n = float(usd or 0)
                dec = 2 if abs(n) < 0.00005 else 4
                fila.append(_lab(formatear_usd(n, dec) + " USD", "meta"))
                card.append(fila)
                if est:
                    card.append(_lab(tx.GASTOS_ESTIM, "meta", wrap=True))
            card.append(_sep())
            tot_n = float(bloque.get("total") or 0)
            tot_dec = 2 if abs(tot_n) < 0.00005 else 4
            tot = _lab(tx.GASTOS_TOTAL.format(usd=formatear_usd(tot_n, tot_dec)), "cuerpo")
            card.append(tot)
            return card

        cols = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        cols.set_hexpand(True)
        for titulo, clave in ((tx.GASTOS_HOY, "hoy"), (tx.GASTOS_MES, "mes_p"), (tx.GASTOS_30, "d30")):
            c = _card_periodo(titulo, u.get(clave) or {})
            c.set_hexpand(True)
            cols.append(c)
        root.append(cols)
        return self._scroll(root)

    def _pag_diccionario(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("diccionario", tx.DICC_SUB))

        form = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        mal = _entry(tx.DICC_MAL)
        bien = _entry(tx.DICC_BIEN)
        mal.connect("activate", lambda *_: bien.grab_focus())
        bien.connect("activate", lambda *_: self._agregar_override(mal.get_text(), bien.get_text()))
        form.append(mal)
        form.append(bien)
        form.append(_boton(tx.AGREGAR, "boton-principal",
                           lambda: self._agregar_override(mal.get_text(), bien.get_text())))
        if embebido:
            alta = _tarjeta()
            alta.append(_lab(tx.DICCIONARIO, "titulo-seccion"))
            alta.append(_lab(tx.DICC_SUB, "meta", wrap=True))
            alta.append(form)
            root.append(alta)
        else:
            root.append(form)

        pares = diccionario.leer()
        card = _tarjeta()
        if not pares:
            card.append(_lab(
                tx.DICC_VACIO,
                "vacio", wrap=True,
            ))
        else:
            for i, (a, b) in enumerate(pares):
                if i:
                    card.append(_sep())
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(6)
                fila.set_margin_bottom(6)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(a, "cuerpo", wrap=True))
                col.append(_lab("→  " + b, "meta", wrap=True))
                fila.append(col)
                fila.append(_boton(tx.BTN_BORRAR, "boton-vidrio boton-peligro",
                                   lambda x=a: self._confirmar_borrar_override(x)))
                card.append(fila)
        root.append(card)
        return root if embebido else self._scroll(root)

    def _agregar_override(self, mal, bien):
        mal, bien = (mal or "").strip(), (bien or "").strip()
        if not mal or not bien:
            self.aviso(tx.COMPLETA_DOS)
            return
        pares = [(a, b) for a, b in diccionario.leer() if a != mal]
        pares.append((mal, bien))
        try:
            diccionario.guardar(pares)
        except (OSError, ValueError, FileNotFoundError) as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.GUARDADO_BACKUP, check=True)
        self._recargar()

    def _confirmar_borrar_override(self, mal):
        self._dialogo_borrar(
            tx.SACAR_CORRECCION,
            mal,
            lambda: self._borrar_override(mal),
        )

    def _borrar_override(self, mal):
        try:
            pid = papelera.tirar_diccionario(mal)
        except (OSError, ValueError, FileNotFoundError) as err:
            self.aviso(error_humano(err))
            return
        self._tras_borrar(pid)

    def _fila_export_dictado(self, texto_estado):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.set_valign(Gtk.Align.CENTER)
        lab = _lab(texto_estado, "meta", wrap=True)
        lab.set_hexpand(True)
        fila.append(lab)
        fila.append(_boton(tx.BTN_PROBAR, "boton-vidrio", self._abrir_probar_dictado))
        return fila

    def _abrir_probar_dictado(self):
        from flow_lexa.export_dictado import simular_frase, ventana_activa
        dlg = Adw.AlertDialog(heading=tx.PROBAR_TIT, body=tx.PROBAR_DET)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        campo = _entry(tx.PROBAR_CAMPO)
        out = _lab("", "cuerpo", wrap=True)
        estilo_l = _lab("", "meta", wrap=True)

        def _set(lab, t):
            if hasattr(lab, "set_texto"):
                lab.set_texto(t)
            else:
                lab.set_text(t)

        def probar():
            frase = campo.get_text() or ""
            clase, titulo = ventana_activa()
            r = simular_frase(frase, clase=clase, titulo=titulo)
            if not frase.strip():
                _set(out, "")
                _set(estilo_l, "")
                return
            if r.get("cambio") or r.get("exacto"):
                _set(out, r.get("texto") or "")
            else:
                _set(out, tx.PROBAR_SIN_CAMBIO)
            _set(estilo_l, tx.PROBAR_ESTILO.format(estilo=r.get("estilo") or "normal"))

        campo.connect("activate", lambda *_: probar())
        box.append(campo)
        box.append(_boton(tx.BTN_PROBAR, "boton-principal", probar))
        box.append(out)
        box.append(estilo_l)
        dlg.set_extra_child(box)
        dlg.add_response("close", tx.BTN_CERRAR)
        dlg.set_close_response("close")
        dlg.choose(self, None, lambda *_a: None)

    def _pag_snippets(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("snippets", tx.SNIP_SUB))
        else:
            root.append(_lab(tx.SNIP_SUB, "sub-pagina", wrap=True))
        root.append(self._fila_export_dictado(tx.SNIP_USA))

        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        trig = _entry(tx.DISPARADOR_EJ)
        exp = Gtk.TextView()
        exp.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        exp.set_size_request(-1, px(80))
        trig.connect("activate", lambda *_: self._agregar_snip(trig, exp))
        form.append(trig)
        form.append(_caja_texto(exp, 80))
        form.append(_boton(tx.AGREGAR, "boton-principal",
                           lambda: self._agregar_snip(trig, exp)))
        root.append(form)

        items = store.listar_snippets()
        card = _tarjeta()
        if not items:
            card.append(_lab(
                tx.SNIP_VACIO,
                "vacio", wrap=True,
            ))
        else:
            for i, s in enumerate(items):
                if i:
                    card.append(_sep())
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(6)
                fila.set_margin_bottom(6)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(s["trigger"], "cuerpo", wrap=True))
                col.append(_lab(s["expansion"].replace("\n", " ↵ "), "meta", wrap=True, lineas=3))
                fila.append(col)
                fila.append(_boton(tx.BTN_BORRAR, "boton-vidrio boton-peligro",
                                   lambda sid=s["id"], t=s["trigger"]: self._confirmar_borrar_snip(sid, t)))
                card.append(fila)
        root.append(card)
        return root if embebido else self._scroll(root)

    def _agregar_snip(self, trig, view):
        buf = view.get_buffer()
        start, end = buf.get_start_iter(), buf.get_end_iter()
        expansion = buf.get_text(start, end, True)
        try:
            store.agregar_snippet(trig.get_text(), expansion)
        except ValueError:
            self.aviso(tx.ERR_COMPLETA_DISPARADOR)
            return
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_SNIP, check=True)
        self._recargar()

    def _confirmar_borrar_snip(self, sid, trigger):
        self._dialogo_borrar(
            tx.BORRAR_SNIPPET_TIT,
            trigger,
            lambda: self._borrar_snip(sid),
        )

    def _borrar_snip(self, sid):
        self._tras_borrar(papelera.tirar_snippet(sid))

    def _pag_estilos(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("estilos", tx.ESTILOS_SUB))
        else:
            root.append(_lab(tx.ESTILOS_SUB, "sub-pagina", wrap=True))
        root.append(self._fila_export_dictado(tx.ESTILOS_USA))

        form = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        patron = _entry(tx.PATRON_EJ)
        combo = Gtk.DropDown.new_from_strings(list(store.ESTILOS_VALIDOS))
        combo.add_css_class("combo-vidrio")
        combo.set_sensitive(True)
        try:
            combo.set_cursor_from_name("pointer")
        except Exception:
            pass
        combo.set_valign(Gtk.Align.CENTER)
        combo.set_size_request(-1, px(40))
        combo.set_selected(0)
        patron.connect("activate", lambda *_: self._agregar_est(patron.get_text(), combo))
        form.append(patron)
        form.append(combo)
        form.append(_boton(tx.AGREGAR, "boton-principal",
                           lambda: self._agregar_est(patron.get_text(), combo)))
        root.append(form)

        reglas = store.listar_estilos()
        card = _tarjeta()
        for i, r in enumerate(reglas):
            if i:
                card.append(_sep())
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fila.set_margin_top(6)
            fila.set_margin_bottom(6)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            col.set_size_request(0, -1)
            col.append(_lab(r["patron"], "cuerpo", wrap=True))
            col.append(_lab(r["estilo"], "meta"))
            fila.append(col)
            fila.append(_boton(tx.BTN_BORRAR, "boton-vidrio boton-peligro",
                               lambda eid=r["id"], t=r["patron"]: self._confirmar_borrar_est(eid, t)))
            card.append(fila)
        root.append(card)
        return root if embebido else self._scroll(root)

    def _agregar_est(self, patron, combo):
        estilo = store.ESTILOS_VALIDOS[int(combo.get_selected())]
        try:
            store.agregar_estilo(patron, estilo)
        except ValueError:
            self.aviso(tx.ERR_COMPLETA_ESTILO)
            return
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_ESTILO, check=True)
        self._recargar()

    def _confirmar_borrar_est(self, eid, patron):
        self._dialogo_borrar(
            tx.BORRAR_ESTILO_TIT,
            patron,
            lambda: self._borrar_est(eid),
        )

    def _borrar_est(self, eid):
        self._tras_borrar(papelera.tirar_estilo(eid))

    def _dialogo_borrar(self, heading, body, al_ok):
        dlg = Adw.AlertDialog(heading=heading, body=truncar(body, 180) or "")
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BTN_BORRAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            al_ok()

        dlg.choose(self, None, done)

    def _pag_papelera(self):
        return self._scroll(self._cuerpo_papelera(con_titulo=True))

    def _cuerpo_papelera(self, con_titulo=False):
        """Contenido de la papelera (también sección dentro de Ajustes)."""
        items = papelera.listar()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if con_titulo:
            root.add_css_class("pagina")
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        cabeza.set_hexpand(True)
        if con_titulo:
            tit = self._cabecera_pagina(
                "papelera", tx.PAPELERA_SUB.format(n=papelera.dias_retencion()),
            )
        else:
            tit = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            tit.append(_lab(
                tx.PAPELERA_SUB.format(n=papelera.dias_retencion()), "meta", wrap=True,
            ))
        tit.set_hexpand(True)
        cabeza.append(tit)
        if items:
            vaciar = _boton(tx.PAPELERA_VACIAR_LARGO, "boton-vidrio boton-peligro", self._confirmar_vaciar)
            vaciar.set_halign(Gtk.Align.END)
            vaciar.set_valign(Gtk.Align.CENTER)
            cabeza.append(vaciar)
        root.append(cabeza)
        if not items:
            card = _tarjeta()
            card.append(_lab(tx.PAPELERA_VACIA_DET, "vacio", wrap=True))
            root.append(card)
            return root
        card = _tarjeta()
        for i, it in enumerate(items):
            if i:
                card.append(_sep())
            card.append(self._fila_papelera(it))
        root.append(card)
        return root

    def _fila_papelera(self, it):
        fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        fila.set_hexpand(True)
        fila.set_margin_top(8)
        fila.set_margin_bottom(8)
        meta = (
            f"{it.get('etiqueta_tipo') or it.get('tipo')}  ·  "
            f"{formatear_fecha(it.get('borrado_en'))}  ·  {it.get('plazo')}"
        )
        fila.append(_lab(meta, "meta"))
        fila.append(_lab(it.get("titulo") or "—", "cuerpo", wrap=True, lineas=2))
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.set_halign(Gtk.Align.END)
        acc.append(_boton(tx.PAPELERA_RESTAURAR, "boton-vidrio",
                          lambda i=it["id"]: self._al_restaurar(i)))
        acc.append(_boton(tx.PAPELERA_ELIMINAR_SIEMPRE, "boton-vidrio boton-peligro",
                          lambda i=it["id"], t=it.get("titulo") or "": self._confirmar_eliminar(i, t)))
        fila.append(acc)
        return fila

    def _al_restaurar(self, pid):
        try:
            ok = papelera.restaurar(pid)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        if ok:
            self._undo_ids = [x for x in self._undo_ids if x != int(pid)]
            self.aviso(tx.RESTAURADO, check=True)
            self._recargar()
        else:
            self.aviso(tx.NO_RESTAURAR)

    def _confirmar_eliminar(self, pid, titulo):
        dlg = Adw.AlertDialog(
            heading=tx.ELIMINAR_SIEMPRE_TIT,
            body=tx.ELIMINAR_BODY.format(titulo=truncar(titulo, 80)),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.PAPELERA_ELIMINAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            if papelera.eliminar_para_siempre(pid):
                self._undo_ids = [x for x in self._undo_ids if x != int(pid)]
                self.aviso(tx.ELIMINADO)
                self._recargar()
            else:
                self.aviso(tx.NO_ELIMINAR)

        dlg.choose(self, None, done)

    def _confirmar_vaciar(self):
        dlg = Adw.AlertDialog(
            heading=tx.VACIAR_PAPELERA_TIT,
            body=tx.VACIAR_PAPELERA_BODY,
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.PAPELERA_VACIAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            n = papelera.vaciar()
            self._undo_ids = []
            self._ocultar_deshacer()
            self.aviso(tx.PAPELERA_OK_VACIA if n else tx.PAPELERA_YA_VACIA)
            self._recargar()

        dlg.choose(self, None, done)

    def _fila_sw(self, titulo, detalle, activo, al_cambiar, icono=None):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        fila.add_css_class("fila-interruptor")
        fila.add_css_class("fila-ajustes")
        fila.set_hexpand(True)
        fila.set_valign(Gtk.Align.CENTER)
        fila.set_size_request(0, -1)
        if icono:
            img = Gtk.Image.new_from_icon_name(icono)
            img.add_css_class("fila-ajustes-icono")
            img.set_pixel_size(px(20))
            img.set_valign(Gtk.Align.CENTER)
            fila.append(img)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_hexpand(True)
        col.set_valign(Gtk.Align.CENTER)
        col.set_size_request(0, -1)
        col.append(_lab(titulo, "fila-ajustes-tit", wrap=True))
        sub = (detalle or "").strip() or " "
        col.append(_lab(sub, "fila-ajustes-sub", wrap=True))
        sw = Interruptor(active=bool(activo))
        sw.set_valign(Gtk.Align.CENTER)
        sw.set_etiqueta(titulo)
        sw.connect("notify::active", al_cambiar)
        conectar_fila(fila, sw, zona=col)
        fila.append(col)
        fila.append(sw)
        return fila, sw

    def _fila_ajustes(self, titulo, detalle="", icono=None, control=None):
        """Fila tipo macOS: ícono + título/subtítulo + control a la derecha."""
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        fila.add_css_class("fila-ajustes")
        fila.set_hexpand(True)
        fila.set_valign(Gtk.Align.CENTER)
        fila.set_size_request(0, -1)
        if icono:
            img = Gtk.Image.new_from_icon_name(icono)
            img.add_css_class("fila-ajustes-icono")
            img.set_pixel_size(px(20))
            img.set_valign(Gtk.Align.CENTER)
            fila.append(img)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_hexpand(True)
        col.set_valign(Gtk.Align.CENTER)
        col.set_size_request(0, -1)
        col.append(_lab(titulo, "fila-ajustes-tit", wrap=True))
        sub = (detalle or "").strip() or " "
        col.append(_lab(sub, "fila-ajustes-sub", wrap=True))
        fila.append(col)
        if control is not None:
            try:
                control.set_valign(Gtk.Align.CENTER)
                control.set_halign(Gtk.Align.END)
            except Exception:
                pass
            fila.append(control)
        return fila

    def _ctrl_unidad(self, valor, unidad, al_guardar, ancho=3):
        """Control compacto alineado a la derecha: valor + unidad (ej. '4 h')."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        box.add_css_class("ctrl-unidad")
        box.set_halign(Gtk.Align.END)
        box.set_valign(Gtk.Align.CENTER)
        e = Gtk.Entry()
        e.add_css_class("campo")
        e.add_css_class("campo-compacto")
        e.set_text(str(valor))
        e.set_width_chars(ancho)
        e.set_max_width_chars(ancho + 1)
        e.set_hexpand(False)
        e.set_halign(Gtk.Align.END)
        try:
            e.set_alignment(1.0)
        except Exception:
            pass
        e.set_valign(Gtk.Align.CENTER)
        e.connect("activate", lambda *_: al_guardar(e))
        e.connect("notify::has-focus", lambda ent, *_a: (
            None if ent.has_focus() else al_guardar(ent)
        ))
        box.append(e)
        ulab = _lab(unidad, "unidad-ctrl")
        ulab.set_valign(Gtk.Align.CENTER)
        box.append(ulab)
        return box, e

    def _ctrl_hora_popover(self, hh, mm, al_guardar):
        """Botón compacto '08:00' que abre un popover de hora."""
        btn = Gtk.MenuButton()
        btn.add_css_class("boton-hora")
        btn.add_css_class("boton-vidrio")
        btn.set_label(f"{int(hh):02d}:{int(mm):02d}")
        btn.set_halign(Gtk.Align.END)
        btn.set_valign(Gtk.Align.CENTER)
        try:
            btn.set_cursor_from_name("pointer")
        except Exception:
            pass
        pop = Gtk.Popover()
        pop.add_css_class("popover-hora")
        col = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        col.set_margin_top(8)
        col.set_margin_bottom(8)
        col.set_margin_start(10)
        col.set_margin_end(10)
        spin_h = Gtk.SpinButton.new_with_range(0, 23, 1)
        spin_h.set_value(int(hh))
        spin_h.add_css_class("hora-compacta")
        spin_m = Gtk.SpinButton.new_with_range(0, 59, 5)
        spin_m.set_value(int(mm))
        spin_m.add_css_class("hora-compacta")

        def _aplicar(*_a):
            try:
                h = int(spin_h.get_value())
                m = int(spin_m.get_value())
            except Exception:
                return
            btn.set_label(f"{h:02d}:{m:02d}")
            al_guardar(h, m)

        spin_h.connect("value-changed", _aplicar)
        spin_m.connect("value-changed", _aplicar)
        col.append(spin_h)
        col.append(_lab(":", "meta"))
        col.append(spin_m)
        pop.set_child(col)
        btn.set_popover(pop)
        _marcar_accion(btn)
        return btn

    def _pag_ajustes(self):
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.set_hexpand(True)
        root.set_vexpand(True)

        aside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        aside.add_css_class("ajustes-lado")
        aside.append(_lab(tx.TITULO_PAGINA["ajustes"], "titulo-pagina"))
        lista = Gtk.ListBox()
        lista.add_css_class("lista-ajustes")
        lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        cats = (
            ("general", tx.AJUSTES_CAT_GENERAL, "preferences-system-symbolic"),
            ("claves", tx.AJUSTES_CAT_CLAVES, "dialog-password-symbolic"),
            ("lexa_voz", tx.AJUSTES_CAT_LEXA, "audio-input-microphone-symbolic"),
            ("dictado", tx.AJUSTES_CAT_DICTADO, "document-edit-symbolic"),
            ("calendario", tx.AJUSTES_CAT_CAL, "x-office-calendar-symbolic"),
            ("privacidad", tx.AJUSTES_CAT_PRIV, "security-high-symbolic"),
            ("sistema", tx.AJUSTES_CAT_SIST, "computer-symbolic"),
            ("papelera", tx.AJUSTES_CAT_PAPELERA, "user-trash-symbolic"),
        )
        stack = Gtk.Stack()
        stack.set_hexpand(True)
        stack.set_vexpand(True)
        # Solo la página visible manda el ancho: una página ancha no recorta las demás.
        stack.set_hhomogeneous(False)
        stack.set_vhomogeneous(False)
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_duration(160 if self._debe_animar() else 0)
        builders = {
            "general": self._ajustes_general,
            "lexa_voz": self._ajustes_voz_atajos,
            "dictado": self._ajustes_dictado_grab,
            "calendario": self._ajustes_calendario,
            "claves": self._ajustes_claves,
            "privacidad": self._ajustes_privacidad,
            "sistema": self._ajustes_sistema,
            "papelera": self._ajustes_papelera,
        }
        pend_cat, titulos_cat = set(), {}
        for clave, titulo, icono in cats:
            row = Gtk.ListBoxRow()
            row.clave = clave
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.add_css_class("fila-ajuste-cat")
            box.append(_lab(titulo, "cuerpo"))
            row.set_child(box)
            lista.append(row)
            # Perezoso: cada categoría se arma al abrirla (antes se armaban las 8 juntas).
            stack.add_named(Gtk.Box(), clave)
            pend_cat.add(clave)
            titulos_cat[clave] = titulo

        def construir_cat(clave):
            if clave not in pend_cat:
                return
            pend_cat.discard(clave)
            try:
                with perf.medir(f"ajustes/{clave} (primera vez)", "NAV"):
                    vista = builders[clave]()
            except Exception:
                vista = Gtk.Box()
                vista.append(_lab(titulos_cat.get(clave) or clave, "titulo-seccion"))
            vieja = stack.get_child_by_name(clave)
            if vieja is not None:
                stack.remove(vieja)
            stack.add_named(self._scroll(vista), clave)

        self._ajustes_construir = construir_cat

        def al_sel(_lb, row):
            if row is None or not hasattr(row, "clave"):
                return
            construir_cat(row.clave)
            stack.set_visible_child_name(row.clave)
            self._pestana["ajustes"] = row.clave
            if self._pagina == "ajustes" and row.clave in tx.TITULO_PAGINA:
                self.set_title(tx.titulo_ventana(row.clave))

        lista.connect("row-selected", al_sel)
        aside.append(lista)
        root.append(aside)
        root.append(stack)
        self._ajustes_stack = stack
        self._ajustes_lista = lista
        self._stacks_pestana["ajustes"] = stack
        activa = self._pestana.get("ajustes") or "general"
        if activa not in builders:
            activa = "general"
        self._pestana["ajustes"] = activa
        # seleccionar fila
        i = 0
        child = lista.get_first_child()
        while child is not None:
            if getattr(child, "clave", None) == activa:
                lista.select_row(child)
                break
            child = child.get_next_sibling()
            i += 1
        construir_cat(activa)
        stack.set_visible_child_name(activa)
        return root

    def _ajustes_caja(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        box.add_css_class("pagina")
        return box

    def _ajustes_general(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_GENERAL, "titulo-pagina"))
        sil = _tarjeta()
        fila_sil, sw_sil = self._fila_sw(
            tx.MODO_SILENCIO, tx.MODO_SILENCIO_DET,
            ajustes.modo_silencio(), self._al_modo_silencio,
            icono="notifications-disabled-symbolic",
        )
        sil.append(fila_sil)
        box.append(sil)
        tema = _tarjeta()
        chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chips.add_css_class("segmento")
        chips.set_homogeneous(True)
        actual = ajustes.tema()
        self._tema_chips = []
        for clave, lab in (
            ("sistema", tx.TEMA_SISTEMA),
            ("claro", tx.TEMA_CLARO),
            ("oscuro", tx.TEMA_OSCURO),
        ):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == actual:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_tema(c))
            chips.append(b)
            self._tema_chips.append((clave, b))
        tema.append(self._fila_ajustes(
            tx.TEMA, tx.TEMA_DET,
            icono="preferences-desktop-appearance-symbolic", control=chips,
        ))
        box.append(tema)
        icard = _tarjeta()
        ichips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        ichips.add_css_class("segmento")
        ichips.set_homogeneous(True)
        guardado = (ajustes.leer("idioma") or "").strip().lower()
        idioma_sel = guardado if guardado in tx.IDIOMAS else tx.IDIOMA_ACTUAL
        self._idioma_chips = []
        for clave, lab in (("es", tx.IDIOMA_APP_ES), ("en", tx.IDIOMA_APP_EN)):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == idioma_sel:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_idioma(c))
            ichips.append(b)
            self._idioma_chips.append((clave, b))
        icard.append(self._fila_ajustes(
            tx.IDIOMA_APP, tx.IDIOMA_APP_DET,
            icono="preferences-desktop-locale-symbolic", control=ichips,
        ))
        box.append(icard)
        mcard = _tarjeta()
        fila_m, sw = self._fila_sw(
            tx.REDUCIR, tx.REDUCIR_DET2,
            ajustes.reducir_movimiento(), self._al_reducir,
            icono="preferences-desktop-accessibility-symbolic",
        )
        mcard.append(fila_m)
        box.append(mcard)
        scard = _tarjeta()
        fila_s, sw_s = self._fila_sw(
            tx.SONIDO_REC,
            tx.SONIDO_REC_DET,
            ajustes.sonido_recordatorio() and not ajustes.modo_silencio(),
            self._al_sonido,
            icono="audio-volume-high-symbolic",
        )
        scard.append(fila_s)
        self._sw_sonido = sw_s
        sw_s.set_sensitive(not ajustes.modo_silencio())
        box.append(scard)
        ocard = _tarjeta()
        ctl_o = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ctl_o.set_valign(Gtk.Align.CENTER)
        self._lab_obsidian = Gtk.Label(label="")
        self._lab_obsidian.add_css_class("meta")
        self._lab_obsidian.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self._lab_obsidian.set_max_width_chars(28)
        ctl_o.append(self._lab_obsidian)
        ctl_o.append(_boton(tx.OBSIDIAN_ELEGIR, "boton-vidrio", self._elegir_obsidian))
        self._btn_obsidian_quitar = _boton(
            tx.OBSIDIAN_QUITAR, "boton-vidrio", self._quitar_obsidian)
        ctl_o.append(self._btn_obsidian_quitar)
        ocard.append(self._fila_ajustes(
            tx.OBSIDIAN_CARPETA, tx.OBSIDIAN_CARPETA_DET,
            icono="folder-symbolic", control=ctl_o,
        ))
        box.append(ocard)
        self._refrescar_obsidian()
        arr = _tarjeta()
        btn_arr = _boton(tx.ARRANQUE_REABRIR, "boton-vidrio", self._reabrir_arranque)
        arr.append(self._fila_ajustes(
            tx.ARRANQUE_TIT, tx.RECORRIDO_DET,
            icono="help-about-symbolic", control=btn_arr,
        ))
        box.append(arr)
        acard = _tarjeta()
        fila_a, sw_a = self._fila_sw(
            tx.ACT_SW, tx.ACT_SW_DET, ajustes.avisar_actualizacion(),
            self._al_avisar_actualizacion, icono="software-update-available-symbolic",
        )
        acard.append(fila_a)
        self._btn_buscar_act = _boton(tx.ACT_BUSCAR, "boton-vidrio", self._al_buscar_actualizacion)
        acard.append(self._fila_ajustes(
            tx.ACT_TIT, "", icono="view-refresh-symbolic", control=self._btn_buscar_act,
        ))
        acard.append(_lab(tx.ACT_VERSION.format(v=actualizar.version_instalada()), "meta"))
        box.append(acard)
        return box

    def _ajustes_lexa_voz(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_LEXA, "titulo-pagina"))
        kcard = _tarjeta()
        for i, (tecla, desc) in enumerate(lexa.ATAJOS):
            if i:
                kcard.append(_sep())
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            fila.add_css_class("fila-atajo")
            lab = _lab(desc, "fila-ajustes-tit")
            lab.set_hexpand(True)
            fila.append(lab)
            if desc == "Lexa":
                kbd = self._boton_keycap(
                    tecla_lexa.etiqueta(), lambda: self._cambiar_tecla_lexa())
                self._btn_tecla_lexa = kbd
            elif desc == tx.DICTADO_TIPO:
                kbd = self._boton_keycap(
                    arranque.teclas_dictado()[0],
                    lambda: self._cambiar_tecla_dictar())
                self._btn_tecla_dictar = kbd
            else:
                kbd = Gtk.Label(label=self._keycap_label(tecla))
                kbd.add_css_class("keycap")
                kbd.set_valign(Gtk.Align.CENTER)
            fila.append(kbd)
            kcard.append(fila)
        box.append(kcard)
        box.append(_lab(
            tx.TECLA_LEXA_NOTA,
            "meta", wrap=True))
        bcard = _tarjeta()
        bcard.set_visible(paths.cerebro_activo())
        self._card_confirmar_cerebro = bcard
        fila_c, sw_c = self._fila_sw(
            tx.CEREBRO_CONF,
            tx.CEREBRO_CONF_DET2,
            ajustes.confirmar_cerebro(), self._al_confirmar_cerebro,
            icono="object-select-symbolic",
        )
        bcard.append(fila_c)
        self._sw_confirmar_cerebro = sw_c
        box.append(bcard)
        return box

    def _ajustes_dictado(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_DICTADO, "titulo-pagina"))
        dcfg = dictado.leer()
        dcard = _tarjeta()
        fila_esc, sw_esc = self._fila_sw(
            tx.ESC_CANCELA, tx.ESC_DET2,
            dcfg.get("DICTADO_ESC") != "0",
            lambda sw, *_: self._al_dictado_sw("DICTADO_ESC", sw),
            icono="edit-undo-symbolic",
        )
        dcard.append(fila_esc)
        dcard.append(_sep())
        fila_ml, sw_ml = self._fila_sw(
            tx.MANOS_LIBRES, tx.MANOS_LIBRES_DET2,
            dcfg.get("DICTADO_MANOS_LIBRES") != "0",
            lambda sw, *_: self._al_dictado_sw("DICTADO_MANOS_LIBRES", sw),
            icono="input-touchpad-symbolic",
        )
        dcard.append(fila_ml)
        dcard.append(_sep())
        tope_box, max_e = self._ctrl_unidad(
            dcfg.get("DICTADO_MAX_SEGUNDOS") or "300", "s",
            lambda e: self._guardar_dictado_max(e.get_text()),
            ancho=4,
        )
        dcard.append(self._fila_ajustes(
            tx.TOPE_GRAB_TIT,
            tx.TOPE_GRAB_DET2,
            icono="media-playback-stop-symbolic", control=tope_box,
        ))
        self._sw_dictado_esc = sw_esc
        self._sw_dictado_ml = sw_ml
        self._entry_dictado_max = max_e
        box.append(dcard)
        idioma = gasto.leer_idioma()
        nombres = {"auto": tx.IDIOMA_AUTO, "es": tx.IDIOMA_ES, "en": tx.IDIOMA_EN}
        icard = _tarjeta()
        icard.append(self._fila_ajustes(
            tx.IDIOMA_FILA,
            nombres.get(idioma, idioma) or tx.DEL_SISTEMA,
            icono="preferences-desktop-locale-symbolic",
        ))
        box.append(icard)
        # Diccionario / atajos de texto / estilos: ahora son pestañas de Dictado
        mcard = _tarjeta()
        mcard.append(self._fila_ajustes(
            tx.DICT_HUB_MOVIDO_TIT, tx.DICT_HUB_MOVIDO_DET,
            icono="accessories-dictionary-symbolic",
            control=_boton(tx.DICT_HUB_IR, "boton-vidrio",
                           lambda: self.mostrar("dictado", pestana="diccionario")),
        ))
        box.append(mcard)
        return box

    def _unir_ajustes(self, base, otra, titulo, despues_de=None):
        """Mueve el contenido de otra sección (sin su título) dentro de base, bajo un subtítulo."""
        hijos = []
        h = otra.get_first_child()
        while h is not None:
            hijos.append(h)
            h = h.get_next_sibling()
        sub = _lab(titulo, "titulo-seccion")
        sub.set_halign(Gtk.Align.START)
        sub.set_margin_top(4)
        ancla = despues_de if despues_de is not None else base.get_last_child()
        base.insert_child_after(sub, ancla)
        ancla = sub
        for hijo in hijos[1:]:
            otra.remove(hijo)
            base.insert_child_after(hijo, ancla)
            ancla = hijo

    def _ajustes_dictado_grab(self):
        """Dictado y grabaciones en una sola página: lo básico arriba, el diccionario al final."""
        box = self._ajustes_dictado()
        box.get_first_child().set_label(tx.AJUSTES_CAT_DICTADO_GRAB)
        primera = box.get_first_child().get_next_sibling()
        self._unir_ajustes(box, self._ajustes_notas(), tx.AJUSTES_CAT_GRABACIONES, primera)
        return box

    def _ajustes_voz_atajos(self):
        """Voz de Lexa y atajos de teclado en una sola página."""
        box = self._ajustes_lexa_voz()
        box.get_first_child().set_label(tx.AJUSTES_CAT_VOZ_ATAJOS)
        self._unir_ajustes(box, self._ajustes_atajos(), tx.AJUSTES_CAT_ATAJOS)
        return box

    def _ajustes_notas(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_GRABACIONES, "titulo-pagina"))
        lcard = _tarjeta()
        refs = {"max": None, "aviso": None}

        def _save_h(_e=None):
            if refs["max"] is None or refs["aviso"] is None:
                return
            self._guardar_llamada_horas(refs["max"], refs["aviso"])

        max_box, max_h = self._ctrl_unidad(
            ajustes.leer("llamada_max_horas") or "4", "h", _save_h, ancho=3,
        )
        aviso_box, aviso_h = self._ctrl_unidad(
            ajustes.leer("llamada_aviso_horas") or "2", "h", _save_h, ancho=3,
        )
        refs["max"] = max_h
        refs["aviso"] = aviso_h
        lcard.append(self._fila_ajustes(
            tx.MAX_HORAS,
            tx.MAX_HORAS_DET,
            icono="media-record-symbolic", control=max_box,
        ))
        lcard.append(_sep())
        lcard.append(self._fila_ajustes(
            tx.AVISO_PILDORA,
            tx.AVISO_PILDORA_DET,
            icono="alarm-symbolic", control=aviso_box,
        ))
        self._entry_llamada_max = max_h
        self._entry_llamada_aviso = aviso_h
        box.append(lcard)
        rcard = _tarjeta()
        fila_r, _sw_r = self._fila_sw(
            tx.RESUMIR_AUTO_SW, tx.RESUMIR_AUTO_DET, ajustes.resumir_llamadas_auto(),
            self._al_resumir_auto, icono="document-edit-symbolic",
        )
        rcard.append(fila_r)
        box.append(rcard)
        return box

    def _al_resumir_auto(self, sw, *_a):
        try:
            ajustes.guardar("resumir_llamadas_auto", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _ajustes_calendario(self):
        # Reusa el bloque largo vía legado filtrado: construye con helper interno
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_CAL, "titulo-pagina"))
        box.append(self._bloque_ajustes_calendario())
        return box

    def _ajustes_claves(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_CLAVES, "titulo-pagina"))
        box.append(self._tarjeta_claves())
        box.append(self._tarjeta_presupuesto())
        return box

    def _tarjeta_presupuesto(self):
        """Tope mensual de la API (USD) y cuánto se gastó este mes."""
        pres = presupuesto.leer()
        card = _tarjeta()
        refs = {"ultimo": f"{pres['presupuesto']:g}"}

        def guardar(*_a):
            if refs["e"].get_text().strip() == refs["ultimo"]:
                return
            try:
                v = presupuesto.guardar(refs["e"].get_text())
            except ValueError as err:
                self.aviso(str(err))
                return
            except Exception as err:
                self.aviso(error_humano(err))
                return
            refs["ultimo"] = f"{v:g}"
            self.aviso(tx.PRESU_GUARDADO.format(v=f"{v:g}"), check=True)

        ctrl, ent = self._ctrl_unidad(f"{pres['presupuesto']:g}", "USD", guardar, ancho=5)
        refs["e"] = ent
        card.append(self._fila_ajustes(
            tx.PRESU_API,
            tx.PRESU_LLEVAS.format(usd=formatear_usd(pres['gastado'], 2)),
            control=ctrl,
        ))
        return card

    def _keycap_label(self, tecla):
        """Dibuja la tecla como keycap (⌘/Ctrl, ↑, ↓, Supr, ?…)."""
        s = str(tecla or "").strip()
        mapa = {
            "Up": "↑", "uparrow": "↑", "Down": "↓", "downarrow": "↓",
            "Delete": "Supr", "KP_Delete": "Supr", "slash": "/",
            "question": "?", "Left": "←", "Right": "→",
            "Control_L": "Ctrl", "Control_R": "Ctrl", "Ctrl": "Ctrl",
            "Primary": "Ctrl", "<Primary>": "Ctrl",
            "Meta_L": "⌘", "Meta_R": "⌘", "Super_L": "⌘", "Super_R": "⌘",
        }
        if s in mapa:
            return mapa[s]
        if s.startswith("<") and s.endswith(">"):
            s = s[1:-1]
        partes = []
        for p in s.replace("+", " ").split():
            partes.append(mapa.get(p, mapa.get(p.capitalize(), p)))
        return " + ".join(partes) if partes else s

    def _boton_keycap(self, tecla, al_clic):
        b = Gtk.Button(label=self._keycap_label(tecla))
        b.add_css_class("keycap")
        b.set_halign(Gtk.Align.END)
        b.set_valign(Gtk.Align.CENTER)
        try:
            b.set_cursor_from_name("pointer")
        except Exception:
            pass
        b.set_tooltip_text(tx.CLIC_CAMBIAR)
        _marcar_accion(b, al_clic)
        b.connect("clicked", lambda *_: al_clic())
        return b

    def _ajustes_atajos(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_ATAJOS, "titulo-pagina"))
        tcard = _tarjeta()
        mapa = atajos.mapa_actual()
        for i, (clave, tecla_def, desc) in enumerate(atajos.EDITABLES):
            if i:
                tcard.append(_sep())
            actual = mapa.get(clave) or tecla_def
            btn = self._boton_keycap(
                actual, lambda c=clave: self._capturar_atajo_keycap(c),
            )
            btn._atajo_clave = clave
            fila = self._fila_ajustes(
                desc, tx.CLIC_TECLA,
                icono="input-keyboard-symbolic", control=btn,
            )
            fila.add_css_class("fila-atajo")
            tcard.append(fila)
        self._atajos_card = tcard
        box.append(tcard)
        return box

    def _capturar_atajo_keycap(self, accion):
        """Igual que _capturar_atajo pero actualiza el botón keycap."""
        btn_ref = {"btn": None}
        card = getattr(self, "_atajos_card", None)
        if card is not None:
            w = card.get_first_child()
            while w is not None:
                b = w.get_last_child() if hasattr(w, "get_last_child") else None
                if b is not None and getattr(b, "_atajo_clave", None) == accion:
                    btn_ref["btn"] = b
                    break
                w = w.get_next_sibling()
        win = self

        class _Lab:
            def set_text(self, nom):
                b = btn_ref["btn"]
                if b is not None:
                    try:
                        b.set_label(win._keycap_label(nom))
                    except Exception:
                        pass

        self._capturar_atajo(accion, _Lab())

    def _ajustes_uso(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        box.set_hexpand(True)
        box.set_size_request(0, -1)
        k = lexa.kpis()
        g = gasto.leer_gasto_mes()
        u = gasto.unificado()
        busq = lexa.leer_busquedas()
        serie = gasto.serie_dias(14)
        kpis = Gtk.Grid()
        kpis.set_column_homogeneous(True)
        kpis.set_column_spacing(14)
        kpis.set_row_spacing(14)
        for i, card in enumerate((
            self._kpi(tx.KPI_ORDENES_HOY, k["hoy"], tx.UNIDAD_ORDENES),
            self._kpi(tx.KPI_ORDENES_MES, k["mes"], tx.UNIDAD_ORDENES),
            self._kpi(tx.KPI_RESUELTAS, k["resueltas_mes"], formato="pct"),
            self._kpi(tx.KPI_LOCAL, k["local_mes"], formato="pct"),
        )):
            card.set_hexpand(True)
            kpis.attach(card, i % 2, i // 2, 1, 1)
        box.append(kpis)
        gcard = _tarjeta()
        gcard.append(_lab(tx.GASTO_CLAUDE, "titulo-seccion"))
        def _usd(n):
            n = float(n or 0)
            return formatear_usd(n, 2 if abs(n) < 0.00005 else 4)
        gcard.append(_lab(tx.CLAUDE_HOY.format(usd=_usd(g["usd"]), n=g.get("llamadas") or 0), "cuerpo", wrap=True))
        frac_m = (g["usd_mes"] / g["tope_mes"]) if g.get("tope_mes") else 0
        gcard.append(self._barra_frac(frac_m, alerta=frac_m >= gasto.AVISO_FRAC))
        gcard.append(_lab(tx.GASTO_MES_PRESU.format(mes=_usd(g["usd_mes"]), tope=formatear_usd(g["tope_mes"], 0)), "cuerpo", wrap=True))
        mes_u = u.get("mes_p") or {}
        groq_mes = float(mes_u.get("groq") or 0)
        gcard.append(_sep())
        gcard.append(_lab(tx.GASTOS_GROQ, "etiqueta"))
        gcard.append(_lab(tx.USD_ESTE_MES.format(usd=formatear_usd(groq_mes, 2)), "cuerpo", wrap=True))
        for a in u.get("avisos") or []:
            gcard.append(_lab(a, "alerta", wrap=True))
        graf_g = grafico_barras(Gtk, serie.get("serie") or [], formato="usd")
        self._graf_gasto = graf_g
        gcard.append(graf_g)
        box.append(gcard)
        bcard = _tarjeta()
        bcard.append(_lab(tx.BUSQUEDAS_MES, "titulo-seccion"))
        bcard.append(_lab(tx.BUSQUEDAS_CUENTA.format(n=busq["n"], tope=busq["tope"], aviso=busq["aviso"]), "cuerpo", wrap=True))
        frac_b = (busq["n"] / busq["tope"]) if busq["tope"] else 0
        bcard.append(self._barra_frac(frac_b, alerta=busq.get("alerta")))
        box.append(bcard)
        groq_c = _tarjeta()
        groq_c.append(_lab(tx.GROQ_ESTIM, "etiqueta"))
        hora = str(ajustes.leer("groq_usd_hora") or "0.04")
        tope = str(ajustes.leer("groq_tope_usd") or "2")
        fila_g = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        fila_g.add_css_class("fila-ajustes")
        col_g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col_g.set_hexpand(True)
        col_g.append(_lab(tx.USD_HORA_TOPE, "fila-ajustes-tit"))
        col_g.append(_lab(tx.USD_HORA_TOPE_VAL.format(hora=hora, tope=tope), "fila-ajustes-sub"))
        fila_g.append(col_g)
        groq_c.append(fila_g)
        groq_c.append(_lab(tx.GASTOS_ESTIM, "meta", wrap=True))
        box.append(groq_c)
        return box

    def _ajustes_privacidad(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_PRIV, "titulo-pagina"))
        priv = _tarjeta()
        priv.append(_lab(tx.PRIVACIDAD, "cuerpo", wrap=True))
        box.append(priv)
        self._caja_memoria = _tarjeta()
        self._llenar_memoria()
        box.append(self._caja_memoria)
        borrar = _tarjeta()
        borrar.append(self._fila_ajustes(
            tx.BORRAR_DATOS, tx.BORRAR_DATOS_DET2,
            icono="user-trash-symbolic",
            control=_boton(tx.BORRAR_DATOS, "boton-vidrio boton-peligro", self._confirmar_borrar_datos),
        ))
        box.append(borrar)
        return box

    def _llenar_memoria(self):
        caja = self._caja_memoria
        while (hijo := caja.get_first_child()) is not None:
            caja.remove(hijo)
        datos = memoria.leer()
        control = None
        if datos:
            control = _boton(tx.MEMORIA_BORRAR_TODO, "boton-vidrio boton-peligro", lambda *_: self._borrar_memoria())
        caja.append(self._fila_ajustes(tx.MEMORIA_TIT, tx.MEMORIA_DET, icono="user-info-symbolic", control=control))
        if not datos:
            caja.append(_lab(tx.MEMORIA_VACIA, "meta", wrap=True))
        for d in datos:
            caja.append(_sep())
            texto = d["texto"]
            caja.append(self._fila_ajustes(
                texto, d.get("fecha", ""),
                control=_boton(tx.MEMORIA_BORRAR, "boton-vidrio", lambda *_, t=texto: self._borrar_memoria(t))))

    def _borrar_memoria(self, texto=None):
        memoria.borrar(texto)
        self._llenar_memoria()

    def _confirmar_borrar_datos(self):
        def cuerpo(claves):
            lista = "\n".join(borrar_datos.rutas(claves=claves)) or "-"
            n2, t2 = borrar_datos.resumen(claves=claves)
            k2 = t2 / 1024.0
            tam2 = f"{k2 / 1024.0:.1f} MB" if k2 >= 1024 else f"{k2:.0f} KB"
            return (tx.BORRAR_DATOS_CUERPO.format(n=n2, tam=tam2) + "\n\n"
                    + tx.BORRAR_DATOS_LISTA.format(rutas=lista))

        dlg = Adw.AlertDialog(heading=tx.BORRAR_DATOS_TIT, body=cuerpo(False))
        chk = Gtk.CheckButton(label=tx.BORRAR_DATOS_CLAVES)   # por defecto NO: claves y ajustes se conservan
        chk.set_tooltip_text(tx.BORRAR_DATOS_CLAVES_DET)
        chk.connect("toggled", lambda c: dlg.set_body(cuerpo(c.get_active())))
        dlg.set_extra_child(chk)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BORRAR_DATOS)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            borrar_datos.borrar_todo(claves=chk.get_active())
            self._undo_ids = []
            self._ocultar_deshacer()
            self.aviso(tx.BORRAR_DATOS_OK, check=True)
            self._recargar()

        dlg.choose(self, None, done)

    def _ajustes_sistema(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_SIST, "titulo-pagina"))
        box.append(self._tarjeta_estado_sistema())
        return box

    def _ajustes_papelera(self):
        box = self._ajustes_caja()
        box.append(_lab(tx.AJUSTES_CAT_PAPELERA, "titulo-pagina"))
        pcard = _tarjeta()
        dias_box, dias = self._ctrl_unidad(
            str(papelera.dias_retencion()), tx.UNIDAD_DIAS,
            lambda e: self._guardar_papelera_dias(e.get_text()),
            ancho=3,
        )
        pcard.append(self._fila_ajustes(
            tx.RETENCION,
            tx.PAPELERA_DIAS_DET,
            icono="user-trash-symbolic", control=dias_box,
        ))
        box.append(pcard)
        box.append(self._cuerpo_papelera(con_titulo=False))
        return box

    def _tarjeta_link_calendario(self):
        """Opción principal: link secreto iCal (Google, Outlook, iCloud). Solo lectura, sin Google Cloud."""
        card = _tarjeta()
        url_e = Gtk.Entry()
        url_e.add_css_class("campo")
        url_e.set_placeholder_text(tx.CAL_LINK_EJEMPLO)
        url_e.set_visibility(False)
        url_e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        try:
            url_e.set_text(agenda.leer_url_secreta())
        except Exception:
            pass
        url_e.set_hexpand(True)
        url_e.set_size_request(-1, px(40))
        vis = {"on": False}

        def toggle_url():
            vis["on"] = not vis["on"]
            url_e.set_visibility(vis["on"])
            btn_v.set_label(tx.OCULTAR if vis["on"] else tx.MOSTRAR)

        btn_v = _boton(tx.MOSTRAR, "boton-vidrio", toggle_url)
        fila_u = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_u.set_hexpand(True)
        fila_u.append(url_e)
        fila_u.append(btn_v)
        url_e.connect("activate", lambda *_: self._guardar_ics_url(url_e.get_text()))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.set_hexpand(True)
        col.append(fila_u)
        btn_g = _boton(tx.CAL_LINK_CONECTAR, "boton-principal",
                       lambda: self._guardar_ics_url(url_e.get_text()))
        btn_g.set_halign(Gtk.Align.END)
        col.append(btn_g)
        # Título arriba y el campo debajo, a todo el ancho: al lado, con la ventana chica,
        # el texto quedaba en una columna angosta y se cortaba.
        card.append(self._fila_ajustes(
            tx.CAL_LINK_TITULO, tx.CAL_LINK_DET,
            icono="x-office-calendar-symbolic",
        ))
        col.set_margin_start(px(16))
        col.set_margin_end(px(16))
        col.set_margin_bottom(px(8))
        card.append(col)
        ayuda = _lab(tx.CAL_LINK_AYUDA, "meta", wrap=True)
        ayuda.set_margin_start(px(16))
        ayuda.set_margin_end(px(16))
        ayuda.set_margin_bottom(px(12))
        card.append(ayuda)
        return card

    def _bloque_ajustes_calendario(self):
        """Calendario Google + .ics + tareas→cal (filas macOS)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        ccard = _tarjeta()
        fila_ca, sw_ca = self._fila_sw(
            tx.TAREAS_A_CAL,
            tx.TAREAS_A_CAL_DET,
            ajustes.tareas_calendario_auto(),
            lambda sw, *_a: ajustes.guardar("tareas_calendario_auto", "1" if sw.get_active() else "0"),
            icono="view-list-symbolic",
        )
        ccard.append(fila_ca)
        box.append(self._tarjeta_link_calendario())
        box.append(ccard)

        gcal_c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        estado = gcal.frase_estado()
        conectado = bool(agenda.conectado() or gcal.logueado())
        btn_salir = _boton(tx.SALIR, "boton-vidrio", self._al_gcal_logout)
        btn_entrar = _boton(tx.ENTRAR, "boton-principal", self._al_gcal_login)
        ctrl_cta = btn_salir if conectado else btn_entrar
        gcal_c.append(self._fila_ajustes(
            tx.CLAVES_GCAL,
            estado if conectado else tx.SIN_CUENTA,
            icono="x-office-calendar-symbolic",
            control=ctrl_cta,
        ))
        gcal_c.append(_sep())

        try:
            cals = gcal.listar_calendarios(refrescar=False)
        except Exception:
            cals = []
        eleg = set(gcal.calendarios_elegidos())
        ids_c = [c.get("id") or "" for c in cals] or ["primary"]
        labs_c = [
            ((c.get("resumen") or c.get("id") or tx.GRABACIONES_SUB) + (tx.PRINCIPAL_PAR if c.get("primario") else tx.GRABACIONES_SUB))
            for c in cals
        ] or [tx.PRINCIPAL]
        combo_w = Gtk.DropDown.new_from_strings(labs_c)
        combo_w.add_css_class("combo-vidrio")
        combo_w.set_halign(Gtk.Align.END)
        combo_w.set_valign(Gtk.Align.CENTER)
        actual_w = gcal.calendario_escritura()
        try:
            combo_w.set_selected(ids_c.index(actual_w) if actual_w in ids_c else 0)
        except ValueError:
            combo_w.set_selected(0)
        combo_w.connect("notify::selected", lambda *_a: self._al_gcal_escritura(combo_w, ids_c))
        sub_cal = (
            tx.DONDE_EVENTOS
            if cals else
            tx.GCAL_ENTRA_LISTA
        )
        gcal_c.append(self._fila_ajustes(
            tx.AJUSTES_CAT_CAL, sub_cal,
            icono="x-office-calendar-symbolic", control=combo_w,
        ))
        if cals:
            for c in cals:
                cid = c.get("id") or ""
                nom = c.get("resumen") or cid
                if c.get("primario"):
                    nom += tx.PRINCIPAL_PAR
                activo = cid in eleg or (c.get("primario") and "primary" in eleg)
                gcal_c.append(_sep())
                fila_c, _sw_c = self._fila_sw(
                    nom, tx.INCLUIR_AGENDA, activo,
                    lambda sw, _p, i=cid: self._al_gcal_cal(i, sw),
                )
                gcal_c.append(fila_c)

        gcal_c.append(_sep())
        fila_ia, sw_ia = self._fila_sw(
            tx.PARSER_CLAUDE,
            tx.PARSER_CLAUDE_DET,
            ajustes.gcal_parser_ia(), self._al_gcal_parser_ia,
            icono="applications-science-symbolic",
        )
        gcal_c.append(fila_ia)
        self._sw_gcal_ia = sw_ia

        hh, mm = ajustes.gcal_resumen_hora()
        btn_hora = self._ctrl_hora_popover(
            hh, mm,
            lambda h, m: self._guardar_gcal_hora(f"{h:02d}:{m:02d}"),
        )
        fila_rs, sw_rs = self._fila_sw(
            tx.RESUMEN_DIARIO,
            tx.RESUMEN_HORA_DET,
            ajustes.gcal_resumen_activo(), self._al_gcal_resumen,
            icono="alarm-symbolic",
        )
        try:
            fila_rs.remove(sw_rs)
            fila_rs.append(btn_hora)
            fila_rs.append(sw_rs)
        except Exception:
            fila_rs.append(btn_hora)
        gcal_c.append(_sep())
        gcal_c.append(fila_rs)
        self._sw_gcal_resumen = sw_rs
        gcal_c.append(_sep())
        fila_vz, sw_vz = self._fila_sw(
            tx.LEER_EL_RESUMEN,
            tx.LEER_EL_RESUMEN_DET,
            ajustes.gcal_resumen_voz(), self._al_gcal_resumen_voz,
            icono="audio-speakers-symbolic",
        )
        gcal_c.append(fila_vz)
        self._sw_gcal_voz = sw_vz

        # Avanzado: credenciales + .ics local + URL secreta
        try:
            cl = gcal.leer_client() or {}
        except Exception:
            cl = {}
        cid_e = _entry(tx.CAL_WIZ_ID, cl.get("client_id") or "")
        sec_e = Gtk.Entry()
        sec_e.add_css_class("campo")
        sec_e.set_placeholder_text(tx.CAL_WIZ_SECRETO)
        sec_e.set_visibility(False)
        sec_e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        if cl.get("client_secret"):
            sec_e.set_text(cl["client_secret"])
        sec_e.set_hexpand(True)
        sec_e.set_size_request(-1, px(40))

        ics = _entry(tx.ARCHIVO_CAL, ajustes.leer("ics_path") or tx.GRABACIONES_SUB)
        ics.connect("activate", lambda *_: self._guardar_ics(ics.get_text()))
        hosts = _entry(tx.HOSTS_CAMPO, ajustes.leer("ics_hosts") or tx.GRABACIONES_SUB)
        hosts.connect("activate", lambda *_: self._guardar_ics_hosts(hosts.get_text()))

        adv = Gtk.Expander(label=tx.AVANZADO)
        adv.add_css_class("mas-opciones")
        try:
            adv.set_expanded(False)
        except Exception:
            pass
        adv_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        adv_box.add_css_class("cuerpo-avanzado")
        adv_box.append(self._fila_ajustes(
            "Client ID", tx.SOLO_TU_MAQUINA,
            icono="dialog-password-symbolic", control=cid_e,
        ))
        adv_box.append(_sep())
        adv_box.append(self._fila_ajustes(
            tx.SECRETO, tx.NO_SE_SUBE,
            icono="dialog-password-symbolic", control=sec_e,
        ))
        btn_cred = _boton(
            tx.GUARDAR_CREDENCIALES, "boton-vidrio",
            lambda: self._guardar_gcal_client(cid_e.get_text(), sec_e.get_text()),
        )
        btn_cred.set_halign(Gtk.Align.END)
        adv_box.append(btn_cred)
        if conectado:
            btn_re = _boton(tx.ENTRAR_DE_NUEVO, "boton-ghost", self._al_gcal_login)
            btn_re.set_halign(Gtk.Align.END)
            adv_box.append(btn_re)
        adv_box.append(_sep())
        ics_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        ics_col.set_hexpand(True)
        ics_col.append(ics)
        ics_col.append(_boton(
            tx.BTN_GUARDAR, "boton-vidrio",
            lambda: self._guardar_ics(ics.get_text()),
        ))
        adv_box.append(self._fila_ajustes(
            tx.ICS_LOCAL_CORTO, tx.ICS_DISCO,
            icono="document-open-symbolic", control=ics_col,
        ))
        adv_box.append(_sep())
        hosts_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hosts_col.append(hosts)
        hosts_col.append(_boton(
            tx.GUARDAR_HOSTS2, "boton-vidrio",
            lambda: self._guardar_ics_hosts(hosts.get_text()),
        ))
        adv_box.append(self._fila_ajustes(
            tx.HOSTS_PERMITIDOS, tx.DOMINIOS_ICS,
            icono="network-server-symbolic", control=hosts_col,
        ))
        adv.set_child(adv_box)
        gcal_c.append(_sep())
        gcal_c.append(adv)
        # Google pide credenciales propias de Google Cloud: queda como opción avanzada.
        g_card = _tarjeta()
        g_exp = Gtk.Expander(label=tx.GCAL_AVANZADO)
        g_exp.add_css_class("mas-opciones")
        try:
            g_exp.set_expanded(bool(conectado))
        except Exception:
            pass
        g_exp.set_child(gcal_c)
        g_card.append(g_exp)
        box.append(g_card)
        return box
    def _tarjeta_estado_sistema(self):
        card = _tarjeta()
        self._llenar_estado_sistema(card)
        return card

    def _arreglar_en_hilo(self, card, arreglo_id=None, filas=None):
        """Corre un arreglo (o todos) fuera del hilo de GTK y refresca la tarjeta al volver."""
        self.aviso(tx.ARREGLANDO)

        def trabajo():
            try:
                if arreglo_id:
                    ok, msg = arreglar.ejecutar(arreglo_id)
                else:
                    n_ok, n_mal, msg = arreglar.ejecutar_todo(filas or [])
                    ok = n_mal == 0
            except Exception:
                ok, msg = False, tx.ARR_ERROR.format(err="")
            GLib.idle_add(fin, ok, msg)

        def fin(ok, msg):
            self.aviso(msg, check=ok)
            self._llenar_estado_sistema(card)
            return False

        threading.Thread(target=trabajo, daemon=True).start()

    def _llenar_estado_sistema(self, card):
        h = card.get_first_child()
        while h is not None:
            sig = h.get_next_sibling()
            card.remove(h)
            h = sig
        card.append(_lab(tx.ESTADO_SIST, "etiqueta"))
        card.append(_lab(tx.ESTADO_SIST_DET, "meta", wrap=True))
        try:
            filas = estado_sistema.chequear_todo()
        except Exception:
            filas = []
        arreglables = [f for f in filas if f.get("auto")
                       and f.get("estado") in (estado_sistema.AVISO, estado_sistema.MAL)]
        if len(arreglables) >= 2:
            card.append(_boton(
                tx.ARREGLAR_TODO, "boton-vidrio",
                lambda c=card, fs=list(filas): self._arreglar_en_hilo(c, filas=fs),
            ))
        for f in filas:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fila.add_css_class("fila-estado-sistema")
            punto = Gtk.Box()
            punto.add_css_class("punto-estado")
            est = f.get("estado") or estado_sistema.MAL
            if est == estado_sistema.OK:
                punto.add_css_class("verde")
            elif est == estado_sistema.AVISO:
                punto.add_css_class("amarillo")
            else:
                punto.add_css_class("rojo")
            punto.set_valign(Gtk.Align.CENTER)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            nom = f.get("nombre") or f.get("id") or ""
            det = f.get("detalle") or tx.SIN_DETALLE
            col.append(_lab(nom if nom.strip() else tx.SERVICIO, "cuerpo"))
            col.append(_lab(det if str(det).strip() else tx.SIN_DETALLE, "meta", wrap=True))
            fila.append(punto)
            fila.append(col)
            if est in (estado_sistema.AVISO, estado_sistema.MAL):
                if f.get("auto") and f.get("arreglo"):
                    fila.append(_boton(
                        tx.ARREGLAR, "boton-vidrio",
                        lambda c=card, a=f["arreglo"]: self._arreglar_en_hilo(c, arreglo_id=a),
                    ))
                elif f.get("accion") == "cargar_clave":
                    tipo = f.get("clave_tipo") or f.get("id") or "ia"
                    fila.append(_boton(
                        f.get("accion_label") or tx.CARGAR_CLAVE, "boton-vidrio",
                        lambda t=tipo: self._ir_cargar_clave(t),
                    ))
                elif f.get("comando"):
                    cmd = f.get("comando")
                    fila.append(_boton(
                        tx.COMO_ARREGLAR, "boton-vidrio",
                        lambda c=cmd: self._copiar_comando_arreglo(c),
                    ))
            card.append(fila)

    def _entry_secreto(self, placeholder, texto=""):
        e = Gtk.Entry()
        e.add_css_class("campo")
        e.set_placeholder_text(placeholder)
        e.set_visibility(False)
        e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        if texto:
            e.set_text(texto)
        e.set_hexpand(True)
        e.set_size_request(-1, px(40))
        e.set_valign(Gtk.Align.CENTER)
        return e

    def _bloque_ia(self):
        """UN bloque de IA para cualquier proveedor. Lo usan Ajustes y la guía de primer uso."""
        ids = list(claves.PROVEEDORES_IA)
        nombres = list(tx.IA_PROVEEDORES)
        # El desplegable empieza en «Elegí un proveedor…» (ids[0] == ""): ninguno viene preseleccionado.
        etiquetas = [tx.IA_ELEGIR] + [
            tx.IA_ETIQ_GEMINI if p == "gemini" else tx.IA_ETIQ_CLAUDE if p == "anthropic" else n
            for p, n in zip(ids, nombres)]
        ids = [""] + ids
        nombres = [""] + nombres
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caja.append(_lab(tx.IA_TIT, "cuerpo"))
        clave = self._entry_secreto(tx.IA_CAMPO_CLAVE)
        drop = Gtk.DropDown.new_from_strings(etiquetas)
        drop.add_css_class("combo-vidrio")
        drop.set_hexpand(True)
        url = Gtk.Entry()
        url.add_css_class("campo")
        url.set_placeholder_text(claves.URL_DEFECTO_LOCAL)
        url.set_size_request(-1, px(40))
        fila_url = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        fila_url.append(_lab(tx.IA_URL, "meta"))
        fila_url.append(url)
        fila_url.set_visible(False)
        modelo = Gtk.Entry()
        modelo.add_css_class("campo")
        modelo.set_placeholder_text(tx.IA_MODELO)
        modelo.set_size_request(-1, px(40))
        avanzado = Gtk.Expander()
        avanzado.add_css_class("mas-opciones")
        # Label propio con color de la app: el del tema de sistema salía casi invisible en claro.
        avanzado.set_label_widget(_lab(tx.IA_AVANZADO, "cuerpo"))
        avanzado.set_child(modelo)
        lab = _lab("", "meta", wrap=True)
        link = Gtk.LinkButton.new_with_label(claves.URL_CLAVE_IA["gemini"], tx.CLAVES_CONSEGUIR)
        link.set_halign(Gtk.Align.START)
        link.set_visible(False)

        def set_lab(msg):
            try:
                lab.set_texto(msg)
            except Exception:
                pass

        def prov():
            i = drop.get_selected()
            return ids[i] if 0 <= i < len(ids) else ""

        def nombre(pid):
            return nombres[ids.index(pid)] if pid in ids else pid

        def estado_guardado():
            c = claves.leer_ia()
            if claves.tiene_ia() and c["proveedor"] == prov():
                m = claves.enmascarar(c["key"])
                set_lab(tx.IA_CONFIGURADO.format(nombre=nombre(prov()), mascara=m) if m
                        else tx.IA_CONFIGURADO_SIN.format(nombre=nombre(prov())))
            else:
                set_lab("")

        def al_proveedor(*_a):
            u = claves.URL_CLAVE_IA.get(prov())
            link.set_visible(bool(u))
            if u:
                link.set_uri(u)
                link.set_label(tx.IA_CONSEGUIR_CLAVE.format(nombre=nombre(prov())))
            local = prov() in claves.CLAVE_OPCIONAL
            fila_url.set_visible(local)
            clave.set_placeholder_text(tx.IA_CAMPO_CLAVE_OPC if local else tx.IA_CAMPO_CLAVE)
            if prov() == "ollama" and not url.get_text().strip():
                url.set_text(claves.URL_DEFECTO_LOCAL)

        def al_clave(e):
            d = claves.detectar_proveedor(e.get_text())
            if d and d != prov():
                drop.set_selected(ids.index(d))
            if d:
                set_lab(tx.IA_DETECTADO.format(nombre=nombre(d)))

        def clave_efectiva():
            v = (clave.get_text() or "").strip()
            if not v:
                c = claves.leer_ia()
                if c["proveedor"] == prov():
                    v = c["key"]
            return v

        def probar():
            p, k, u = prov(), clave_efectiva(), (url.get_text() or "").strip()
            if not p:
                set_lab(tx.IA_ELEGI_PROVEEDOR)
                self.aviso(tx.IA_ELEGI_PROVEEDOR)
                return
            if not k and p not in claves.CLAVE_OPCIONAL:
                set_lab(tx.CLAVES_FALTA)
                self.aviso(tx.CLAVES_FALTA)
                return
            set_lab(tx.CLAVES_PROBANDO)

            def work():
                try:
                    r = claves.probar_ia(p, k, u)
                except Exception:
                    r = claves.SIN_RED
                msg = claves.mensaje_prueba(r)
                GLib.idle_add(lambda: (set_lab(msg), self.aviso(msg, check=(r == claves.OK))) or False)

            threading.Thread(target=work, daemon=True).start()

        def guardar():
            p = prov()
            try:
                info = claves.guardar_ia(
                    p, clave.get_text(), modelo.get_text(), url.get_text())
            except ValueError as err:
                set_lab(str(err))
                self.aviso(str(err))
                return
            except Exception as err:
                self.aviso(error_humano(err))
                return
            clave.set_text("")
            m = info.get("mascara") or ""
            msg = (tx.IA_CONFIGURADO.format(nombre=nombre(p), mascara=m) if m
                   else tx.IA_CONFIGURADO_SIN.format(nombre=nombre(p)))
            set_lab(msg)
            self.aviso(msg, check=True)
            arr = getattr(self, "_arr", None)
            if isinstance(arr, dict):
                arr["ok"]["ia"] = True

        # estado inicial: lo ya guardado (incluye la vieja LEXA_ANTHROPIC_KEY → Claude); sin nada guardado queda «Elegí un proveedor…»
        c = claves.leer_ia()
        if c["proveedor"] in ids:
            drop.set_selected(ids.index(c["proveedor"]))
        url.set_text(c["url"])
        modelo.set_text(c["modelo"])
        if c["modelo"]:
            avanzado.set_expanded(True)
        al_proveedor()
        estado_guardado()
        drop.connect("notify::selected", al_proveedor)
        clave.connect("changed", al_clave)

        caja.append(_lab(tx.IA_SUGERENCIA, "meta", wrap=True))
        caja.append(drop)
        caja.append(link)
        caja.append(clave)
        caja.append(fila_url)
        caja.append(avanzado)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.append(_boton(tx.CLAVES_PROBAR, "boton-vidrio", probar))
        fila.append(_boton(tx.CLAVES_GUARDAR, "boton-principal", guardar))
        caja.append(fila)
        caja.append(lab)
        caja.append(_lab(tx.CLAVES_ANTHROPIC_DESBLOQUEA, "meta", wrap=True))
        caja.append(_lab(tx.IA_SIN_CLAVE, "meta", wrap=True))
        self._entry_clave_ia = clave
        return caja

    def _tarjeta_claves(self):
        card = _tarjeta()
        card.add_css_class("tarjeta-claves")
        ayuda = _lab(tx.CLAVES_AYUDA, "meta", wrap=True)
        card.append(ayuda)

        def _estado_cifrado():   # en hilo: el primer sondeo del llavero puede tardar
            try:
                modo = claves.estado_cifrado()
            except Exception:
                return
            txt = {"cifrado": tx.CLAVES_CIFRADAS, "sin_llavero": tx.CLAVES_SIN_LLAVERO}.get(modo)
            if txt:
                GLib.idle_add(lambda: (ayuda.set_text(txt), False)[1])
        threading.Thread(target=_estado_cifrado, daemon=True).start()
        card.append(self._bloque_ia())

        card.append(_sep())
        # Groq (transcripción)
        card.append(_lab(tx.CLAVES_GROQ, "cuerpo"))
        groq = self._entry_secreto(tx.CLAVES_CAMPO_GROQ)
        try:
            ya_groq = claves.tiene_groq()
        except Exception:
            ya_groq = False
        lab_q = _lab(tx.CLAVES_GCAL_SI if ya_groq else "", "meta", wrap=True)
        fila_q = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_q.append(_boton(
            tx.CLAVES_PROBAR, "boton-vidrio",
            lambda: self._probar_clave("groq", groq, lab_q),
        ))
        fila_q.append(_boton(
            tx.CLAVES_GUARDAR, "boton-principal",
            lambda: self._guardar_clave("groq", groq, lab_q),
        ))
        link_q = Gtk.LinkButton.new_with_label(arranque.URL_CLAVE_GROQ, tx.CLAVES_CONSEGUIR)
        link_q.set_halign(Gtk.Align.START)
        fila_q.append(link_q)
        card.append(groq)
        card.append(fila_q)
        card.append(lab_q)
        card.append(_lab(tx.CLAVES_GROQ_DESBLOQUEA, "meta", wrap=True))
        self._entry_clave_groq = groq
        self._lab_clave_groq = lab_q

        card.append(_sep())
        # Voz premium (xAI «Eve»): opcional; por defecto habla la voz local (Piper).
        card.append(_lab(tx.CLAVES_XAI, "cuerpo"))
        xai = self._entry_secreto(tx.CLAVES_CAMPO_XAI)
        try:
            ya_xai = claves.tiene_xai()
        except Exception:
            ya_xai = False
        lab_x = _lab(tx.CLAVES_GCAL_SI if ya_xai else "", "meta", wrap=True)
        fila_x = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_x.append(_boton(
            tx.CLAVES_PROBAR, "boton-vidrio",
            lambda: self._probar_clave("xai", xai, lab_x),
        ))
        fila_x.append(_boton(
            tx.CLAVES_GUARDAR, "boton-principal",
            lambda: self._guardar_clave("xai", xai, lab_x),
        ))
        card.append(xai)
        card.append(fila_x)
        card.append(lab_x)

        def al_voz(sw, _p=None):
            try:
                if sw.get_active() and not claves.tiene_xai():
                    sw.set_active(False)
                    self.aviso(tx.CLAVES_FALTA)
                    return
                claves.poner_voz_premium(sw.get_active())
            except Exception as err:
                self.aviso(error_humano(err))

        try:
            activa = claves.voz_premium_activa() and ya_xai
        except Exception:
            activa = False
        fila_sw, _sw = self._fila_sw(tx.CLAVES_XAI_SWITCH, tx.CLAVES_XAI_DESBLOQUEA, activa, al_voz)
        card.append(fila_sw)
        self._entry_clave_xai = xai
        self._lab_clave_xai = lab_x

        # Google Calendar no usa clave: se conecta con la cuenta en Ajustes › Calendario.
        return card

    def _dialogo_gcal_client(self):
        """Client ID y Secret de Google en un diálogo con pasos cortos."""
        try:
            cl = gcal.leer_client() or {}
        except Exception:
            cl = {}
        dlg = Adw.AlertDialog(
            heading=tx.CLAVES_GCAL,
            body="\n".join(tx.CLAVES_GCAL_PASOS),
        )
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        cid = self._entry_secreto(tx.CAL_WIZ_ID, cl.get("client_id") or "")
        cid.set_visibility(True)
        sec = self._entry_secreto(tx.CAL_WIZ_SECRETO, cl.get("client_secret") or "")
        col.append(cid)
        col.append(sec)
        col.append(_boton(tx.CAL_WIZ_ABRIR_CLOUD, "boton-vidrio", self._al_abrir_cloud))
        dlg.set_extra_child(col)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("conectar", tx.CAL_WIZ_CONECTAR)
        dlg.set_response_appearance("conectar", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("conectar")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "conectar":
                return
            c, sc = (cid.get_text() or "").strip(), (sec.get_text() or "").strip()
            if not c or not sc:
                self.aviso(tx.CLAVES_FALTA)
                return
            self._al_conectar_gcal(c, sc)

        dlg.choose(self, None, done)

    def _ir_cargar_clave(self, tipo="ia"):
        self.mostrar("ajustes", pestana="claves")
        entry = None
        if tipo == "groq":
            entry = getattr(self, "_entry_clave_groq", None)
        elif tipo == "xai":
            entry = getattr(self, "_entry_clave_xai", None)
        elif tipo == "gcal":
            self._dialogo_gcal_client()
            return
        else:
            entry = getattr(self, "_entry_clave_ia", None)
        if entry is not None:
            try:
                entry.grab_focus()
            except Exception:
                pass
        self.aviso(tx.CLAVES_FALTA)

    def _probar_clave(self, tipo, entry, lab):
        def set_lab(msg):
            try:
                if hasattr(lab, "set_texto"):
                    lab.set_texto(msg)
                else:
                    lab.set_text(msg)
            except Exception:
                pass

        if tipo == "gcal":
            cid_e, sec_e = entry
            cid = (cid_e.get_text() or "").strip()
            sec = (sec_e.get_text() or "").strip()
            if not cid or not sec:
                set_lab(tx.CLAVES_FALTA)
                self.aviso(tx.CLAVES_FALTA)
                return

            def work():
                try:
                    r = claves.probar_gcal_client(cid, sec)
                except Exception:
                    r = claves.SIN_RED
                msg = claves.mensaje_prueba(r)
                GLib.idle_add(lambda: (set_lab(msg), self.aviso(msg, check=(r == claves.OK))) or False)
        else:
            valor = (entry.get_text() or "").strip()
            if not valor:
                set_lab(tx.CLAVES_FALTA)
                self.aviso(tx.CLAVES_FALTA)
                return

            def work():
                try:
                    if tipo == "groq":
                        r = claves.probar_groq(valor)
                    elif tipo == "xai":
                        r = claves.probar_xai(valor)
                    else:
                        r = claves.probar_anthropic(valor)
                except Exception:
                    r = claves.SIN_RED
                msg = claves.mensaje_prueba(r)
                GLib.idle_add(lambda: (set_lab(msg), self.aviso(msg, check=(r == claves.OK))) or False)

        threading.Thread(target=work, daemon=True).start()

    def _guardar_clave(self, tipo, entry, lab):
        def set_lab(msg):
            try:
                if hasattr(lab, "set_texto"):
                    lab.set_texto(msg)
                else:
                    lab.set_text(msg)
            except Exception:
                pass

        try:
            if tipo == "gcal":
                cid_e, sec_e = entry
                cid = (cid_e.get_text() or "").strip()
                sec = (sec_e.get_text() or "").strip()
                if not cid or not sec:
                    set_lab(tx.CLAVES_FALTA)
                    self.aviso(tx.CLAVES_FALTA)
                    return
                claves.guardar_gcal(cid, sec)
                mascara = claves.enmascarar(sec)
                msg = tx.CLAVES_GUARDADA.format(mascara=mascara)
            else:
                valor = (entry.get_text() or "").strip()
                if not valor:
                    set_lab(tx.CLAVES_FALTA)
                    self.aviso(tx.CLAVES_FALTA)
                    return
                if tipo == "groq":
                    info = claves.guardar_groq(valor)
                elif tipo == "xai":
                    info = claves.guardar_xai(valor)
                else:
                    info = claves.guardar_anthropic(valor)
                msg = tx.CLAVES_GUARDADA.format(mascara=info.get("mascara") or claves.enmascarar(valor))
                try:
                    entry.set_text("")
                except Exception:
                    pass
            set_lab(msg)
            self.aviso(msg, check=True)
        except Exception as err:
            self.aviso(error_humano(err))

    def _copiar_comando_arreglo(self, cmd):
        try:
            clipboard.copiar(cmd)
            self.aviso(tx.COMANDO_COPIADO, check=True)
        except Exception as err:
            self.aviso(error_humano(err))

    def _reabrir_arranque(self):
        try:
            arranque.resetear()
        except Exception:
            pass
        self._arranque_forzar = True
        self._abrir_arranque()

    def _abrir_arranque(self):
        if getattr(self, "_arranque_rev", None) is None:
            self._armar_arranque()
        self._arranque_paso = 0
        self._arr = {
            "idioma": tx.IDIOMA_ACTUAL, "txt": {}, "ok": {}, "sistema": None,
            "idioma_inicial": tx.IDIOMA_ACTUAL,
        }
        self._pintar_arranque()
        rev = self._arranque_rev
        if rev is None:
            return False
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        return False

    def _cerrar_arranque(self, marcar=True):
        if marcar:
            try:
                arranque.marcar_completo()
            except Exception:
                pass
        rev = getattr(self, "_arranque_rev", None)
        if rev is not None:
            rev.set_reveal_child(False)
            try:
                rev.set_can_target(False)
            except AttributeError:
                pass
        arr = getattr(self, "_arr", None) or {}
        if arr.get("idioma") and arr.get("idioma") != arr.get("idioma_inicial"):
            arr["idioma_inicial"] = arr["idioma"]
            GLib.timeout_add(300, lambda: (self._reiniciar_app(), False)[1])
        return False

    def _armar_arranque(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("arranque-vidrio")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.CENTER)
        card.set_halign(Gtk.Align.FILL)
        card.append(_lab(tx.ARRANQUE_TIT, "titulo-seccion"))
        card.append(_lab(tx.ARRANQUE_SUB, "meta", wrap=True))
        card.append(_lab(tx.PRIVACIDAD, "meta", wrap=True))
        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._arranque_cuerpo = cuerpo
        # En pantallas bajas (768 px) el paso se desplaza y los botones quedan siempre a la vista.
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(px(330))
        scroll.set_child(cuerpo)
        card.append(scroll)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._arranque_saltear = _boton(tx.ARRANQUE_SALTEAR, "boton-vidrio",
                                        lambda: self._cerrar_arranque(marcar=True))
        acc.append(self._arranque_saltear)
        self._arranque_atras = _boton(tx.ARRANQUE_ATRAS, "boton-vidrio", self._arranque_atras_fn)
        self._arranque_sig = _boton(tx.ARRANQUE_SIGUIENTE, "boton-principal", self._arranque_sig_fn)
        acc.append(self._arranque_atras)
        acc.append(self._arranque_sig)
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(440)))
        rev.set_child(ov)
        self._arranque_rev = rev
        return rev

    def _pintar_arranque(self):
        cuerpo = getattr(self, "_arranque_cuerpo", None)
        if cuerpo is None:
            return
        hijo = cuerpo.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            cuerpo.remove(hijo)
            hijo = nxt
        if not getattr(self, "_arr", None):
            self._arr = {"idioma": tx.IDIOMA_ACTUAL, "txt": {}, "ok": {}, "sistema": None,
                         "idioma_inicial": tx.IDIOMA_ACTUAL}
        paso = max(0, min(int(self._arranque_paso or 0), len(arranque.PASOS)))
        total = len(arranque.PASOS)
        resumen = paso >= total
        if resumen:
            self._arranque_paso_resumen(cuerpo)
        else:
            cuerpo.append(_lab(
                tx.ARRANQUE_PASO_DE.format(n=paso + 1, total=total), "meta"))
            getattr(self, "_arranque_paso_" + arranque.PASOS[paso])(cuerpo)
        atras = getattr(self, "_arranque_atras", None)
        sig = getattr(self, "_arranque_sig", None)
        salt = getattr(self, "_arranque_saltear", None)
        if atras is not None:
            atras.set_sensitive(paso > 0)
        if sig is not None:
            sig.set_label(tx.ARRANQUE_EMPEZAR if resumen else tx.ARRANQUE_SIGUIENTE)
        if salt is not None:
            salt.set_visible(not resumen)

    def _arranque_sistema_datos(self):
        """Detección en un hilo (puede lanzar systemctl); repinta al terminar."""
        arr = self._arr
        if arr.get("sistema") is not None or arr.get("sistema_buscando"):
            return arr.get("sistema")
        arr["sistema_buscando"] = True

        def work():
            try:
                d = arranque.detectar_sistema()
            except Exception:
                d = {"mensaje": tx.SISTEMA_DESCONOCIDO, "mic_mensaje": tx.SISTEMA_MIC_NO,
                     "microfono": False}

            def listo():
                arr["sistema"] = d
                arr["sistema_buscando"] = False
                if int(self._arranque_paso or 0) in (1, 6, 7, len(arranque.PASOS)):
                    self._pintar_arranque()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()
        return None

    def _arranque_paso_idioma(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_IDIOMA, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_IDIOMA_DET, "cuerpo", wrap=True))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        fila.add_css_class("segmento")
        fila.set_homogeneous(True)
        chips = []
        for clave, lab in (("es", tx.IDIOMA_APP_ES), ("en", tx.IDIOMA_APP_EN)):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == self._arr.get("idioma"):
                b.add_css_class("activo")
            b.connect("clicked", lambda *_a, c=clave: self._arranque_elegir_idioma(c, chips))
            fila.append(b)
            chips.append((clave, b))
        cuerpo.append(fila)
        cuerpo.append(_lab(tx.ARRANQUE_IDIOMA_REINICIA, "meta", wrap=True))

    def _arranque_elegir_idioma(self, clave, chips):
        if clave not in tx.IDIOMAS:
            return
        try:
            ajustes.guardar("idioma", clave)   # mismo ajuste que Ajustes > General
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._arr["idioma"] = clave
        for c, b in chips:
            if c == clave:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")

    def _arranque_paso_sistema(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_SISTEMA, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_SISTEMA_DET, "cuerpo", wrap=True))
        d = self._arranque_sistema_datos()
        if d is None:
            cuerpo.append(_lab(tx.CLAVES_PROBANDO, "meta"))
            return
        cuerpo.append(_lab(d.get("mensaje") or "", "cuerpo", wrap=True))
        cuerpo.append(_lab(d.get("mic_mensaje") or "", "meta", wrap=True))
        cuerpo.append(_sep())
        cuerpo.append(_lab(tx.ARRANQUE_CIUDAD, "cuerpo"))
        e = Gtk.Entry()
        e.set_placeholder_text(tx.ARRANQUE_CIUDAD_EJ)
        try:
            e.set_text(claves.leer_ciudad())
        except Exception:
            pass
        e.connect("changed", self._arranque_ciudad_cambio)
        cuerpo.append(e)
        cuerpo.append(_lab(tx.ARRANQUE_CIUDAD_DET, "meta", wrap=True))

    def _arranque_ciudad_cambio(self, entry):
        """Opcional: se guarda donde lo lee el clima (LEXA_CIUDAD en config.txt)."""
        try:
            claves.guardar_ciudad(entry.get_text())
        except Exception as err:
            self.aviso(error_humano(err))

    def _arranque_paso_claves(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_CLAVES, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_CLAVES_DET, "cuerpo", wrap=True))
        cuerpo.append(self._bloque_ia())   # el mismo bloque que Ajustes
        try:
            con_ia = claves.tiene_ia() or claves.tiene_anthropic()
        except Exception:
            con_ia = False
        if not con_ia:
            cuerpo.append(_lab(tx.DICTADO_LIMPIEZA_BASICA, "meta", wrap=True))
        cuerpo.append(_sep())
        tipo = "groq"
        cuerpo.append(_lab(tx.ARRANQUE_GROQ_VS_LOCAL, "meta", wrap=True))
        cuerpo.append(_lab(tx.CLAVES_GROQ, "cuerpo"))
        e = self._entry_secreto(tx.CLAVES_CAMPO_GROQ, self._arr["txt"].get(tipo, ""))
        e.connect("changed", lambda w, t=tipo: self._arr["txt"].__setitem__(t, w.get_text()))
        est = _lab(self._arranque_estado_clave(tipo), "meta", wrap=True)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.append(_boton(tx.CLAVES_PROBAR, "boton-vidrio",
                           lambda en=e, lb=est: self._arranque_probar(tipo, en, lb)))
        link = Gtk.LinkButton.new_with_label(arranque.URL_CLAVE_GROQ, tx.CLAVES_CONSEGUIR)
        link.set_halign(Gtk.Align.START)
        fila.append(link)
        cuerpo.append(e)
        cuerpo.append(fila)
        cuerpo.append(est)

        # Voz premium (xAI «Eve»): opcional; sin clave habla la voz local.
        cuerpo.append(_sep())
        tipo = "xai"
        cuerpo.append(_lab(tx.CLAVES_XAI, "cuerpo"))
        cuerpo.append(_lab(tx.ARRANQUE_XAI_DET, "meta", wrap=True))
        ex = self._entry_secreto(tx.CLAVES_CAMPO_XAI, self._arr["txt"].get(tipo, ""))
        ex.connect("changed", lambda w, t=tipo: self._arr["txt"].__setitem__(t, w.get_text()))
        est_x = _lab(self._arranque_estado_clave(tipo), "meta", wrap=True)
        fila_x = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_x.append(_boton(tx.CLAVES_PROBAR, "boton-vidrio",
                             lambda en=ex, lb=est_x: self._arranque_probar(tipo, en, lb)))
        link_x = Gtk.LinkButton.new_with_label(arranque.URL_CLAVE_XAI, tx.CLAVES_CONSEGUIR)
        link_x.set_halign(Gtk.Align.START)
        fila_x.append(link_x)
        cuerpo.append(ex)
        cuerpo.append(fila_x)
        cuerpo.append(est_x)

    def _arranque_estado_clave(self, tipo):
        if self._arr["ok"].get(tipo):
            return tx.CLAVES_VALIDA
        try:
            if tipo == "xai":
                ya = claves.tiene_xai()
            else:
                ya = claves.tiene_anthropic() if tipo == "anthropic" else claves.tiene_groq()
        except Exception:
            ya = False
        return tx.CLAVES_GCAL_SI if ya else ""

    def _arranque_probar(self, tipo, entry, lab):
        valor = (entry.get_text() or "").strip()
        if not valor:
            lab.set_text(tx.CLAVES_FALTA)
            return
        lab.set_text(tx.CLAVES_PROBANDO)

        def work():
            r = arranque.probar_clave(tipo, valor)   # red: solo en este hilo
            msg = tx.CLAVES_VALIDA if r == claves.OK else (
                tx.CLAVES_INVALIDA if r == claves.INVALIDA else tx.CLAVES_SIN_RED)
            err = None
            if r == claves.OK:
                try:
                    if tipo == "groq":
                        claves.guardar_groq(valor)
                    elif tipo == "xai":
                        claves.guardar_xai(valor)
                        claves.poner_voz_premium(True)
                    else:
                        claves.guardar_anthropic(valor)
                except Exception as e:
                    err = e

            def listo():
                if err is not None:
                    lab.set_text(tx.CLAVES_SIN_CLAVE)
                    self.aviso(error_humano(err))
                    return False
                self._arr["ok"][tipo] = (r == claves.OK)
                lab.set_text(msg if r != claves.OK
                             else tx.CLAVES_GUARDADA.format(mascara=claves.enmascarar(valor)))
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()

    def _arranque_gcal_conectado(self):
        try:
            return bool(agenda.conectado() or gcal.logueado())
        except Exception:
            return False

    def _arranque_paso_gcal(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_GCAL, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_GCAL_DET, "cuerpo", wrap=True))
        cuerpo.append(_lab(
            tx.CLAVES_GCAL_SI if self._arranque_gcal_conectado() else tx.CLAVES_GCAL_NO,
            "meta"))
        cuerpo.append(self._tarjeta_link_calendario())
        cuerpo.append(_lab(tx.CAL_LINK_O_GOOGLE, "meta", wrap=True))
        cuerpo.append(_boton(tx.CAL_WIZ_CONECTAR, "boton-vidrio", self._dialogo_gcal_client))
        cuerpo.append(_lab(tx.CLAVES_GCAL_DESBLOQUEA, "meta", wrap=True))

    def _arranque_paso_obsidian(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_OBSIDIAN, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_OBSIDIAN_DET, "cuerpo", wrap=True))
        raiz = paths.cerebro_raiz()
        self._arranque_lab_obs = _lab(str(raiz) if raiz else tx.OBSIDIAN_NINGUNA, "meta", wrap=True)
        cuerpo.append(self._arranque_lab_obs)
        cuerpo.append(_boton(tx.OBSIDIAN_ELEGIR, "boton-vidrio", self._elegir_obsidian))

    def _arranque_paso_microfono(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_MIC, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_MIC_DET, "cuerpo", wrap=True))
        d = self._arranque_sistema_datos()
        if d is None:
            cuerpo.append(_lab(tx.CLAVES_PROBANDO, "meta"))
            return
        cuerpo.append(_lab(d.get("mic_mensaje") or "", "meta", wrap=True))
        if not d.get("microfono"):
            cuerpo.append(_boton(
                tx.COMO_ARREGLAR, "boton-vidrio",
                lambda: self._copiar_comando_arreglo("pactl list short sources | head"),
            ))

    def _arranque_paso_teclas(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_TECLAS, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_TECLAS_DET, "cuerpo", wrap=True))
        dictar, lexa_t = arranque.teclas_dictado()
        for titulo, sub, tecla, que, attr in (
            (tx.TECLAS_DICTAR_TIT, tx.TECLAS_DICTAR_SUB, dictar, teclas.DICTAR, "_btn_tecla_dictar_arr"),
            (tx.TECLAS_LEXA_TIT, tx.TECLAS_LEXA_SUB, lexa_t, teclas.LEXA, "_btn_tecla_lexa_arr"),
        ):
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            fila.add_css_class("fila-atajo")
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            col.set_hexpand(True)
            col.append(_lab(titulo, "fila-ajustes-tit", wrap=True))
            col.append(_lab(sub, "fila-ajustes-sub", wrap=True))
            fila.append(col)
            kbd = self._boton_keycap(tecla, lambda q=que: self._cambiar_tecla(q))
            setattr(self, attr, kbd)
            fila.append(kbd)
            cuerpo.append(fila)
        cuerpo.append(_lab(tx.TECLAS_COMO_TIT, "etiqueta"))
        cuerpo.append(_lab(tx.TECLAS_COMO, "cuerpo", wrap=True))
        cuerpo.append(_lab(tx.TECLAS_CAMBIAR_DESPUES, "meta", wrap=True))

    def _arranque_paso_dictado(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_DICTADO, "etiqueta"))
        dictar, lexa = arranque.teclas_dictado()
        cuerpo.append(_lab(tx.ARRANQUE_DICTADO_DET.format(dictar=dictar, lexa=lexa),
                           "cuerpo", wrap=True))
        d = self._arranque_sistema_datos()
        if d is None:
            cuerpo.append(_lab(tx.CLAVES_PROBANDO, "meta"))
            return
        est = arranque.estado_dictado(activo=bool(d.get("hyprwhspr")))
        if est == "ok":
            cuerpo.append(_lab(tx.DICTADO_HW_OK, "meta", wrap=True))
        elif est == "falta":
            cuerpo.append(_lab(tx.DICTADO_HW_FALTA, "cuerpo", wrap=True))
            cmd = _lab(arranque.COMANDO_HYPRWHSPR, "meta", wrap=True)
            cmd.set_selectable(True)
            cuerpo.append(cmd)
            cuerpo.append(_boton(
                tx.DICTADO_COPIAR_CMD, "boton-vidrio",
                lambda: self._copiar_comando_arreglo(arranque.COMANDO_HYPRWHSPR)))
        else:
            cuerpo.append(_lab(tx.DICTADO_HW_APAGADO, "cuerpo", wrap=True))
            cuerpo.append(_boton(tx.DICTADO_ARREGLAR, "boton-vidrio",
                                 self._arranque_arreglar_dictado))
        # Las grabaciones se transcriben en local aunque dictes con Groq.
        from flow_lexa import transcribir
        if transcribir.modelo_local_estado() == "sin_modelo":
            cuerpo.append(_lab(tx.ARRANQUE_MODELO_FALTA, "cuerpo", wrap=True))
            cuerpo.append(_boton(tx.ARRANQUE_MODELO_BAJAR, "boton-vidrio",
                                 self._arranque_bajar_modelo))
        elif transcribir.modelo_local_listo():
            cuerpo.append(_lab(tx.ARRANQUE_MODELO_OK, "meta", wrap=True))
        # Prueba real opcional: el dictado de hyprwhspr pega en el campo con foco.
        cuerpo.append(_lab(tx.DICTADO_PRUEBA_TIT, "etiqueta"))
        cuerpo.append(_lab(tx.DICTADO_PRUEBA_DET.format(dictar=dictar), "meta", wrap=True))
        campo = _entry(tx.DICTADO_PRUEBA_PH)
        ok = _lab("", "meta", wrap=True)
        campo.connect("changed", lambda w, lb=ok: lb.set_text(
            tx.DICTADO_PRUEBA_OK if (w.get_text() or "").strip() else ""))
        cuerpo.append(campo)
        cuerpo.append(ok)

    def _arranque_bajar_modelo(self):
        self.aviso(tx.ARREGLANDO)

        def work():
            try:
                ok, msg = arreglar.ejecutar("modelo_local")
            except Exception:
                ok, msg = False, tx.ARR_ERROR.format(err="")

            def listo():
                self.aviso(msg, check=ok)
                if int(self._arranque_paso or 0) == len(arranque.PASOS) - 1:
                    self._pintar_arranque()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()

    def _arranque_arreglar_dictado(self):
        self.aviso(tx.ARREGLANDO)

        def work():
            try:
                ok, msg = arreglar.ejecutar("hyprwhspr")
            except Exception:
                ok, msg = False, tx.ARR_ERROR.format(err="")

            def listo():
                self.aviso(msg, check=ok)
                if self._arr is not None:
                    self._arr["sistema"] = None   # re-detecta
                if int(self._arranque_paso or 0) == len(arranque.PASOS) - 1:
                    self._pintar_arranque()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()

    def _arranque_paso_resumen(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_RESUMEN_TIT, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_RESUMEN_DET, "cuerpo", wrap=True))
        d = self._arranque_sistema_datos() or {}
        raiz = paths.cerebro_raiz()
        est = {
            "idioma": self._arr.get("idioma"),
            "ia": self._arr["ok"].get("ia") or claves.tiene_ia(),
            "groq": self._arr["ok"].get("groq") or claves.tiene_groq(),
            "gcal": self._arranque_gcal_conectado(),
            "obsidian": str(raiz) if raiz else "",
            "microfono": d.get("microfono"),
            "dictado": bool(d.get("hyprwhspr")),
        }
        for etiqueta, valor in arranque.resumen_lineas(est):
            cuerpo.append(_lab(f"{etiqueta}: {valor}", "meta", wrap=True))

    def _arranque_atras_fn(self):
        self._arranque_paso = max(0, int(self._arranque_paso or 0) - 1)
        self._pintar_arranque()

    def _arranque_sig_fn(self):
        paso = int(self._arranque_paso or 0)
        if paso >= len(arranque.PASOS):
            self._cerrar_arranque(marcar=True)
            return
        self._arranque_paso = paso + 1
        self._pintar_arranque()

    def _al_dictado_sw(self, clave, sw):
        try:
            dictado.guardar({clave: "1" if sw.get_active() else "0"})
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_DICTADO, check=True)

    def _guardar_dictado_max(self, bruto):
        try:
            dictado.guardar({"DICTADO_MAX_SEGUNDOS": bruto})
        except ValueError:
            self.aviso(tx.ERR_SEGUNDOS)
            return
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_DICTADO, check=True)

    def _guardar_llamada_horas(self, max_e, aviso_e):
        def _n(bruto, nombre):
            s = str(bruto or "").strip().replace(",", ".")
            try:
                n = float(s)
            except (TypeError, ValueError):
                raise ValueError(nombre)
            if n < 0:
                raise ValueError(nombre)
            if abs(n - int(n)) < 1e-9:
                return str(int(n))
            return str(n)

        try:
            mx = _n(max_e.get_text(), tx.MAXIMA)
            av = _n(aviso_e.get_text(), "aviso")
        except ValueError:
            self.aviso(tx.ERR_HORAS)
            return
        try:
            ajustes.guardar("llamada_max_horas", mx)
            ajustes.guardar("llamada_aviso_horas", av)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_LLAMADA_HORAS, check=True)

    def _al_reducir(self, sw, *_a):
        try:
            ajustes.guardar("reducir_movimiento", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._aplicar_reducir()

    def _al_modo_silencio(self, sw, *_a):
        try:
            on = bool(sw.get_active())
            ajustes.guardar("modo_silencio", "1" if on else "0")
            sw_s = getattr(self, "_sw_sonido", None)
            if sw_s is not None:   # No molestar tapa el sonido sin borrar tu preferencia
                self._sonido_sync = True
                sw_s.set_active(False if on else ajustes.sonido_recordatorio())
                self._sonido_sync = False
                sw_s.set_sensitive(not on)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.NO_MOLESTAR_ON if sw.get_active() else tx.NO_MOLESTAR_OFF, check=True)

    def _al_idioma(self, clave):
        """Guarda el idioma de la interfaz. Aplica al reiniciar: textos.py elige idioma al importarse."""
        if clave not in tx.IDIOMAS:
            return
        ajustes.guardar("idioma", clave)
        for c, b in getattr(self, "_idioma_chips", []) or []:
            if c == clave:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        if clave != tx.IDIOMA_ACTUAL:
            self._empujar_aviso(
                tx.REINICIAR_APLICAR, check=True, dura=60000,
                acciones=((tx.REINICIAR_BTN, self._reiniciar_app),),
            )

    def _reiniciar_app(self):
        """Relanza el proceso con los mismos argumentos (y la ventana a la vista)."""
        import signal
        args = [a for a in sys.argv[1:] if a != "--smoke"]
        if "--residente" in args and "--mostrar" not in args:
            args.append("--mostrar")
        try:
            signal.signal(signal.SIGUSR1, signal.SIG_IGN)
        except (ValueError, OSError):
            pass
        os.execv(sys.executable, [sys.executable, sys.argv[0], *args])

    def _al_tema(self, clave):
        self._aplicar_tema(clave, aviso=True, inicial=False)

    def _aplicar_tema(self, clave, aviso=True, inicial=False):
        from flow_lexa import css as css_mod
        clave = clave if clave in ("claro", "oscuro", "sistema") else "sistema"
        if not inicial:
            try:
                ajustes.guardar("tema", clave)
            except Exception as err:
                self.aviso(error_humano(err))
                return
        for c, b in getattr(self, "_tema_chips", []) or []:
            if c == clave:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        oscuro = css_mod.aplicar_esquema(Adw, clave)
        css_mod.sync_clase_oscuro(self, oscuro)
        self._conectar_tema_sistema(clave)
        if aviso:
            self.aviso(tx.TEMA_AVISO.format(tema={"sistema": tx.TEMA_SISTEMA, "claro": tx.TEMA_CLARO, "oscuro": tx.TEMA_OSCURO}.get(clave, clave)), check=True)

    def _conectar_tema_sistema(self, clave):
        """Si tema=sistema, sincroniza clase CSS cuando cambia el oscuro del SO."""
        from flow_lexa import css as css_mod
        try:
            sm = Adw.StyleManager.get_default()
        except Exception:
            return
        if self._tema_sig is not None:
            try:
                sm.disconnect(self._tema_sig)
            except Exception:
                pass
            self._tema_sig = None
        if clave != "sistema":
            return

        def al_dark(_sm, _pspec=None):
            if ajustes.tema() != "sistema":
                return
            css_mod.sync_clase_oscuro(self, css_mod.oscuro_activo(Adw))

        try:
            self._tema_sig = sm.connect("notify::dark", al_dark)
        except Exception:
            self._tema_sig = None

    def _capturar_atajo(self, accion, lab_k):
        dlg = Adw.AlertDialog(
            heading=tx.ATAJO_CAMBIAR,
            body=tx.ATAJO_CAPTURANDO,
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.set_close_response("cancel")
        estado = {"hecho": False}

        def al_tecla(_c, keyval, _keycode, state):
            if estado["hecho"]:
                return False
            # Ignorar solo modificadores
            nom = Gtk.accelerator_name(keyval, state & Gtk.accelerator_get_default_mod_mask())
            if not nom or nom in ("Control_L", "Control_R", "Shift_L", "Shift_R",
                                  "Alt_L", "Alt_R", "Super_L", "Super_R"):
                return False
            # Preferir letra simple si no hay mods
            mods = state & Gtk.accelerator_get_default_mod_mask()
            if mods == 0:
                ch = chr(Gdk.keyval_to_unicode(keyval)) if Gdk.keyval_to_unicode(keyval) else ""
                if ch and ch.isprintable() and not ch.isspace():
                    nom = ch
                else:
                    nom = Gdk.keyval_name(keyval) or nom
            estado["hecho"] = True
            if atajos.guardar_tecla(accion, nom):
                try:
                    lab_k.set_text(nom)
                except Exception:
                    pass
                self.aviso(tx.ATAJO_AVISO.format(nom=nom), check=True)
            try:
                dlg.close()
            except Exception:
                pass
            return True

        ctl = Gtk.EventControllerKey()
        ctl.connect("key-pressed", al_tecla)
        try:
            dlg.add_controller(ctl)
        except Exception:
            self.add_controller(ctl)
            self._atajo_captura = ctl
        dlg.choose(self, None, lambda *_: None)

    def _cambiar_tecla_lexa(self):
        self._cambiar_tecla(teclas.LEXA)

    def _cambiar_tecla_dictar(self):
        self._cambiar_tecla(teclas.DICTAR)

    def _etiqueta_de(self, que):
        return tecla_lexa.etiqueta() if que == teclas.LEXA else tecla_lexa.etiqueta_dictar()

    def _cambiar_tecla(self, que):
        """Captura la tecla nueva de `que` (Lexa o dictado) y la pone en tu escritorio, sea cual sea."""
        dlg = Adw.AlertDialog(
            heading=tx.TECLA_LEXA_TIT if que == teclas.LEXA else tx.TECLA_DICTAR_TIT,
            body=tx.TECLA_LEXA_BODY,
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.set_close_response("cancel")
        estado = {"hecho": False}
        solo_mods = ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R",
                     "Super_L", "Super_R", "Meta_L", "Meta_R", "ISO_Level3_Shift")

        def al_tecla(_c, keyval, _keycode, state):
            if estado["hecho"]:
                return False
            nom = Gdk.keyval_name(keyval) or ""
            if not nom or nom in solo_mods or nom == "Escape":
                return False
            mods = []
            for flag, nombre in ((Gdk.ModifierType.SUPER_MASK, "SUPER"),
                                 (Gdk.ModifierType.CONTROL_MASK, "CTRL"),
                                 (Gdk.ModifierType.ALT_MASK, "ALT"),
                                 (Gdk.ModifierType.SHIFT_MASK, "SHIFT")):
                if state & flag:
                    mods.append(nombre)
            estado["hecho"] = True
            dlg.close()
            combo = " + ".join(mods + [nom])

            def trabajo():
                try:
                    tecla, activa = teclas.aplicar(que, combo)
                except ValueError as err:
                    GLib.idle_add(lambda: self.aviso(str(err)) or False)
                    return
                except Exception as err:
                    GLib.idle_add(lambda: self.aviso(error_humano(err)) or False)
                    return

                def listo():
                    for attr in ("_btn_tecla_lexa" if que == teclas.LEXA else "_btn_tecla_dictar",
                                 "_btn_tecla_lexa_arr" if que == teclas.LEXA else "_btn_tecla_dictar_arr"):
                        b = getattr(self, attr, None)
                        if b is not None:
                            try:
                                b.set_label(self._keycap_label(self._etiqueta_de(que)))
                            except Exception:
                                pass
                    nombre = tecla.replace(" + ", "+")
                    if activa:
                        self.aviso(tx.TECLA_LEXA_AVISO.format(tecla=nombre), check=True)
                    else:
                        self.aviso(tx.TECLA_LEXA_RELOAD)
                    return False
                GLib.idle_add(listo)
            threading.Thread(target=trabajo, daemon=True).start()
            return True

        ctl = Gtk.EventControllerKey()
        ctl.connect("key-pressed", al_tecla)
        try:
            dlg.add_controller(ctl)
        except Exception:
            self.add_controller(ctl)
            self._atajo_captura = ctl
        dlg.choose(self, None, lambda *_: None)

    def _refrescar_obsidian(self):
        """Muestra la carpeta y oculta (no deshabilita) lo de Obsidian si no hay."""
        raiz = paths.cerebro_raiz()
        lab = getattr(self, "_lab_obsidian", None)
        if lab is not None:
            lab.set_text(str(raiz) if raiz else tx.OBSIDIAN_NINGUNA)
            if raiz:
                lab.set_tooltip_text(str(raiz))
        btn = getattr(self, "_btn_obsidian_quitar", None)
        if btn is not None:
            btn.set_visible(bool(ajustes.leer("cerebro_carpeta")))
        card = getattr(self, "_card_confirmar_cerebro", None)
        if card is not None:
            card.set_visible(raiz is not None)
        lab_a = getattr(self, "_arranque_lab_obs", None)
        if lab_a is not None:
            try:
                lab_a.set_text(str(raiz) if raiz else tx.OBSIDIAN_NINGUNA)
            except Exception:
                pass

    def _elegir_obsidian(self, *_a):
        dlg = Gtk.FileDialog()
        dlg.set_title(tx.OBSIDIAN_ELEGIR_TIT)
        raiz = paths.cerebro_raiz()
        if raiz and raiz.is_dir():
            dlg.set_initial_folder(Gio.File.new_for_path(str(raiz)))

        def listo(d, res):
            try:
                f = d.select_folder_finish(res)
            except GLib.Error:
                return
            ruta = f.get_path() if f else None
            if not ruta:
                return
            try:
                ajustes.guardar("cerebro_carpeta", ruta)
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self._refrescar_obsidian()
            self.aviso(tx.OK_OBSIDIAN_CARPETA, check=True)

        dlg.select_folder(self, None, listo)

    def _quitar_obsidian(self, *_a):
        try:
            ajustes.guardar("cerebro_carpeta", "")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._refrescar_obsidian()

    def _al_confirmar_cerebro(self, sw, *_a):
        try:
            ajustes.guardar("confirmar_cerebro", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_CEREBRO, check=True)

    def _guardar_gcal_client(self, cid, secret):
        try:
            gcal.guardar_client(cid, secret)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.CREDS_GUARDADAS, check=True)

    def _al_gcal_login(self):
        def trabajo():
            err = []
            est = {}
            try:
                est = gcal.login()
            except Exception as e:
                err.append(error_humano(e))
            def done():
                if err:
                    self.aviso(err[0])
                else:
                    self.aviso(tx.ENTRASTE_COMO + (est.get("cuenta") or "Google"), check=True)
                    self._recargar()
                return False
            GLib.idle_add(done)
        threading.Thread(target=trabajo, daemon=True).start()
        self.aviso(tx.ABRE_NAVEGADOR)

    def _al_gcal_logout(self):
        try:
            gcal.logout()
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.SESION_CERRADA, check=True)
        self._recargar()

    def _al_gcal_cal(self, cid, sw):
        ids = [x for x in gcal.calendarios_elegidos() if x]
        on = sw.get_active()
        primario = False
        try:
            for c in gcal.listar_calendarios(refrescar=False):
                if c.get("id") == cid and c.get("primario"):
                    primario = True
                    break
        except Exception:
            pass
        if on:
            if cid not in ids:
                ids.append(cid)
            if primario and "primary" not in ids:
                ids.append("primary")
        else:
            ids = [x for x in ids if x != cid]
            if primario:
                ids = [x for x in ids if x != "primary"]
        try:
            gcal.set_calendarios_elegidos(ids)
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_escritura(self, combo, ids):
        i = int(combo.get_selected())
        cid = ids[i] if 0 <= i < len(ids) else "primary"
        try:
            gcal.set_calendario_escritura(cid)
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_parser_ia(self, sw, *_a):
        try:
            ajustes.guardar("gcal_parser_ia", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_resumen(self, sw, *_a):
        try:
            ajustes.guardar("gcal_resumen_activo", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_resumen_voz(self, sw, *_a):
        try:
            ajustes.guardar("gcal_resumen_voz", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _guardar_gcal_hora(self, bruto):
        s = str(bruto or "").strip().replace(".", ":")
        partes = s.split(":")
        try:
            h = int(partes[0])
            m = int(partes[1]) if len(partes) > 1 else 0
        except (TypeError, ValueError):
            self.aviso(tx.ERR_HORA)
            return
        if not (0 <= h <= 23 and 0 <= m <= 59):
            self.aviso(tx.ERR_HORA)
            return
        try:
            ajustes.guardar("gcal_resumen_hora", f"{h:02d}:{m:02d}")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_HORA_RESUMEN, check=True)

    def _guardar_ics(self, ruta):
        ruta = (ruta or "").strip()
        low = ruta.lower()
        if "://" in low and any(low.startswith(s) for s in ("http://", "https://", "webcal://")):
            self.aviso(tx.SOLO_ICS_LOCAL)
            return
        try:
            ajustes.guardar("ics_path", ruta)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_CAL_GUARDADO if ruta else tx.OK_CAL_QUITADO, check=True)

    def _guardar_ics_url(self, url):
        url = (url or "").strip()
        if url and not agenda.url_permitida(url):
            self.aviso(tx.SOLO_HTTPS)
            return
        try:
            agenda.guardar_url_secreta(url)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.URL_GUARDADA if url else tx.URL_QUITADA, check=True)

    def _guardar_ics_hosts(self, bruto):
        try:
            ajustes.guardar("ics_hosts", (bruto or "").strip())
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.HOSTS_GUARDADOS, check=True)

    def _al_sonido(self, sw, *_a):
        if getattr(self, "_sonido_sync", False):
            return
        try:
            ajustes.guardar("recordatorio_sonido", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return

    def _guardar_papelera_dias(self, bruto):
        try:
            n = int(str(bruto or "").strip())
        except (TypeError, ValueError):
            self.aviso(tx.ERR_NUMERO_DIAS)
            return
        if n < 1:
            self.aviso(tx.ERR_MIN_DIA)
            return
        try:
            ajustes.guardar("papelera_dias", str(n))
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.papelera_se_guarda(n), check=True)


perf.instrumentar_clase(Ventana)  # no-op sin FLOW_LEXA_PERF=1
