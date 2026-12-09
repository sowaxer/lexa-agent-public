"""Demonio org.freedesktop.Notifications sobre Gio/D-Bus (sin GTK). Solo traduce entre D-Bus y avisos.logica.Gestor.
Reclama el nombre ÚNICAMENTE si se lo pide (voz-barra --avisos): por defecto Lexa no toca el bus de avisos, así no
pelea con Noctalia hasta la tanda 6. El nombre de prueba es org.lexa.Notifications.

También corre solo y sin ventana (para probar con un bus privado):
    python3 -m barra.avisos.demonio --nombre org.lexa.Notifications"""
import argparse
import sys

NOMBRE_PRUEBA = "org.lexa.Notifications"
NOMBRE_REAL = "org.freedesktop.Notifications"
RUTA = "/org/freedesktop/Notifications"
INTERFAZ = "org.freedesktop.Notifications"
CAPACIDADES = ["body", "actions", "persistence", "icon-static"]
INFO_SERVIDOR = ("Lexa", "lexa", "0.4", "1.2")

XML = """<node>
  <interface name="org.freedesktop.Notifications">
    <method name="GetCapabilities"><arg type="as" name="capabilities" direction="out"/></method>
    <method name="Notify">
      <arg type="s" name="app_name" direction="in"/>
      <arg type="u" name="replaces_id" direction="in"/>
      <arg type="s" name="app_icon" direction="in"/>
      <arg type="s" name="summary" direction="in"/>
      <arg type="s" name="body" direction="in"/>
      <arg type="as" name="actions" direction="in"/>
      <arg type="a{sv}" name="hints" direction="in"/>
      <arg type="i" name="expire_timeout" direction="in"/>
      <arg type="u" name="id" direction="out"/>
    </method>
    <method name="CloseNotification"><arg type="u" name="id" direction="in"/></method>
    <method name="GetServerInformation">
      <arg type="s" name="name" direction="out"/><arg type="s" name="vendor" direction="out"/>
      <arg type="s" name="version" direction="out"/><arg type="s" name="spec_version" direction="out"/>
    </method>
    <signal name="NotificationClosed"><arg type="u" name="id"/><arg type="u" name="reason"/></signal>
    <signal name="ActionInvoked"><arg type="u" name="id"/><arg type="s" name="action_key"/></signal>
  </interface>
</node>"""


def parsear_notify(valores):
    """Tupla ya desempaquetada de Notify -> argumentos de Gestor.notificar. Hints: solo escalares simples
    (se descartan imágenes y datos binarios: nunca van al historial)."""
    app, replaces, icono, resumen, cuerpo, acciones, hints, expire = valores
    simples = {k: v for k, v in dict(hints).items() if isinstance(v, (int, float, str, bool)) and not isinstance(v, bytes)}
    return dict(app=app, replaces_id=replaces, icono=icono, titulo=resumen, cuerpo=cuerpo,
                acciones=list(acciones), hints=simples, expire=expire)


def cargar_gio():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    return Gio, GLib


class Demonio:
    """Une un Gestor con el bus de sesión. iniciar() devuelve de inmediato; el bucle principal es de quien llame."""

    def __init__(self, gestor, nombre=NOMBRE_PRUEBA, reemplazar=True):
        self.g, self.nombre, self.reemplazar = gestor, nombre, reemplazar
        self.Gio, self.GLib = cargar_gio()
        self.con = None
        self.dueno = 0
        self.tiene_nombre = False
        self.error = None
        # el gestor avisa desde cualquier hilo: las señales D-Bus siempre salen por el bucle principal
        gestor.emitir_cerrado = lambda i, m: self.GLib.idle_add(self._senal, "NotificationClosed", "(uu)", (i, m))
        gestor.emitir_accion = lambda i, k: self.GLib.idle_add(self._senal, "ActionInvoked", "(us)", (i, k))

    def iniciar(self):
        Gio, GLib = self.Gio, self.GLib
        info = Gio.DBusNodeInfo.new_for_xml(XML)
        self._iface = info.interfaces[0]
        flags = Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT | (Gio.BusNameOwnerFlags.REPLACE if self.reemplazar else 0)
        self.dueno = Gio.bus_own_name(Gio.BusType.SESSION, self.nombre, flags, self._al_conectar,
                                      self._al_tener_nombre, self._al_perder_nombre)
        return self.dueno

    def parar(self):
        if self.dueno:
            self.Gio.bus_unown_name(self.dueno)
            self.dueno = 0

    # ---- callbacks de Gio
    def _al_conectar(self, con, nombre):
        self.con = con
        con.register_object(RUTA, self._iface, self._llamada, None, None)

    def _al_tener_nombre(self, con, nombre):
        self.tiene_nombre = True

    def _al_perder_nombre(self, con, nombre):
        self.tiene_nombre = False
        self.error = f"no pude reclamar {nombre} (otro demonio lo tiene)"
        print("voz-barra:", self.error, file=sys.stderr)

    def _senal(self, nombre, firma, valores):
        if self.con is not None:
            try:
                self.con.emit_signal(None, RUTA, INTERFAZ, nombre, self.GLib.Variant(firma, valores))
            except Exception as e:   # un cliente caído no debe tumbar el demonio
                print("voz-barra: señal", nombre, "falló:", e, file=sys.stderr)
        return False

    def _llamada(self, con, remitente, ruta, interfaz, metodo, params, inv):
        V = self.GLib.Variant
        try:
            if metodo == "GetCapabilities":
                inv.return_value(V("(as)", (CAPACIDADES,)))
            elif metodo == "GetServerInformation":
                inv.return_value(V("(ssss)", INFO_SERVIDOR))
            elif metodo == "Notify":
                args = parsear_notify(params.unpack())
                if str(args.get("app") or "").strip().lower() == "lexa":      # Lexa no usa tarjetas: habla en el panel Charla
                    inv.return_value(V("(u)", (0,)))
                else:
                    inv.return_value(V("(u)", (self.g.notificar(**args),)))
            elif metodo == "CloseNotification":
                self.g.cerrar(params.unpack()[0], 3)      # motivo 3: lo cerró CloseNotification
                inv.return_value(None)
            else:
                inv.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", "método desconocido: " + metodo)
        except Exception as e:
            inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(e))


def principal(argv=None):
    """Demonio solo (sin ventana): útil con `dbus-run-session` para probar el protocolo."""
    from .historial import Historial
    from .logica import Gestor
    p = argparse.ArgumentParser(prog="demonio", description="Demonio de avisos de Lexa sin ventana (pruebas).")
    p.add_argument("--nombre", default=NOMBRE_PRUEBA)
    p.add_argument("--historial", help="ruta del avisos.jsonl")
    a = p.parse_args(argv)
    _, GLib = cargar_gio()
    g = Gestor(Historial(a.historial))
    d = Demonio(g, a.nombre)
    d.iniciar()
    # sin ventana no hay quien dibuje: los avisos vencen con un reloj de 100 ms
    GLib.timeout_add(100, lambda: (g.tick(0.1), True)[1])
    GLib.MainLoop().run()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
