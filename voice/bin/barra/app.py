"""Ventana de la barra: GTK4 + gtk4-layer-shell. Todo lo que no es GTK está en los otros módulos (probable sin
pantalla). Aquí cada llamada a GTK vive en una función chica y comentada.
Lo no verificable sin pantalla: ver el resumen de la tanda 1."""
import argparse
import json
import math
import os
import sys
import time

from . import ojos as ojos_mod
from . import BIN, ctl, dibujo, escenas_voz, estado as E, juegos, forma, medidas as M, panel as P, texto, vozlexa
from .avisos import demonio, escenas, historial, logica, vista as avisos_vista
from . import menus as menus_mod
from .menus import avisos as menu_avisos, musica as musica_menu
from .menus import base as menus_base, io as menus_io

NS = "lexa"              # namespace de la capa: Hyprland lo usa para blur / ignorealpha
NS_FUERA = "lexa-fuera"  # superficie transparente que atrapa clics fuera de un menú abierto
APP_ID = "ar.lexa.barra"
T_PRUEBA = 1.0           # instante fijo del modo prueba (ticker estable)
ROTA_CADA = 4.8
POLL_VOZ_MS = 100        # cada cuánto se lee voz_estado (como POLL_MS de voz-isla)


# ================================================================ lógica pura (sin GTK)
def parsear_cli(argv):
    p = argparse.ArgumentParser(prog="voz-barra", description="Barra Lexa (GTK4 + layer-shell + Cairo).")
    p.add_argument("--prueba", action="store_true", help="vidrio opaco, datos de fixtures, reloj fijo 10:54 jue 5 nov 2026")
    p.add_argument("--menu", metavar="NOMBRE", help="abre este menú al arrancar")
    p.add_argument("--sin-animacion", action="store_true", help="los resortes saltan al destino")
    p.add_argument("--nombre-dbus", default=APP_ID,
                   help="nombre D-Bus del demonio de avisos (solo con --avisos; por defecto org.lexa.Notifications)")
    p.add_argument("--avisos", action="store_true",
                   help="reclama el nombre D-Bus de avisos (por defecto NO: no pelea con Noctalia hasta la tanda 6)")
    p.add_argument("--escena", metavar="NOMBRE", choices=escenas.ESCENAS,
                   help="con --png: dibuja una escena de aviso (" + ", ".join(escenas.ESCENAS) + ")")
    p.add_argument("--voz", metavar="NOMBRE", choices=vozlexa.ESCENAS_CTL,
                   help="con --png: dibuja una escena de la voz (" + ", ".join(vozlexa.ESCENAS_CTL) + ")")
    p.add_argument("--musica", action="store_true", help="con --prueba: el chip de música con el tema de ejemplo (fixtures/musica.json)")
    p.add_argument("--png", metavar="RUTA", help="renderiza un cuadro a PNG con cairo puro (sin GTK) y sale")
    a = p.parse_args(argv)
    if a.menu and a.menu not in M.MENUS:
        p.error("menú desconocido: " + a.menu + " (" + ", ".join(sorted(M.MENUS)) + ")")
    return a


def estado_inicial(prueba):
    """Estado de arranque: en prueba, el fixture (hora fija, ws 2 de 5); si no, vacío hasta que lleguen las fuentes."""
    if prueba:
        return E.Estado(E.cargar_fixture("estado"))
    return E.Estado()


def con_musica(est, a):
    """--prueba --musica: el estado trae el tema del fixture (chip visible)."""
    if a.prueba and getattr(a, "musica", False):
        est.poner("musica", E.cargar_fixture("musica"))
    return est


def renderizar_png(a):
    """--png: un cuadro de la barra con cairo puro. Con --menu, con el panel ya abierto (sin animación)."""
    if a.escena:
        escenas.escena_png(a.escena, a.png, prueba=a.prueba)
        return 0
    if a.voz:
        escenas_voz.escena_png(a.voz, a.png, prueba=a.prueba)
        return 0
    est = con_musica(estado_inicial(a.prueba), a)
    pn = P.Panel(reduce=True)
    if menus_mod.es_nuevo(a.menu):
        return renderizar_menu_png(a, est, pn)
    if a.menu:
        est.poner("menu", a.menu)
        pn.abrir(a.menu)
    pw, ph, cx = pn.forma()
    dibujo.render_png(a.png, est.copia(), T_PRUEBA, None, pw, ph, cx, prueba=a.prueba)
    return 0


def datos_menu(nombre, prueba, ahora, io=None, dnd=False):
    """Datos de un menú: fixtures en --prueba; si no, los reales (bloquea: la ventana lo llama en un hilo)."""
    if prueba:
        d = menus_mod.fixture(nombre, ahora)
        if nombre == "control":
            d["dnd"] = bool(dnd)
        return d
    mod = menus_mod.modulo(nombre)
    return mod.cargar(io, dnd=dnd) if nombre == "control" else mod.cargar(io)


def ahora_de(prueba):
    import datetime
    from .fuentes import menus as fdatos
    return fdatos.ahora_prueba() if prueba else datetime.datetime.now()


def construir_menu(nombre, datos, prueba):
    return menus_mod.modulo(nombre).construir(datos, ahora=ahora_de(prueba))


def renderizar_menu_png(a, est, pn, ui=None, datos=None):
    """--menu <nuevo> --png: el menú anclado bajo su gadget, con cairo puro (misma ruta que la ventana)."""
    barra = dibujo.Barra(prueba=a.prueba)
    if os.environ.get("LEXA_NODIBUJA"):                  # diagnóstico: sin dibujo, mide el costo del resto (GTK + animación)
        barra.dibujar = lambda *a_, **k_: None
    it = next((i for i in barra.items(est.copia()) if i.get("menu") == a.menu), None)
    datos = datos if datos is not None else datos_menu(a.menu, a.prueba, ahora_de(a.prueba))
    m = construir_menu(a.menu, datos, a.prueba)
    est.poner("menu", a.menu)
    pn.abrir(a.menu, dibujo.centro_x(it) if it else None, it["w"] if it else 0, (m.pw, m.ph))
    pw, ph, cx = pn.forma()
    dibujo.render_png(a.png, est.copia(), T_PRUEBA, None, pw, ph, cx, prueba=a.prueba,
                      contenido=lambda cr, cx_, pw_, ph_: m.dibujar(cr, cx_, pw_, ph_, 10.0, ui or {}))
    return 0


# ================================================================ GTK (no se prueba sin pantalla)
def cargar_gtk():
    """Importa GTK4 + Gtk4LayerShell. RuntimeError con mensaje claro si falta algo (GTK3 no sirve)."""
    os.environ.setdefault("GSK_RENDERER", "cairo")
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell
        import cairo
    except (ImportError, ValueError) as e:
        raise RuntimeError(f"falta GTK4 / Gtk4LayerShell: {e}") from e
    if not Gtk4LayerShell.is_supported():
        raise RuntimeError("el compositor no soporta layer-shell")
    return Gtk, Gdk, GLib, Gio, Gtk4LayerShell, cairo


def preparar_layer_shell(L, win):
    """Capa TOP del namespace 'lexa', anclada arriba+izq+der (ancho completo), zona exclusiva = 79 (alto de la
    barra + margen: las ventanas empiezan debajo) y teclado a pedido (EXCLUSIVE solo con el buscador abierto)."""
    L.init_for_window(win)
    L.set_namespace(win, NS)
    L.set_layer(win, L.Layer.TOP)
    for borde in (L.Edge.TOP, L.Edge.LEFT, L.Edge.RIGHT):
        L.set_anchor(win, borde, True)
        L.set_margin(win, borde, 0)
    L.set_anchor(win, L.Edge.BOTTOM, False)
    L.set_exclusive_zone(win, M.YB)
    L.set_keyboard_mode(win, L.KeyboardMode.NONE)    # sin teclado: no le roba el foco a la terminal (solo el buscador lo pide)


def preparar_layer_shell_fuera(L, win):
    """Superficie OVERLAY de pantalla completa, transparente, sin zona exclusiva (-1), solo para capturar el
    clic fuera del menú. Existe únicamente mientras hay un menú abierto."""
    L.init_for_window(win)
    L.set_namespace(win, NS_FUERA)
    L.set_layer(win, L.Layer.OVERLAY)
    for borde in (L.Edge.TOP, L.Edge.LEFT, L.Edge.RIGHT, L.Edge.BOTTOM):
        L.set_anchor(win, borde, True)
    L.set_exclusive_zone(win, -1)
    L.set_keyboard_mode(win, L.KeyboardMode.NONE)


def aplicar_css(Gtk, Gdk):
    """Ventana sin fondo propio: lo que se ve es solo lo que dibuja Cairo."""
    prov = Gtk.CssProvider()
    css = "window.lexa-barra, window.lexa-fuera { background: none; }"
    try:
        prov.load_from_string(css)           # GTK >= 4.12
    except AttributeError:
        prov.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)


