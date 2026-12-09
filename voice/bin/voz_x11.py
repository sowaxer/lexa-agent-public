"""Ventanas flotantes de Lexa en X11 (Cinnamon, XFCE, MATE, Budgie...), donde no hay layer-shell.

GTK4 no deja mover ventanas en X11 ni elegir su tipo: lo hacemos con libX11 por ctypes (viene con cualquier sesión
X11, sin dependencias nuevas). La ventana queda como DOCK (arriba de todo, sin foco, fuera de la barra de tareas y
del Alt+Tab) y la movemos al centro arriba del monitor principal. En Wayland no hace nada.
"""
import ctypes
import ctypes.util

_LIB = None


def posicion_centrada(mon_x, mon_y, mon_w, ancho):
    """x, y para dejar una ventana de `ancho` centrada arriba del monitor."""
    return int(mon_x + (mon_w - ancho) // 2), int(mon_y)


def _lib():
    global _LIB
    if _LIB is None:
        nombre = ctypes.util.find_library("X11") or "libX11.so.6"
        lib = ctypes.CDLL(nombre)
        lib.XOpenDisplay.restype = ctypes.c_void_p
        lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        lib.XInternAtom.restype = ctypes.c_ulong
        lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        lib.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        lib.XMoveWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
        lib.XFlush.argtypes = [ctypes.c_void_p]
        lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
        lib.XDefaultRootWindow.restype = ctypes.c_ulong
        lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        lib.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
        _LIB = lib
    return _LIB


def xid_de(win):
    """XID de la ventana GTK4 si estamos en X11; None en Wayland o si GdkX11 no está."""
    try:
        import gi
        gi.require_version("GdkX11", "4.0")
        from gi.repository import GdkX11
    except (ImportError, ValueError):
        return None
    surf = win.get_surface()
    if surf is None or not isinstance(surf, GdkX11.X11Surface):
        return None
    return surf.get_xid()


_MANEJADOR_ERROR = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_ignorar_error = _MANEJADOR_ERROR(lambda _dpy, _ev: 0)   # referencia viva: si el GC lo recoge, Xlib llama a memoria libre


def _con_display(fn):
    lib = _lib()
    dpy = lib.XOpenDisplay(None)
    if not dpy:
        return False
    lib.XSetErrorHandler.restype = ctypes.c_void_p
    lib.XSetErrorHandler.argtypes = [ctypes.c_void_p]
    # Un BadWindow (la ventana ya se cerró) con el manejador por defecto de Xlib mata el proceso: se ignora, y se
    # restaura el anterior (el de GDK) al terminar para no pisarle sus trampas de error.
    previo = lib.XSetErrorHandler(ctypes.cast(_ignorar_error, ctypes.c_void_p))
    try:
        fn(lib, dpy)
        lib.XFlush(dpy)
        lib.XSync(dpy, 0)
    finally:
        lib.XSetErrorHandler(previo)
        lib.XCloseDisplay(dpy)
    return True


def marcar_flotante(win):
    """Llamar en 'realize' (antes de mapear): tipo DOCK + fuera de la barra de tareas y del paginador."""
    xid = xid_de(win)
    if xid is None:
        return False
    surf = win.get_surface()
    for hint in ("set_skip_taskbar_hint", "set_skip_pager_hint"):
        try:
            getattr(surf, hint)(True)   # GTK los mantiene en _NET_WM_STATE al mapear
        except (AttributeError, TypeError):
            pass

    def poner(lib, dpy):
        tipo = lib.XInternAtom(dpy, b"_NET_WM_WINDOW_TYPE", 0)
        dock = (ctypes.c_ulong * 1)(lib.XInternAtom(dpy, b"_NET_WM_WINDOW_TYPE_DOCK", 0))
        lib.XChangeProperty(dpy, xid, tipo, 4, 32, 0, dock, 1)   # 4 = XA_ATOM, 0 = PropModeReplace
    try:
        return _con_display(poner)
    except OSError:
        return False


class _ClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5), ("_relleno", ctypes.c_long * 8)]