def aplicar_region_fuera(win, cairo, rects, pantalla=(1920, 1200)):
    """La superficie de 'clic afuera' recibe clics en toda la pantalla MENOS la barra y el panel."""
    surf = win.get_surface()
    if surf is None:
        return False
    reg = cairo.Region(cairo.RectangleInt(0, 0, pantalla[0], pantalla[1]))
    for x, y, w, h in rects:
        reg.subtract(cairo.RectangleInt(x, y, w, h))
    surf.set_input_region(reg)
    return True


def crear_area(Gtk, ancho, alto, alto_activo):
    """Área de dibujo que le pide a GTK solo la franja activa (barra + panel + sombra) en vez de toda la superficie
    ancho x alto (1920 x 1014 = 7,8 MB subidos a la GPU en cada cuadro). Mismas coordenadas que antes (origen 0,0).
    Solo con LEXA_AREA_ACTIVA=1 (experimento del plan 004: no bajó la CPU, quedó apagado). Si no, o ante cualquier fallo,
    Gtk.DrawingArea de siempre."""
    def completa():
        da = Gtk.DrawingArea()
        da.set_content_width(ancho)
        da.set_content_height(alto)
        return da
    if not os.environ.get("LEXA_AREA_ACTIVA"):
        return completa()
    try:
        import gi
        gi.require_version("Graphene", "1.0")
        from gi.repository import Graphene

        class AreaActiva(Gtk.Widget):
            __gtype_name__ = "LexaAreaActiva"

            def __init__(self):
                super().__init__()
                self._f = None

            def set_draw_func(self, f):
                self._f = f

            def do_measure(self, orientation, _for_size):
                n = ancho if orientation == Gtk.Orientation.HORIZONTAL else alto
                return (n, n, -1, -1)

            def do_snapshot(self, snapshot):
                if self._f is None:
                    return
                a = max(1, min(alto, int(math.ceil(alto_activo()))))
                cr = snapshot.append_cairo(Graphene.Rect().init(0, 0, ancho, a))
                self._f(self, cr, ancho, a)
        return AreaActiva()
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        return completa()


def aplicar_region_entrada(win, cairo, rects):
    """Gdk.Surface.set_input_region: solo estos rectángulos reciben clics; el resto deja pasar."""
    surf = win.get_surface()
    if surf is None:
        return False
    reg = cairo.Region()
    for x, y, w, h in rects:
        reg.union(cairo.RectangleInt(x, y, w, h))
    surf.set_input_region(reg)
    return True