def poner_arriba(win):
    """_NET_WM_STATE_ABOVE por mensaje al gestor (XFCE, MATE: un DOCK solo no queda encima de una maximizada)."""
    xid = xid_de(win)
    if xid is None:
        return False

    def mandar(lib, dpy):
        ev = _ClientMessage()
        ev.type = 33                       # ClientMessage
        ev.send_event = 1
        ev.window = xid
        ev.message_type = lib.XInternAtom(dpy, b"_NET_WM_STATE", 0)
        ev.format = 32
        ev.data[0] = 1                     # _NET_WM_STATE_ADD
        ev.data[1] = lib.XInternAtom(dpy, b"_NET_WM_STATE_ABOVE", 0)
        ev.data[3] = 1                     # pedido de una aplicación común
        lib.XSendEvent(dpy, lib.XDefaultRootWindow(dpy), 0, (1 << 20) | (1 << 19), ctypes.byref(ev))
    try:
        return _con_display(mandar)
    except OSError:
        return False


class _AtributosVentana(ctypes.Structure):   # XSetWindowAttributes
    _fields_ = [("background_pixmap", ctypes.c_ulong), ("background_pixel", ctypes.c_ulong),
                ("border_pixmap", ctypes.c_ulong), ("border_pixel", ctypes.c_ulong),
                ("bit_gravity", ctypes.c_int), ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int),
                ("backing_planes", ctypes.c_ulong), ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int),
                ("event_mask", ctypes.c_long), ("do_not_propagate_mask", ctypes.c_long),
                ("override_redirect", ctypes.c_int), ("colormap", ctypes.c_ulong), ("cursor", ctypes.c_ulong)]


def sin_gestor(win):
    """Llamar en 'realize': override-redirect, la ventana queda fuera del gestor de ventanas. Para XWayland en
    compositores sin layer-shell (COSMIC de Pop!_OS 24.04): ahí el gestor ignora DOCK y la posición pedida, pero una
    ventana sin gestor va exactamente donde se la pone y por encima de las demás."""
    xid = xid_de(win)
    if xid is None:
        return False

    def poner(lib, dpy):
        lib.XChangeWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
        atr = _AtributosVentana()
        atr.override_redirect = 1
        lib.XChangeWindowAttributes(dpy, xid, 1 << 9, ctypes.byref(atr))   # 1<<9 = CWOverrideRedirect
    try:
        return _con_display(poner)
    except OSError:
        return False


def mover(win, x, y):
    xid = xid_de(win)
    if xid is None:
        return False
    try:
        return _con_display(lambda lib, dpy: lib.XMoveWindow(dpy, xid, int(x), int(y)))
    except OSError:
        return False


def strut_arriba(x, reserva):
    """_NET_WM_STRUT_PARTIAL para reservar la franja de arriba: reserva = (x0, x1, alto) relativos a la ventana."""
    x0, x1, alto = reserva
    return [0, 0, int(alto), 0, 0, 0, 0, 0, int(x + x0), int(x + x1) - 1, 0, 0]


def reservar(win, valores):
    """Como un panel: las ventanas (y las maximizadas) se acomodan debajo de la franja en vez de quedar tapadas."""
    xid = xid_de(win)
    if xid is None:
        return False

    def poner(lib, dpy):
        card = 6   # XA_CARDINAL
        parcial = (ctypes.c_ulong * 12)(*valores)
        lib.XChangeProperty(dpy, xid, lib.XInternAtom(dpy, b"_NET_WM_STRUT_PARTIAL", 0), card, 32, 0, parcial, 12)
        simple = (ctypes.c_ulong * 4)(*valores[:4])
        lib.XChangeProperty(dpy, xid, lib.XInternAtom(dpy, b"_NET_WM_STRUT", 0), card, 32, 0, simple, 4)
    try:
        return _con_display(poner)
    except OSError:
        return False


# Alto del panel de COSMIC por tamaño (XS medido en Pop!_OS 24.04: 32 px; el resto, a razón de 8 px por talle).
_COSMIC_PANEL_ALTO = {"XS": 32, "S": 40, "M": 48, "L": 56, "XL": 64}


def alto_panel_cosmic(env, inicio=None):
    """Alto del panel de arriba de COSMIC (0 si no es COSMIC o el panel va en otro borde): por XWayland no hay
    _NET_WORKAREA, así que se lee de su configuración (la tuya o la del sistema)."""
    import os
    if "cosmic" not in (env.get("XDG_CURRENT_DESKTOP") or "").lower():
        return 0
    inicio = inicio or os.path.expanduser("~")
    bases = [os.path.join(env.get("XDG_CONFIG_HOME") or os.path.join(inicio, ".config"), "cosmic"),
             "/usr/share/cosmic"]

    def leer(nombre):
        for b in bases:
            try:
                with open(os.path.join(b, "com.system76.CosmicPanel.Panel", "v1", nombre), encoding="utf-8") as f:
                    return f.read().strip()
            except OSError:
                continue
        return ""
    if leer("anchor") not in ("", "Top"):
        return 0
    talle = leer("size") or "XS"
    if talle in _COSMIC_PANEL_ALTO:
        return _COSMIC_PANEL_ALTO[talle]
    numeros = "".join(c for c in talle if c.isdigit())
    return int(numeros) if numeros else 32


def tope_area_trabajo():
    """y de arriba del área de trabajo (_NET_WORKAREA del escritorio 0): el alto del panel de arriba que el gestor
    ya reservó (GNOME: su barra superior). 0 si no se puede leer."""
    lib = _lib()
    lib.XGetWindowProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
                                       ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                                       ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
                                       ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]
    lib.XFree.argtypes = [ctypes.c_void_p]
    res = [0]

    def leer(lib, dpy):
        tipo, fmt, n, resto, datos = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
        prop = lib.XInternAtom(dpy, b"_NET_WORKAREA", 0)
        if lib.XGetWindowProperty(dpy, lib.XDefaultRootWindow(dpy), prop, 0, 4, 0, 6, ctypes.byref(tipo),
                                  ctypes.byref(fmt), ctypes.byref(n), ctypes.byref(resto), ctypes.byref(datos)) != 0:
            return
        if datos.value:
            if fmt.value == 32 and n.value >= 2:
                res[0] = int(ctypes.cast(datos, ctypes.POINTER(ctypes.c_ulong))[1])
            lib.XFree(datos)
    try:
        _con_display(leer)
    except OSError:
        return 0
    return res[0] if 0 <= res[0] < 400 else 0


def centrar_arriba(win, Gdk, ancho, reserva=None, abajo_de=0):
    """Mueve la ventana al centro arriba del monitor donde está (o el primero). reserva: ver strut_arriba.
    abajo_de: px a dejar libres arriba (un panel que no se puede averiguar por X11)."""
    if xid_de(win) is None:
        return False
    disp = win.get_display()
    mon = disp.get_monitor_at_surface(win.get_surface()) if win.get_surface() is not None else None
    if mon is None:
        mons = disp.get_monitors()
        mon = mons.get_item(0) if mons.get_n_items() else None
    if mon is None:
        return False
    g = mon.get_geometry()
    x, y = posicion_centrada(g.x, g.y, g.width, ancho)
    y += int(abajo_de)
    if reserva:
        reservar(win, strut_arriba(x, (reserva[0], reserva[1], g.y + int(abajo_de) + reserva[2])))
    return mover(win, x, y)


def preparar(win, Gdk, GLib, ancho, reserva=None, xwayland=False, bajo_panel=False):
    """Engancha todo a la ventana: tipo flotante al realizarse y centrado al mapearse (y un par de reintentos,
    porque algunos gestores de ventanas la reubican justo después de mapear). xwayland: ver sin_gestor.
    bajo_panel (GNOME por XWayland): va justo debajo de la barra de arriba del escritorio, que la taparía."""
    import os
    win.connect("realize", lambda w: sin_gestor(w) if xwayland else marcar_flotante(w))
    abajo_de = [alto_panel_cosmic(os.environ) if xwayland else 0]
    if xwayland:
        reserva = None   # sin gestor de ventanas nadie respeta la franja reservada

    def al_mapear(w):
        if bajo_panel:   # se lee antes de reservar la franja propia, que agranda el área tomada
            abajo_de[0] = tope_area_trabajo()
        for ms in (0, 150, 600, 1500):
            GLib.timeout_add(ms, lambda: (centrar_arriba(w, Gdk, ancho, reserva, abajo_de[0]), poner_arriba(w),
                                          False)[2])
    win.connect("map", al_mapear)