def mostrar(a):
    Gtk, Gdk, GLib, Gio, L, cairo = cargar_gtk()
    aplicar_css(Gtk, Gdk)
    est = con_musica(estado_inicial(a.prueba), a)
    barra = dibujo.Barra(prueba=a.prueba)
    pn = P.Panel(reduce=P.sin_animacion(a.sin_animacion))
    S = {"ui": {}, "items": None, "rects": None, "tick": None, "t0": time.monotonic(), "t_prev": None,
         "fuera": None, "win": None, "ver": -1, "dnd_antes": None}
    app = Gtk.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
    # ---- avisos: la lógica (historial, cola, DND) vive siempre; el nombre D-Bus se reclama solo con --avisos
    svc = logica.Gestor(historial.Historial(), al_cambiar=lambda: GLib.idle_add(on_cambio))
    S["escena"], S["menu_av"], S["uic"] = None, None, {}
    S["t_abierto"], S["reloj_av"], S["t_av"], S["cx_av"] = time.monotonic(), None, 0.0, None
    S["nm"], S["cx_nm"], S["arr"], S["arr_t"] = None, None, None, 0.0     # menú nuevo abierto, ancla, arrastre de deslizador
    S["voz_ui"] = {}                                                                          # lo que tocaste en la escena (ruta, resumen, juego)
    S["voz"], S["voz_dec"], S["voz_clave"], S["voz_esc"], S["voz_est"] = vozlexa.Voz(), None, None, None, {}   # la VOZ (tanda 3b)
    S["t_dib"] = T_PRUEBA
    from .teclas import VigiaTeclas
    S["teclas"] = VigiaTeclas(lambda: GLib.idle_add(tecla_afuera),
                              lambda: GLib.idle_add(lambda: (cerrar_ojos() if mirar_abierto() else None, False)[1]))
    from concurrent.futures import ThreadPoolExecutor
    cargas = ThreadPoolExecutor(max_workers=3, thread_name_prefix="cargas")      # lecturas al abrir un menú: no esperan a las acciones
    trabajo = ThreadPoolExecutor(max_workers=1, thread_name_prefix="menus")      # cargas y acciones, fuera del hilo de dibujo
    io_menus = menus_io.IO(dnd=lambda v: GLib.idle_add(lambda: (svc.set_dnd(v), False)[1]))

    def items():
        # la disposición depende solo del estado visible: se recalcula cuando cambia la versión del estado
        if S["items"] is None or S["ver"] != est.version:
            S["items"], S["ver"] = barra.items(est.copia()), est.version
        return S["items"]

    def cambio(clave, valor):
        """Llamado desde hilos de las fuentes: pasa el cambio al hilo principal de GTK."""
        GLib.idle_add(aplicar_dato, clave, valor)

    def aplicar_dato(clave, valor):
        if clave == "bateria" and valor.get("presente"):         # historial de 24 h del menú Batería (solo si cambió)
            from .fuentes import menus as fdatos
            fdatos.anotar_bateria(valor["pct"], valor.get("cargando"))
        if est.poner(clave, valor):
            S["items"] = None
            if clave == "musica":
                musica_cambio(valor)
            pedir_cuadro()
        return GLib.SOURCE_REMOVE

    # ---- música (tanda 4): eventos del --follow; el eq late a ~20 cuadros/s solo mientras suena
    def musica_cambio(m):
        n = S["nm"]
        if n is not None and n["nombre"] == "musica" and S["arr"] is None:
            if m.get("presente") or n["datos"] is not None:
                n["datos"] = musica_menu.datos_de_estado(m, n["datos"])
                rearmar_nuevo()
        if m.get("sonando") and not S.get("anim_musica"):
            S["anim_musica"] = True
            GLib.timeout_add(140 if pn.reduce else 50, anim_musica)     # reducir movimiento: el ritmo de antes

    def anim_musica():
        if not est.copia()["musica"].get("sonando"):
            S["anim_musica"] = False
            pedir_cuadro()                       # un último cuadro: el eq queda quieto
            return GLib.SOURCE_REMOVE
        pedir_cuadro()
        return GLib.SOURCE_CONTINUE

    def progreso_musica():
        """Con el menú abierto: la barra y los tiempos avanzan solos (interpolación, sin consultar a playerctl)."""
        n = S["nm"]
        if n is None or n["nombre"] != "musica" or pn.menu != "musica":
            S["prog_musica"] = False
            return GLib.SOURCE_REMOVE
        if n["datos"] is not None and n["datos"].get("sonando") and S["arr"] is None:
            n["menu"] = construir_menu("musica", n["datos"], a.prueba)
            pedir_cuadro()
        return GLib.SOURCE_CONTINUE

    # ---- avisos (hilo principal)
    def sincronizar():
        for k, v in svc.estado().items():
            if est.poner(k, v):
                S["items"] = None

    def on_cambio():
        """Algo cambió en los avisos (llegó, venció, se cerró, DND, leído): estado, panel y reloj al día."""
        sincronizar()
        if not svc.linea:
            if S.get("linea_t"):
                GLib.source_remove(S["linea_t"])
            S["linea_t"], S["linea_prog"] = None, None
        elif svc.linea != S.get("linea_prog"):     # aviso sin tarjeta (Dictado): una línea en la isla y se va sola
            # un solo reloj por línea: antes cada on_cambio (cualquier cambio de avisos) sumaba otro y un reloj viejo
            # podía borrar antes de tiempo una línea nueva
            if S.get("linea_t"):
                GLib.source_remove(S["linea_t"])

            def fin_linea():
                S["linea_t"], S["linea_prog"] = None, None
                svc.limpiar_linea()
                return False
            S["linea_prog"] = svc.linea
            S["linea_t"] = GLib.timeout_add_seconds(logica.SEG_LINEA, fin_linea)
        refrescar_aviso()
        arrancar_reloj_avisos()
        if pn.menu == "avisos":
            armar_menu_avisos()
        pedir_cuadro()
        return GLib.SOURCE_REMOVE

    def refrescar_aviso():
        """El aviso usa el panel central salvo que haya un menú abierto (el menú tiene prioridad)."""
        esc = avisos_vista.escena_de(svc.escena())
        S["escena"] = esc
        if esc is not None and (pn.menu in (None, "aviso") or voz_duena()) and not (mirar_abierto() and voz_duena()):
            if pn.menu is None:
                S["t_abierto"] = time.monotonic()
            pn.abrir("aviso", tam=(esc.pw, esc.ph))
            pedir_cuadro(0.7)
        elif esc is None and pn.menu == "aviso":
            pn.cerrar()
            refrescar_voz()

    # ---- la VOZ de Lexa (tanda 3b): escenas del v4 en el panel central y estado del Nudo / botón Charla
    def voz_duena():
        """El panel 'lexa' lo abrió la voz (no un menú pedido con `menu lexa`)."""
        return pn.menu == "lexa" and S.get("menu_est") is None

    def mirar_abierto():
        """voz-ojos mirar tiene su panel abierto en la barra (escena 'mirar')."""
        return (S.get("voz_dec") or {}).get("escena") == "mirar"

    def refrescar_voz():
        esc = S["voz_esc"]
        idm = ((S.get("voz_dec") or {}).get("datos") or {}).get("id") if mirar_abierto() else None
        if esc is not None and idm and idm != S.get("ojos_tomado"):
            S["ojos_tomado"] = idm       # una sola vez por pregunta: si después abrís otro menú a mano, se respeta
            if pn.menu == "aviso":
                pn.cerrar()                 # el aviso sigue en su cola y en el historial; solo cede el panel
            elif pn.menu is not None and not voz_duena():
                cerrar_menu()               # lo que Lexa mira tiene prioridad sobre el menú abierto (la música sigue sonando; los avisos esperan)
        if esc is not None and (pn.menu is None or voz_duena()):
            if pn.menu is None:
                S["t_abierto"] = time.monotonic()
            pn.abrir("lexa", tam=(esc.pw, esc.ph))
        elif esc is None and voz_duena():
            pn.cerrar()

    def sondear_voz():
        """Cada ~100 ms: lee voz_estado.estado_efectivo() y compañía. Una falla de lectura nunca tumba la barra."""
        try:
            dec = S["voz"].sondear()
        except Exception as e:
            from .fuentes import registrar_lanza
            registrar_lanza(["voz-error", repr(e)[:120]])
            return GLib.SOURCE_CONTINUE
        S["voz_dec"] = dec
        S["voz_est"] = vozlexa.para_barra(dec)
        sincronizar_fuera()
        est.poner("voz", {k: dec[k] for k in ("escena", "estado", "charla", "modo", "origen")})
        k = vozlexa.clave(dec) + json.dumps(S["voz_ui"].get(dec["escena"]), sort_keys=True, default=str)
        if not dec["escena"]:
            S["voz_ui"].clear()
        if k != S["voz_clave"]:
            S["voz_clave"] = k
            S["voz_esc"] = escenas_voz.construir(dec["escena"], datos_voz(dec)) if dec["escena"] else None
            refrescar_voz()
            pedir_cuadro(0.7)
        if dec["animar"]:
            pedir_cuadro(0.25)
        return GLib.SOURCE_CONTINUE

    def datos_voz(dec):
        """Datos de la escena con lo que el usuario tocó en ella (modo de la ruta, resumen elegido, partida de tres en raya)."""
        return dict(dec["datos"], **S["voz_ui"].get(dec["escena"], {}))

    def tocar_voz(escena, **cambios):
        """Guarda un cambio de la escena y la mantiene abierta un rato más (la forzada vence sola a los 8 s)."""
        S["voz_ui"].setdefault(escena, {}).update(cambios)
        S["voz"].forzar(escena, vozlexa.SEG_INTERACTIVA)

    def lanzar_voz(cmd, **kw):
        if a.prueba:
            from .fuentes import registrar_lanza
            registrar_lanza(["(prueba, no se lanza)"] + list(cmd))
            return None
        return vozlexa.lanzar(cmd, **kw)

    def charla_clic(clic):
        """Botón Oído de la barra: prende o apaga el oído (voz-escucha) a mano. Por defecto está apagado; prendido escucha
        "Lexa, <orden>" sin parar hasta que lo apagues. El clic derecho no hace nada."""
        if clic == "der":
            return
        dec = S["voz_dec"] or {}
        if a.prueba:
            from .fuentes import registrar_lanza
            registrar_lanza(["(prueba) oído", "apagar" if dec.get("charla") == "on" else "encender"])
        elif dec.get("charla") == "on":
            apagar_oido()
        else:
            encender_oido()
        S["voz"].olvidar_charla()
        GLib.timeout_add(500, lambda: (S["voz"].olvidar_charla(), sondear_voz(), False)[2])

    def abrir_chat():
        """Pestaña Charla del menú: el modo charla (chat hablado con Lexa). Si ya está corriendo, solo muestra el panel."""
        dec = S["voz_dec"] or {}
        if not dec.get("chat"):
            lanzar_voz(vozlexa.comando_charla("encender"))
            S["voz"].olvidar_chat()
        S["voz"].forzar("ninguna")

    def accion_voz(z):
        """Clic en una zona de la escena de voz."""
        i, dec = z["id"], S["voz_dec"] or {}
        if i == "deshacer":
            cmd = vozlexa.cmd_deshacer(dec.get("datos"))
            if cmd:
                lanzar_voz(cmd)
                d = dec["datos"]["deshacer"]
                S["voz"].deshecho(d.get("id"))
        elif i == "entrar":
            cmd = vozlexa.cmd_entrar(z.get("link"))
            if cmd:
                lanzar_voz(cmd)
        elif i == "nomolestar":
            if not a.prueba:
                vozlexa.alternar_no_molestar()
            pedir_cuadro()
            S["voz"].forzar(dec.get("escena") or "agenda", vozlexa.SEG_INTERACTIVA)
        elif i.startswith("dia:"):
            vozlexa.elegir_dia(i[4:])
            S["voz"].forzar("agenda", vozlexa.SEG_INTERACTIVA)
            S["voz_clave"] = None
            sondear_voz()
            pedir_cuadro(0.4)
        elif i.startswith("tab:"):
            if z.get("menu") == "charla":           # pestaña Charla: el chat (modo charla); se enciende si no estaba
                abrir_chat()
                S["voz_clave"] = None
                sondear_voz()
                return
            if z.get("menu") != "musica" and z.get("menu") in vozlexa.PANEL:      # Cómo llegar (ruta) y Más (capacidades) son escenas de Lexa, no menús
                forzar_voz(z["menu"], vozlexa.SEG_INTERACTIVA)
                return
            if z.get("menu"):
                abrir_menu(z["menu"], next((it for it in items() if it.get("menu") == z["menu"]), None))
            return
        elif i.startswith("ir:"):               # un pedido de "Qué puedo hacer": abre su escena (o el menú si no tiene)
            destino = i[3:]
            if destino in vozlexa.PANEL:
                forzar_voz(destino, vozlexa.SEG_INTERACTIVA)
            elif z.get("menu"):
                abrir_menu(z["menu"], next((it for it in items() if it.get("menu") == z["menu"]), None))
            return
        elif i.startswith("r:"):
            tocar_voz("resumen", modo=i[2:])
        elif i.startswith("modo:"):
            tocar_voz("ruta", modo=i[5:])
        elif i in ("maps", "maps_tab", "fuentes"):
            cmd = vozlexa.cmd_entrar(z.get("link"))
            if cmd:
                lanzar_voz(cmd)
        elif i == "importantes":
            abrir_menu("correo", next((it for it in items() if it.get("menu") == "correo"), None))
            return
        elif i.startswith("c:") and dec.get("escena") == "juego":
            tocar_voz("juego", **escenas_voz.juego_jugar(datos_voz(dec), int(i[2:])))
        elif i == "otra" and dec.get("escena") == "juego":
            tocar_voz("juego", **escenas_voz.juego_reiniciar(datos_voz(dec)))
        elif i.startswith("g:") and dec.get("escena") == "juego":
            tocar_voz("juego", **escenas_voz.juego_modo(i[2:], datos_voz(dec)))
        elif i.startswith("m:") and dec.get("escena") == "juego":
            tocar_voz("juego", **juegos.memoria_tocar(datos_voz(dec), int(i[2:])))
        elif i.startswith("t:") and dec.get("escena") == "juego":
            tocar_voz("juego", **juegos.trivia_responder(datos_voz(dec), int(i[2:])))
        elif i == "sig" and dec.get("escena") == "juego":
            tocar_voz("juego", **juegos.trivia_siguiente(datos_voz(dec)))
        elif i.startswith("k:") and dec.get("escena") == "juego":
            tocar_voz("juego", **juegos.calculo_responder(datos_voz(dec), int(i[2:])))
        elif i == "apagar_charla":               # botón Apagar del panel de charla: corta el modo charla
            lanzar_voz(vozlexa.comando_charla("apagar"))
            S["voz"].olvidar_chat()
            S["voz"].forzar("ninguna")
        elif i == "apagar":                      # botón redondo de la cinta: apaga el oído, igual que el botón Oído
            if dec.get("charla") == "on":
                charla_clic("izq")
        elif i == "chat_mic":                    # micrófono del campo "Escribile o hablale": entra al modo charla
            abrir_chat()
        elif i == "pausar":                      # (sin uso: el oído no se pausa a mano)
            charla_clic("der")
        elif i == "historial":                   # botón Historial de Charlando: abre / cierra los últimos turnos
            tocar_voz("charla", historial_abierto=not (S["voz_ui"].get("charla") or {}).get("historial_abierto"))
        elif i == "copiar":
            if not a.prueba:
                vozlexa.copiar(z.get("texto", ""))
        elif i == "ojos_cerrar":
            cerrar_ojos()
        elif i.startswith("ojos_buscar:") and dec.get("escena") == "mirar":      # solo buscar el NOMBRE en Google, nunca una URL del modelo
            try:
                o = dec["datos"]["opciones"][int(i[12:])]
            except (ValueError, IndexError, KeyError, TypeError):
                o = None
            cmd = ojos_mod.cmd_buscar(o["nombre"]) if o else None
            if cmd:
                lanzar_voz(cmd)
        elif i.startswith("aviso:"):
            S["voz"].clic_aviso(int(i[6:]))
        sondear_voz()

    def cerrar_ojos():
        """Esc o ×: cierra el panel de ojos (borra el JSON y la miniatura)."""
        S["voz"].ojos.cerrar()
        S["voz_clave"] = None
        sondear_voz()
        pedir_cuadro(0.7)

    def forzar_voz(nombre, seg):
        S["voz_ui"].clear()
        S["voz"].forzar(nombre, seg)
        S["voz_clave"] = None
        sondear_voz()

    def arrancar_reloj_avisos():
        # vencimientos: un cronómetro de 100 ms que solo existe mientras haya avisos mostrándose
        if S["reloj_av"] is None and svc.activos:
            S["t_av"] = time.monotonic()
            S["reloj_av"] = GLib.timeout_add(100, reloj_avisos)

    def reloj_avisos():
        ahora = time.monotonic()
        dt, S["t_av"] = ahora - S["t_av"], ahora
        svc.tick(dt)
        if svc.activos:
            return GLib.SOURCE_CONTINUE
        S["reloj_av"] = None
        return GLib.SOURCE_REMOVE

    def armar_menu_avisos():
        items = [dict(e, leido=False) if e["id"] in S.get("nuevos", ()) else e for e in svc.hist.copia()]
        m = menu_avisos.construir(items, svc.dnd, svc.silenciados)
        S["menu_av"] = m
        if pn.menu == "avisos" and S["cx_av"]:
            pn.abrir("avisos", S["cx_av"][0], S["cx_av"][1], (m.pw, m.ph))

    # ---- menús (en la tanda 1 el panel es solo la forma)
    CACHE_MENUS = {}

    def precargar():
        """Lee en segundo plano los datos de los menús rápidos para que abran sin 'Cargando…'."""
        try:
            from . import apps_indice as _ai
            cargas.submit(_ai.precargar)          # índice de apps + iconos del buscador (una vez; luego solo si cambian las carpetas)
        except Exception:
            pass
        for n in ("control", "red", "hoy", "bateria", "audio", "correo"):
            if n in menus_mod.TODOS:
                def t(n=n):
                    try:
                        d = datos_menu(n, False, None, io_menus, svc.dnd)
                        GLib.idle_add(lambda: (CACHE_MENUS.__setitem__(n, d), False)[1])
                    except Exception:
                        pass
                cargas.submit(t)
        return GLib.SOURCE_CONTINUE

    GLib.timeout_add_seconds(2, lambda: (precargar(), False)[1])
    GLib.timeout_add_seconds(45, precargar)

    def abrir_nuevo(nombre, cx_b, w_b):
        """Menús de la tanda 3: se abren al instante con 'Cargando…' y los datos llegan desde un hilo."""
        mod = menus_mod.modulo(nombre)
        S["cx_nm"], S["uic"] = (cx_b, w_b), {}
        S["nm"] = {"nombre": nombre, "mod": mod, "datos": None, "menu": menus_mod.cargando(nombre)}
        est.poner("menu_confirma", None)
        if a.prueba or nombre in ("apagar", "buscar"):
            S["nm"]["datos"] = datos_menu(nombre, a.prueba, ahora_de(a.prueba), io_menus, svc.dnd)
            S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], a.prueba)
        else:
            if nombre == "musica" and est.copia()["musica"].get("presente"):
                # ya hay datos en vivo: se abre al instante; la lectura única (posición exacta) llega después
                S["nm"]["datos"] = musica_menu.datos_de_estado(est.copia()["musica"])
                S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], False)
            elif nombre in CACHE_MENUS:
                # últimos datos conocidos: se abre ya con contenido (nunca 'Cargando…') y se refresca por detrás
                S["nm"]["datos"] = CACHE_MENUS[nombre]
                S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], False)
            def tarea():
                d = datos_menu(nombre, False, None, io_menus, svc.dnd)
                GLib.idle_add(lambda: (llegaron(nombre, d), False)[1])
            cargas.submit(tarea)
        return (S["nm"]["menu"].pw, S["nm"]["menu"].ph)

    def llegaron(nombre, datos):
        CACHE_MENUS[nombre] = datos
        if S["nm"] is None or S["nm"]["nombre"] != nombre:
            return
        S["nm"]["datos"] = datos
        rearmar_nuevo()

    def rearmar_nuevo():
        n = S["nm"]
        if n is None or n["datos"] is None:
            return
        n["menu"] = construir_menu(n["nombre"], n["datos"], a.prueba)
        est.poner("menu_confirma", n["datos"].get("confirma"))
        if pn.menu == n["nombre"] and S["cx_nm"]:
            pn.abrir(n["nombre"], S["cx_nm"][0], S["cx_nm"][1], (n["menu"].pw, n["menu"].ph))
        pedir_cuadro(cola_entrada(n["nombre"]))

    def cola_entrada(nombre):
        """Cuadros extra tras abrir/rearmar un menú: solo lo que dura la entrada del contenido (Avisos entra escalonado
        0,08 + 0,3 + 0,04 s por bloque; antes eran 0,7 s fijos que cortaban listas largas y sobraban en el resto)."""
        if pn.reduce:
            return 0.05
        # el último bloque termina en 0,08 (demora) + 0,04 x índice tope + 0,3 (entrada): Avisos tope 9 (3 + min(i, 6)),
        # menús nuevos tope 8 (min(i, 8)). Cuenta desde que se abrió (t_abierto): al rearmar no se alarga de más.
        # (Antes: Avisos 0,45 + 0,04 por aviso del historial, hasta 2,5 s de cuadros completos sin nada que mover.)
        fin = 0.08 + 0.04 * (9 if nombre == "avisos" else 8) + 0.3 + 0.02
        return max(0.05, S["t_abierto"] + fin - time.monotonic())

    def aplicar_accion(accion):
        """Ejecuta la acción de un menú nuevo (en el hilo de trabajo) y rearma el menú con los datos nuevos."""
        n = S["nm"]
        if n is None or n["datos"] is None:
            return False
        if n["nombre"] == "buscar":
            accion = dict(accion, texto=S["uic"].get("texto", ""))
        datos, nombre = n["datos"], n["nombre"]

        if accion.get("tipo") == "texto":            # escribir: puro y barato, directo (la cola de trabajo puede estar ocupada)
            aplicado(nombre, n["mod"].reducir(datos, accion, io_menus))
            return True

        def tarea():
            nd = n["mod"].reducir(datos, accion, io_menus)
            GLib.idle_add(lambda: (aplicado(nombre, nd), False)[1])
        trabajo.submit(tarea)
        return True

    def aplicado(nombre, nd):
        if S["nm"] is None or S["nm"]["nombre"] != nombre:
            return
        cerrar = nd.pop("cerrar", False)
        ir = nd.pop("ir_menu", None)            # p. ej. Hoy → 'Ver calendario': abre otro menú bajo su gadget
        S["nm"]["datos"] = nd
        rearmar_nuevo()
        if cerrar:
            cerrar_menu()
        elif ir:
            abrir_menu(ir, next((i for i in items() if i.get("menu") == ir), None))

    def abrir_menu(nombre, it=None, teclado=False):
        if nombre == "vpn":              # escudo VPN: abre la app de Proton VPN
            import shutil
            import subprocess
            if shutil.which("protonvpn-app"):
                cmd = ["abrir-aqui", "protonvpn-app"] if shutil.which("abrir-aqui") else ["protonvpn-app"]
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                except OSError:
                    pass
            return
        if nombre == "red":              # Wi-Fi/VPN: abre el panel Network de Noctalia (pide clave, redes guardadas, olvidar, auto-conectar)
            import shutil
            import subprocess
            if shutil.which("noctalia"):
                try:
                    subprocess.Popen(["noctalia", "msg", "panel-toggle", "control-center", "network"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except OSError:
                    pass                 # sin noctalia: sigue con el menú de red propio de la barra
        S["teclado"] = teclado         # abierto desde un atajo: la barra toma el teclado (flechas, Enter, Esc) mientras esté abierto
        if S["voz"].forzada is not None:        # un menú de la barra reemplaza a "Tu día" (si no, al cerrarse el menú vuelve la agenda)
            S["voz"].forzar("ninguna")
            S["voz_clave"] = None
            sondear_voz()
        cx_b, w_b = (dibujo.centro_x(it), it["w"]) if it else (None, 0)
        tam = None
        if menus_mod.es_nuevo(nombre):
            tam = abrir_nuevo(nombre, cx_b, w_b)
        else:
            S["nm"] = None
        if nombre == "avisos":
            # se ven los no leídos de esta apertura (punto lav) aunque abrir el menú ya los marque leídos
            S["nuevos"] = {e["id"] for e in svc.hist.copia() if not e["leido"]}
            S["cx_av"] = (cx_b, w_b)
            S["uic"] = {}
            items = [dict(e, leido=False) if e["id"] in S["nuevos"] else e for e in svc.hist.copia()]
            S["menu_av"] = menu_avisos.construir(items, svc.dnd, svc.silenciados)
            tam = (S["menu_av"].pw, S["menu_av"].ph)
        if nombre == "musica" and not S.get("prog_musica"):
            S["prog_musica"] = True
            GLib.timeout_add(500, progreso_musica)
        S["t_abierto"] = time.monotonic()
        pn.abrir(nombre, cx_b, w_b, tam)
        est.poner("menu", nombre)
        S["menu_est"] = nombre
        svc.set_menu_abierto(True)
        if nombre == "avisos":
            svc.abrir_menu_avisos()
        mostrar_fuera()
        pedir_cuadro(cola_entrada(nombre))

    def cerrar_menu():
        if est.copia()["menu"] is None:
            return
        pn.cerrar()
        est.poner("menu", None)
        S["menu_est"] = None
        est.poner("menu_confirma", None)
        S["nm"], S["arr"] = None, None
        ocultar_fuera()
        svc.set_menu_abierto(False)
        refrescar_voz()
        pedir_cuadro()

    def clic_panel(x, y):
        """Clic dentro del panel (bajo la barra): avisos emergentes y menú Avisos."""
        cx = pn.forma()[2]
        if voz_duena() and S["voz_esc"] is not None:
            z = avisos_vista.zona_en(S["voz_esc"].zonas(cx), x, y)
            if z is not None:
                accion_voz(z)
            elif (S["voz_dec"] or {}).get("escena") == "aviso":
                S["voz"].cerrar_aviso_sin_botones()      # tocar el texto de un aviso sin botones lo cierra
                sondear_voz()
            return
        if S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
            m = S["nm"]["menu"]
            z = menus_base.zona_en(m.zonas(cx, S["uic"].get("scroll", 0)), x, y)
            if z is not None and z["tipo"] != "desl":      # los deslizadores actúan al presionar y arrastrar
                S["uic"]["foco"] = z["id"] if z.get("foco") else S["uic"].get("foco")
                aplicar_accion(m.accion_clic(z, x))
            return
        if pn.menu == "aviso" and S["escena"] is not None:
            z = avisos_vista.zona_en(S["escena"].zonas(cx), x, y)
            if z is None:
                return
            if z["tipo"] == "boton":
                svc.invocar(z["id"], z["clave"])
            elif z["tipo"] == "mas":
                avisos_vista.alternar_expandido(z["id"])
                refrescar_aviso()
            elif z["tipo"] == "tarjeta":
                svc.tarjeta(z["id"])
            elif z["tipo"] == "pila":
                svc.expandir(True)
            elif z["tipo"] == "cerrar_todo":
                svc.cerrar_todos()
        elif pn.menu == "avisos" and S["menu_av"] is not None:
            m = S["menu_av"]
            z = avisos_vista.zona_en(m.zonas(cx, S["uic"].get("scroll", 0)), x, y)
            if z is None:
                return
            if z["tipo"] == "borrar_todo":
                svc.borrar(None)
            elif z["tipo"] == "dnd":
                svc.set_dnd(not svc.dnd)
            elif z["tipo"] == "borrar":
                borrar_deslizando(z["id"])
            elif z["tipo"] == "borrar_grupo":
                for i_ in z["ids"]:
                    borrar_deslizando(i_)
            elif z["tipo"] == "fila":
                for i_ in z.get("ids") or [z["id"]]:
                    svc.marcar_leidos(i_)

    def borrar_deslizando(id_):
        """La fila se corre 24 px a la derecha y se desvanece (160 ms); después se borra del historial.
        Avanza con el reloj de cuadros (en cada dibujo), no con un timer aparte que desfasa de la pantalla."""
        if pn.reduce:                       # reducir movimiento: se borra sin deslizar
            svc.borrar(id_)
            return
        S["uic"].setdefault("borrando", {})[id_] = 0.0
        S.setdefault("borr_t0", {})[id_] = time.monotonic()
        pedir_cuadro(0.2)

    def avanzar_borrados(ahora):
        t0s = S.get("borr_t0")
        if not t0s:
            return
        for id_, t0 in list(t0s.items()):
            p = min(1.0, (ahora - t0) / 0.16)
            S["uic"].setdefault("borrando", {})[id_] = p
            if p >= 1.0:
                t0s.pop(id_, None)
                GLib.idle_add(lambda i=id_: (S["uic"].get("borrando", {}).pop(i, None), svc.borrar(i), False)[2])
        S["tick_hasta"] = max(S.get("tick_hasta", 0), ahora + 0.05)

    def hover_panel(x, y):
        """Puntero sobre el panel: pausa el vencimiento del aviso y resalta lo que está debajo."""
        cx, pw, ph = pn.forma()[2], pn.forma()[0], pn.forma()[1]
        dentro = abs(x - cx) <= pw / 2 and M.YB <= y <= M.YB + ph
        if pn.menu == "aviso":
            svc.pausar(dentro)
            h = None
            if dentro and S["escena"] is not None:
                z = avisos_vista.zona_en(S["escena"].zonas(cx), x, y)
                if z and z["tipo"] == "boton":
                    h = (z["id"], z["clave"])
                elif z and z["tipo"] == "cerrar_todo":
                    h = "cerrar_todo"
            if h != S["uic"].get("hover"):
                S["uic"]["hover"] = h
                pedir_cuadro()
        elif voz_duena() and S["voz_esc"] is not None:
            z = avisos_vista.zona_en(S["voz_esc"].zonas(cx), x, y) if dentro else None
            h = z["id"] if z else None
            if h != S["uic"].get("hover"):
                S["uic"]["hover"] = h
                pedir_cuadro()
        elif S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
            z = menus_base.zona_en(S["nm"]["menu"].zonas(cx, S["uic"].get("scroll", 0)), x, y) if dentro else None
            h = z["id"] if z else None
            if h != S["uic"].get("hover"):
                S["uic"]["hover"] = h
                pedir_cuadro()
            if S["arr"] is not None:
                arrastrar(x)
        elif pn.menu == "avisos" and S["menu_av"] is not None:
            z = avisos_vista.zona_en(S["menu_av"].zonas(cx, S["uic"].get("scroll", 0)), x, y) if dentro else None
            nuevo = {"hover_fila": z["id"] if z and z["tipo"] in ("fila", "borrar", "borrar_grupo") else None,
                     "hover": z["tipo"] if z and z["tipo"] == "borrar_todo" else None}
            if any(S["uic"].get(k) != v for k, v in nuevo.items()):
                S["uic"].update(nuevo)
                pedir_cuadro()

    def arrastrar(x, final=False):
        """Deslizador bajo el puntero: aplica el valor (a lo sumo cada 80 ms mientras se arrastra, siempre al soltar)."""
        ahora = time.monotonic()
        if S["arr"] is None or S["nm"] is None or not (final or ahora - S["arr_t"] >= (0.03 if S["arr"] == "seek" else 0.08)):
            return
        z = next((z for z in S["nm"]["menu"].zonas(pn.forma()[2], S["uic"].get("scroll", 0)) if z["id"] == S["arr"]), None)
        if z is None:
            return
        S["arr_t"] = ahora
        v = menus_base.valor_desl(z, x)
        if z["id"] == "seek" and not final and S["nm"]["datos"]:
            d = S["nm"]["datos"]                  # el progreso se ve mientras se arrastra; playerctl se llama al soltar
            d["pos"], d["t0"] = d.get("dur", 0) * v / 100.0, time.monotonic()
            S["nm"]["menu"] = construir_menu("musica", d, a.prueba)
            pedir_cuadro()
            return
        aplicar_accion({"id": z["id"], "tipo": "desl", "valor": v})

    def lanzar_buscador():
        from .fuentes import registrar_lanza
        import subprocess
        import shutil
        if not shutil.which("walker"):
            return
        registrar_lanza(["walker"])
        try:
            subprocess.Popen(["walker"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError:
            pass

    def ir_a_workspace(n):
        from .fuentes import registrar_lanza
        import subprocess
        registrar_lanza(["hyprctl", "dispatch", "workspace", str(n)])
        try:
            subprocess.Popen(["hyprctl", "dispatch", "workspace", str(n)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    # ---- superficie de clic afuera (solo con menú abierto)
    def mostrar_fuera():
        if S["fuera"] is not None:
            return
        try:
            w = Gtk.Window(application=app)
            w.set_decorated(False)
            w.add_css_class("lexa-fuera")
            w.remove_css_class("background")
            w.set_default_size(M.SUPERFICIE_W, 1200)
            preparar_layer_shell_fuera(L, w)
            da = Gtk.DrawingArea()
            da.set_content_width(M.SUPERFICIE_W)
            da.set_content_height(1200)
            da.set_draw_func(lambda _a, cr, _w, _h: (cr.set_source_rgba(0, 0, 0, 0.004), cr.paint()))
            w.set_child(da)
            g = Gtk.GestureClick()
            g.connect("pressed", lambda *_: descartar_todo())
            da.add_controller(g)
            w.present()
            S["fuera"] = w
            S["rects_fuera"] = None

            def poner_region():
                # sin menú ni animación no hay cuadro nuevo que recalcule la región: se aplica ya con la última forma
                if S["fuera"] is not w:
                    return False
                if S["rects"] is not None and aplicar_region_fuera(w, cairo, S["rects"]):
                    S["rects_fuera"] = S["rects"]
                    da.queue_draw()                 # el cambio de región se confirma con el siguiente cuadro
                    return False
                return True
            GLib.timeout_add(40, poner_region)
        except Exception:
            import traceback
            traceback.print_exc()

    def descartar_todo():
        """Clic o tecla fuera de la barra: cierra el menú y la escena que el usuario abrió (Tu día, etc.).
        El panel de ojos NO se cierra así (se lee mientras seguís trabajando): solo con Esc, × o al vencer."""
        if mirar_abierto():
            return
        if S["voz"].forzada is not None:
            S["voz"].forzar("ninguna")
            S["voz_clave"] = None
            sondear_voz()
        cerrar_menu()
        sincronizar_fuera()

    def tecla_afuera():
        """Tecla física pulsada: si la barra no tiene el teclado (se escribe en otra ventana), cierra lo abierto."""
        if not (S["win"] is not None and S["win"].is_active()):
            descartar_todo()
        return False

    def sincronizar_fuera():
        """La superficie de clic afuera y el vigía de teclas existen solo con un menú o una escena del usuario abierta."""
        quiere = est.copia()["menu"] is not None or S["voz"].forzada is not None
        if S.get("win") is not None and S.get("L") is not None:
            menu_abierto = est.copia()["menu"]
            modo_t = (S["L"].KeyboardMode.EXCLUSIVE if S.get("teclado") else S["L"].KeyboardMode.ON_DEMAND) if menu_abierto == "buscar" else \
                S["L"].KeyboardMode.EXCLUSIVE if (S.get("teclado") and menu_abierto is not None) else S["L"].KeyboardMode.NONE
            S["L"].set_keyboard_mode(S["win"], modo_t)
        if quiere and S["fuera"] is None:
            mostrar_fuera()
        elif not quiere and S["fuera"] is not None:
            ocultar_fuera()
        if quiere or mirar_abierto():
            S["teclas"].encender()
        else:
            S["teclas"].apagar()

    def ocultar_fuera():
        if S["fuera"] is not None:
            S["fuera"].destroy()
            S["fuera"] = None

    class Acciones:        # lo que puede pedir el socket de control (desde otro hilo)
        menu = staticmethod(lambda n, teclado=False: GLib.idle_add(lambda: (abrir_menu(n, next((i for i in items() if i.get("menu") == n), None), teclado), False)[1]))
        cerrar = staticmethod(lambda: GLib.idle_add(lambda: (cerrar_menu(), False)[1]))
        dnd = staticmethod(lambda v: GLib.idle_add(lambda: (svc.set_dnd(v), False)[1]))
        avisos = svc

        @staticmethod
        def accion(id_, valor=None):
            """Orden del socket: `accion <id> [valor]` sobre el menú nuevo abierto. True si lo aceptó."""
            def f():
                n = S["nm"]
                z = n["menu"].zona(id_) if n else None
                if z is not None and n["datos"] is not None:
                    acc = {"id": id_, "tipo": z["tipo"]}
                    if valor is not None:
                        acc["valor"] = valor
                    aplicar_accion(acc)
                return False
            GLib.idle_add(f)
            return True
        @staticmethod
        def musica(cmd):
            """Orden del socket: `musica play|pause|next|prev|seek N|vol N` (cmd ya validado por ctl). El estado vuelve
            solo por el --follow de playerctl."""
            trabajo.submit(lambda: io_menus.run(cmd))
        recargar = staticmethod(lambda: GLib.idle_add(lambda: (arrancar_fuentes(), False)[1]))
        ojos_cerrar = staticmethod(lambda: GLib.idle_add(lambda: (cerrar_ojos(), False)[1]))
        escena = staticmethod(lambda n, seg: GLib.idle_add(lambda: (forzar_voz(n, seg), False)[1]))

    def activate(_app):
        win = Gtk.Window(application=app)
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_title("Lexa")
        S["win"] = win
        win.remove_css_class("background")
        win.add_css_class("lexa-barra")
        preparar_layer_shell(L, win)
        S["L"], S["win"] = L, win
        da = crear_area(Gtk, M.SUPERFICIE_W, M.SUPERFICIE_H, lambda: M.YB + max(pn.h.valor, pn.h.objetivo, 0.0) + M.Si(51))
        win.set_child(da)

        def contenido(cr, cx, pw, ph):
            prog = 10.0 if pn.reduce else time.monotonic() - S["t_abierto"] - 0.08     # el contenido entra 80 ms después de abrir (sin animación: ya entró)
            if pn.menu == "aviso" and S["escena"] is not None:
                S["escena"].dibujar(cr, cx, pw, ph, prog, S["uic"])
            elif pn.menu == "avisos" and S["menu_av"] is not None:
                S["menu_av"].dibujar(cr, cx, pw, ph, prog, S["uic"])
            elif voz_duena() and S["voz_esc"] is not None:
                S["voz_esc"].dibujar(cr, cx, pw, ph, prog, dict(S["uic"], t=S["t_dib"], ahora=time.time(),
                                                                 nivel_mic=(S["voz_est"] or {}).get("nivel_mic")))
            elif S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
                S["nm"]["menu"].dibujar(cr, cx, pw, ph, prog, S["uic"])

        def valor_pulso(ahora):
            """Escala actual del botón pulsado (0,97 al apretar, vuelve a 1 al soltar, salida ease-out). None si no hay."""
            p = S.get("pulso")
            if not p:
                return None
            u = min(1.0, (ahora - p["t0"]) / p["dur"])
            k = p["desde"] + (p["hacia"] - p["desde"]) * (1 - (1 - u) ** 3)
            if u >= 1.0 and p["hacia"] == 1.0:
                S["pulso"] = None
                return None
            return p["id"], round(k, 3), u < 1.0

        def mover_pulso(id_, hacia, dur):
            if pn.reduce:
                S["pulso"] = None
                return
            ahora = time.monotonic()
            act = valor_pulso(ahora)
            if id_ is None and (act is None or hacia != 1.0):      # apretar fuera de un botón no vuelve a achicar el anterior
                return
            S["pulso"] = {"id": id_ or act[0], "t0": ahora, "desde": act[1] if act else 1.0, "hacia": hacia, "dur": dur}

        def dibujar(_area, cr, _w, _h):
            ahora = time.monotonic()
            avanzar_borrados(ahora)
            t = T_PRUEBA if a.prueba else ahora - S["t0"]
            S["t_dib"] = t
            dt = 0.0 if S["t_prev"] is None else ahora - S["t_prev"]
            S["t_prev"] = ahora
            movio = pn.paso(dt)
            pw, ph, cx = pn.forma()
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            est.poner("panel", {"w": round(pw, 1), "h": round(ph, 1), "cx": round(cx, 1), "menu": pn.menu})
            e = est.copia()
            e.update(S["voz_est"])                      # Nudo, botón Charla, ticker fijo y nivel: cambian a cada rato
            if not os.environ.get("LEXA_NODIBUJA"):     # diagnóstico: la ventana viva no dibuja nada (mide GTK + animación)
                ui_b = S["ui"]
                pul = valor_pulso(ahora)
                if pul:
                    ui_b = dict(ui_b, escala=pul[:2])
                    if pul[2]:              # solo mientras se mueve: apretado y quieto (0,97) no pide cuadros
                        S["tick_hasta"] = max(S.get("tick_hasta", 0), ahora + 0.05)
                barra.dibujar(cr, e, t, ui_b, pw, ph, cx, animando=movio, contenido=contenido)
            S["ultimo_panel"] = (pw, ph, cx)
            actualizar_region(pw, ph, cx)

        if os.environ.get("LEXA_CPROFILE"):              # diagnóstico: perfil de Python de todo el proceso durante 25 s
            import cProfile, io, pstats
            _pr = cProfile.Profile()
            _pr.enable()

            def _volcar():
                _pr.disable()
                _pr.dump_stats(os.path.expanduser("~/.cache/lexa.prof"))
                b = io.StringIO()
                pstats.Stats(_pr, stream=b).sort_stats("tottime").print_stats(28)
                open(os.path.expanduser("~/.cache/lexa-cprofile.txt"), "w").write(b.getvalue())
                return False
            GLib.timeout_add_seconds(25, _volcar)
        if os.environ.get("LEXA_PERFIL"):                # diagnóstico: LEXA_PERFIL=1 -> ms por cuadro en ~/.cache/lexa-perfil.log
            _dib0, _acc = dibujar, {"n": 0, "t": 0.0, "mx": 0.0, "ult": time.monotonic()}

            _fase = {"m": {}, "acc": {}}

            def _marcar(n):
                ahora = time.perf_counter()
                m = _fase["m"]
                orden = ("update", "layout", "paint", "after-paint")
                if n == "update":
                    if "after-paint" in m:       # hueco entre el fin de un cuadro y el inicio del siguiente
                        _fase["acc"]["hueco"] = _fase["acc"].get("hueco", 0.0) + (ahora - m["after-paint"]) * 1000
                    m.clear()
                elif n in orden and orden[orden.index(n) - 1] in m:
                    k = orden[orden.index(n) - 1] + ">" + n
                    _fase["acc"][k] = _fase["acc"].get(k, 0.0) + (ahora - m[orden[orden.index(n) - 1]]) * 1000
                m[n] = ahora

            def dibujar(_area, cr, _w, _h):
                if "fc" not in _fase:
                    fc = _area.get_frame_clock()
                    if fc is not None:
                        _fase["fc"] = fc
                        for nombre in ("update", "layout", "paint", "after-paint"):
                            fc.connect(nombre, lambda _c, n=nombre: _marcar(n))
                t0 = time.perf_counter()
                _dib0(_area, cr, _w, _h)
                d = (time.perf_counter() - t0) * 1000
                _acc["n"] += 1
                _acc["t"] += d
                _acc["mx"] = max(_acc["mx"], d)
                if time.monotonic() - _acc["ult"] > 1.0 and _acc["n"] > 3:
                    with open(os.path.expanduser("~/.cache/lexa-perfil.log"), "a") as f:
                        f.write(f"{time.strftime('%T')} cuadros/s={_acc['n']} callback={_acc['t'] / _acc['n']:.1f}ms max={_acc['mx']:.1f}ms | fases/s(ms totales): " + " ".join(f"{k}={v:.0f}" for k, v in _fase["acc"].items()) + "\n")
                    _fase["acc"].clear()
                    _acc.update(n=0, t=0.0, mx=0.0, ult=time.monotonic())
        da.set_draw_func(dibujar)

        def actualizar_region(pw, ph, cx):
            # recalculada en cada cuadro cuyo contorno cambió
            rects = forma.region_entrada(pw, ph, cx)
            esc = (S["voz_dec"] or {}).get("escena")
            if esc in ("escuchando", "pensando", "hablando") and est.copia()["menu"] is None:
                rects = rects[:1]      # paneles que solo muestran: los clics pasan a la ventana de abajo
            if rects != S["rects"] and aplicar_region_entrada(win, cairo, rects):
                S["rects"] = rects
            if S["fuera"] is not None and rects != S.get("rects_fuera"):
                if aplicar_region_fuera(S["fuera"], cairo, rects):
                    S["rects_fuera"] = rects
                    S["fuera"].get_child().queue_draw()

        def pieza(x, y):
            if y >= M.YB:
                return None
            return dibujo.pieza_en(items(), x, y)

        # hover: fondo del botón bajo el puntero
        mov = Gtk.EventControllerMotion()

        def al_mover(_c, x, y):
            if S["arr"] is not None:
                arrastrar(x)
            if y >= M.YB:
                hover_panel(x, y)
            elif svc.puntero:
                svc.pausar(False)
            p = pieza(x, y)
            h = p["id"] if p and p["tipo"] == "btn" else None
            if h != S["ui"].get("hover"):
                S["ui"]["hover"] = h
                pedir_cuadro()

        def al_salir(_c):
            svc.pausar(False)
            if S["ui"].pop("hover", None) is not None:
                pedir_cuadro()
        mov.connect("motion", al_mover)
        mov.connect("leave", al_salir)
        da.add_controller(mov)

        # clic: presionado (rebote) y al soltar actúa
        clic = Gtk.GestureClick()
        clic.set_button(1)

        def al_presionar(_g, _n, x, y):
            if y >= M.YB and S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
                z = menus_base.zona_en(S["nm"]["menu"].zonas(pn.forma()[2], S["uic"].get("scroll", 0)), x, y)
                if z is not None and z["tipo"] == "desl":
                    S["arr"] = z["id"]
                    S["uic"]["foco"] = z["id"]
                    arrastrar(x, True)
                    return
            p = pieza(x, y)
            S["ui"]["presionado"] = p["id"] if p and p["tipo"] == "btn" else None
            mover_pulso(S["ui"]["presionado"], 0.97, 0.09)
            pedir_cuadro(0.2)

        def al_soltar(_g, _n, x, y):
            S["ui"].pop("presionado", None)
            mover_pulso(None, 1.0, 0.16)
            pedir_cuadro(0.25)
            if S["arr"] is not None:
                arrastrar(x, True)
                S["arr"] = None
                return
            if y >= M.YB:
                clic_panel(x, y)
                return
            if vozlexa.en_boton(x, y, (S["voz_dec"] or {}).get("charla", "off")):
                charla_clic("izq")
                return
            pm = pieza(x, y)
            if y < M.YB and M.FILA_X <= x < M.FILA_X + M.FILA_W and not (pm and pm.get("menu") == "musica"):      # clic en Lexa (el chip de música abre su menú) (Nudo, nombre o texto): abre o cierra "Tu día"
                if S["voz_esc"] is not None and voz_duena() and (S["voz_dec"] or {}).get("escena") != "cinta":
                    S["voz"].forzar("ninguna")
                else:
                    vozlexa.elegir_dia(None)
                    S["voz"].forzar("agenda", 600)
                    if pn.menu is not None and not voz_duena():
                        cerrar_menu()
                S["voz_clave"] = None                               # fuerza a sondear_voz a rearmar la escena ya
                pedir_cuadro(0.7)
                return
            p = pieza(x, y)
            if p is None:
                pedir_cuadro()
                return
            if p["tipo"] == "ws":
                ir_a_workspace(p["n"])
            elif est.copia()["menu"] == p["menu"]:
                cerrar_menu()
            else:
                abrir_menu(p["menu"], p, teclado=(p["menu"] == "buscar"))
            pedir_cuadro()
        def al_cancelar(_g, _seq):
            # el gesto se canceló (otro tomó el puntero): sin "released", el botón quedaba presionado y achicado
            if S["ui"].pop("presionado", None) is not None or S.get("pulso"):
                mover_pulso(None, 1.0, 0.16)
                pedir_cuadro(0.25)
            S["arr"] = None
        clic.connect("pressed", al_presionar)
        clic.connect("released", al_soltar)
        clic.connect("cancel", al_cancelar)
        da.add_controller(clic)
        clic_der = Gtk.GestureClick()          # botón derecho sobre Charla: pausar
        clic_der.set_button(3)
        clic_der.connect("released", lambda _g, _n, x, y: y < M.YB and vozlexa.en_boton(x, y, (S["voz_dec"] or {}).get("charla", "off")) and charla_clic("der"))
        da.add_controller(clic_der)

        # Esc cierra el menú
        tec = Gtk.EventControllerKey()
        TECLAS = {Gdk.KEY_Up: "arriba", Gdk.KEY_Down: "abajo", Gdk.KEY_Left: "izq", Gdk.KEY_Right: "der",
                  Gdk.KEY_Return: "enter", Gdk.KEY_KP_Enter: "enter", Gdk.KEY_space: "espacio", Gdk.KEY_BackSpace: "retroceso",
                  Gdk.KEY_Tab: "abajo", Gdk.KEY_ISO_Left_Tab: "arriba"}

        def al_tecla(_c, kv, _kc, estado_mod):
            if kv == Gdk.KEY_Escape:
                if mirar_abierto():
                    cerrar_ojos()
                elif est.copia()["menu"] is None:
                    svc.cerrar_visible()            # sin menú, Esc descarta el aviso del tope
                elif S["nm"] is not None and S["nm"]["datos"] and S["nm"]["datos"].get("confirma"):
                    aplicar_accion({"id": "cancelar", "tipo": "cancelar"})      # Apagar/Reiniciar: Esc primero cancela
                else:
                    cerrar_menu()
                return True
            if S["nm"] is None and voz_duena() and S["voz_esc"] is not None and kv in (Gdk.KEY_Right, Gdk.KEY_Left, Gdk.KEY_Tab):
                destinos = ((S["voz_dec"] or {}).get("datos") or {}).get("destinos")
                m = "musica" if kv == Gdk.KEY_Left else "correo"      # desde "Tu día": → Correo, ← Música
                if destinos is None or m in destinos:
                    abrir_menu(m, next((it for it in items() if it.get("menu") == m), None))
                return True
            if S["nm"] is None or pn.menu != S["nm"]["nombre"]:
                return False
            k = TECLAS.get(kv)
            if k is None and not (estado_mod & Gdk.ModifierType.CONTROL_MASK):
                u = Gdk.keyval_to_unicode(kv)
                k = chr(u) if u >= 32 else None
            if k is None:
                return False
            acc = S["nm"]["menu"].tecla(S["uic"], k)
            if acc is not None:
                aplicar_accion(acc)
            pedir_cuadro()
            return True
        tec.connect("key-pressed", al_tecla)

        # rueda: desplaza la lista del menú Avisos
        rue = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)

        def al_rueda(_c, _dx, dy):
            if S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
                S["uic"]["scroll"] = min(max(0, S["uic"].get("scroll", 0) + dy * M.Si(24)), S["nm"]["menu"].scroll_max)
                pedir_cuadro()
                return True
            if pn.menu == "avisos" and S["menu_av"] is not None:
                S["uic"]["scroll"] = min(max(0, S["uic"].get("scroll", 0) + dy * M.Si(24)), S["menu_av"].scroll_max)
                pedir_cuadro()
                return True
            return False
        rue.connect("scroll", al_rueda)
        da.add_controller(rue)
        win.add_controller(tec)

        # ---- cuadros: tick solo mientras algo se mueve; el resto del tiempo la ventana duerme
        def tick(_w, _clock):
            S["tick_hasta"] = S.get("tick_hasta", 0)
            da.queue_draw()
            if pn.quieto() and time.monotonic() > S["tick_hasta"]:
                S["tick"] = None
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        def pedir_cuadro(extra=0.0):
            if extra:
                S["tick_hasta"] = max(S.get("tick_hasta", 0), time.monotonic() + extra)
            if S["tick"] is None:
                S["tick"] = da.add_tick_callback(tick)
            da.queue_draw()
        S["pedir"] = pedir_cuadro

        def rotar():
            # el ticker rota cada 4.8 s: un ratito de cuadros para la animación de 280 ms.
            # Solo si hay algo que rotar (2+ elementos): con el ticker vacío redibujaba toda la barra para nada (~35 % de un núcleo).
            if len(est.copia().get("ticker") or []) > 1:
                pedir_cuadro(0.4)
            return GLib.SOURCE_CONTINUE

        win.present()
        sincronizar()
        if a.avisos:
            iniciar_demonio()
        sondear_voz()
        GLib.timeout_add(POLL_VOZ_MS, sondear_voz)      # la voz se lee también en --prueba (escena forzada con voz-barra-ctl)
        if not a.prueba:
            GLib.timeout_add(int(ROTA_CADA * 1000), rotar)
            arrancar_fuentes()
        if a.menu:
            GLib.idle_add(lambda: (abrir_menu(a.menu, next((i for i in items() if i.get("menu") == a.menu), None)), False)[1])
        servidor_ctl()

    def pedir_cuadro(extra=0.0):
        if "pedir" in S:
            S["pedir"](extra)

    # ---- fuentes de datos (eventos, sin consultas repetidas)
    S["fuentes"] = []

    def arrancar_fuentes():
        from .fuentes import audio, bateria, hypr, musica, ram, red, reloj
        for f in S["fuentes"]:
            if hasattr(f, "parar"):
                f.parar()
        S["fuentes"] = []
        reloj.Reloj(cambio, lambda ms, fn: GLib.timeout_add(ms, lambda: (fn(), False)[1])).iniciar()
        for f in (ram.Ram(cambio), hypr.Hypr(cambio)):
            f.start()
            S["fuentes"].append(f)
        for f in (audio.Audio(cambio), red.Red(cambio), bateria.Bateria(cambio), musica.Musica(cambio)):
            f.iniciar()
            S["fuentes"].append(f)

    def iniciar_demonio():
        """Reclama el nombre D-Bus de avisos. Solo con --avisos; por defecto el de prueba (org.lexa.Notifications)."""
        nombre = a.nombre_dbus if a.nombre_dbus != APP_ID else demonio.NOMBRE_PRUEBA
        try:
            S["demonio"] = demonio.Demonio(svc, nombre)
            S["demonio"].iniciar()
        except Exception as e:      # sin bus o sin Gio: la barra sigue, sin avisos
            print("voz-barra: no pude iniciar el demonio de avisos:", e, file=sys.stderr)

    def servidor_ctl():
        srv = ctl.Servidor(est, Acciones)
        try:
            srv.abrir()
            srv.start()
            S["ctl"] = srv
        except OSError as e:
            print("voz-barra: no pude abrir el socket de control:", e, file=sys.stderr)

    app.connect("activate", activate)
    app.connect("shutdown", lambda *_: (S.get("ctl") and S["ctl"].cerrar(), cortar_oido()))
    return app.run([sys.argv[0]])


def precargar_layer_shell():
    """gtk4-layer-shell debe cargarse antes que libwayland: se reinicia el lanzador con LD_PRELOAD (igual que voz-isla)."""
    if "libgtk4-layer-shell" in os.environ.get("LD_PRELOAD", "") or os.environ.get("VOZ_BARRA_PRECARGA") == "1":
        return
    lib = next((os.path.realpath(p) for p in (  # Arch / Fedora y openSUSE / Debian y Ubuntu
        "/usr/lib/libgtk4-layer-shell.so.0", "/usr/lib64/libgtk4-layer-shell.so.0",
        f"/usr/lib/{os.uname().machine}-linux-gnu/libgtk4-layer-shell.so.0") if os.path.isfile(p)), "")
    if not os.path.isfile(lib):
        return
    env = dict(os.environ, VOZ_BARRA_PRECARGA="1", LD_PRELOAD=" ".join(x for x in (lib, os.environ.get("LD_PRELOAD", "")) if x))
    try:
        os.execve(sys.executable, [sys.executable, *sys.argv], env)
    except OSError:
        pass


_OIDO = {"p": None, "quiere": False, "vigila": False}


def _lanzar_oido(ruta):
    import subprocess
    env = {k: v for k, v in os.environ.items() if k != "LD_PRELOAD"}
    env["VOZ_ESFERA_PID"] = str(os.getpid())
    try:
        _OIDO["p"] = subprocess.Popen([ruta], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, env=env)
    except OSError:
        pass


def encender_oido():
    """Prende el oído de "Lexa, <orden>" (voz-escucha) a mano; se reabre solo si se cae, hasta que lo apagues."""
    from gi.repository import GLib
    ruta = os.path.join(BIN, "voz-escucha")
    if not os.path.isfile(ruta):
        return
    _OIDO["quiere"] = True
    p = _OIDO["p"]
    if p is None or p.poll() is not None:
        _lanzar_oido(ruta)
    if not _OIDO["vigila"]:
        _OIDO["vigila"] = True

        def vigilar():
            if not _OIDO["quiere"]:
                _OIDO["vigila"] = False
                return False
            q = _OIDO["p"]
            if q is None or q.poll() is not None:
                _lanzar_oido(ruta)
            return True
        GLib.timeout_add_seconds(15, vigilar)


def apagar_oido():
    """Apaga el oído: voz-escucha se corta y no se vuelve a abrir solo."""
    _OIDO["quiere"] = False
    cortar_oido()


def cortar_oido():
    p = _OIDO["p"]
    if p is not None and p.poll() is None:
        try:
            p.terminate()
        except OSError:
            pass


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    a = parsear_cli(argv)
    falta = texto.faltan_fuentes()
    if falta:
        print("voz-barra: aviso: faltan las fuentes " + ", ".join(falta) + " (uso sans/monospace; no instalo nada)", file=sys.stderr)
    if a.png:
        return renderizar_png(a)
    precargar_layer_shell()
    try:
        return mostrar(a)
    except RuntimeError as e:
        print("voz-barra:", e, file=sys.stderr)
        return 1
