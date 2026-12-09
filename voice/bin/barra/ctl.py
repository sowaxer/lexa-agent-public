"""Socket UNIX de control: $XDG_RUNTIME_DIR/voz/barra.sock, una orden por línea, una respuesta por línea.
Órdenes: estado (JSON) | menu <nombre> | cerrar | dnd on|off|toggle | recargar |
historial [N|borrar [id]|leidos] | cerrar-aviso [id|todos] | accion <id> [valor] | escena <nombre> [seg] |
musica play|pause|next|prev|seek <seg>|vol <0-100> | ojos ping|cerrar. Lógica pura + hilo servidor (sin GTK)."""
import json
import os
import socket
import threading

from . import medidas as M


def ruta_socket(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(base, "voz", "barra.sock")


ORDENES = ("estado", "menu", "cerrar", "dnd", "recargar", "historial", "cerrar-aviso", "accion", "escena", "musica", "ojos")


def procesar(linea, estado, acciones):
    """Ejecuta una orden. estado: barra.estado.Estado; acciones: objeto con menu(n), cerrar(), dnd(bool),
    recargar(). Devuelve la respuesta (una línea, sin salto)."""
    p = (linea or "").strip().split()
    if not p:
        return "error: orden vacía"
    o, args = p[0].lower(), p[1:]
    if o == "estado":
        return json.dumps(estado.copia(), ensure_ascii=False, separators=(",", ":"))
    if o == "menu":
        if not 1 <= len(args) <= 2 or args[0] not in M.MENUS or (len(args) == 2 and args[1] != "teclado"):
            return "error: menu <" + "|".join(sorted(M.MENUS)) + "> [teclado]"
        if len(args) == 2:
            acciones.menu(args[0], True)
        else:
            acciones.menu(args[0])
        return "ok"
    if o == "cerrar":
        acciones.cerrar()
        return "ok"
    if o == "dnd":
        if len(args) != 1 or args[0] not in ("on", "off", "toggle"):
            return "error: dnd on|off|toggle"
        acciones.dnd((not estado.copia().get("dnd")) if args[0] == "toggle" else args[0] == "on")
        return "ok"
    if o in ("historial", "cerrar-aviso"):
        g = getattr(acciones, "avisos", None)
        if g is None:
            return "error: los avisos no están disponibles"
        from .avisos import logica
        return logica.comando(g, [o] + args)
    if o == "accion":
        if not args or len(args) > 2:
            return "error: accion <id> [valor]   (ej.: accion vol 40, accion mute, accion apagar)"
        if estado.copia().get("menu") is None:
            return "error: no hay un menú abierto"
        valor = None
        if len(args) == 2:
            try:
                valor = int(args[1])
            except ValueError:
                return "error: el valor debe ser un entero"
        if not getattr(acciones, "accion", None) or not acciones.accion(args[0], valor):
            return "error: acción no disponible"
        return "ok"
    if o == "escena":
        from .vozlexa import ESCENAS_CTL, SEG_FORZADA
        if not args or len(args) > 2 or args[0] not in ESCENAS_CTL:
            return "error: escena <" + "|".join(ESCENAS_CTL) + "> [seg]"
        seg = SEG_FORZADA
        if len(args) == 2:
            try:
                seg = float(args[1])
            except ValueError:
                return "error: los segundos deben ser un número"
            if not 0.5 <= seg <= 600:
                return "error: segundos entre 0.5 y 600"
        if not getattr(acciones, "escena", None):
            return "error: la voz no está disponible"
        acciones.escena(args[0], seg)
        return "ok"
    if o == "musica":
        from .fuentes import musica as FM
        n = None
        if len(args) == 2:
            try:
                n = float(args[1]) if args[0] == "seek" else int(args[1])
            except ValueError:
                return "error: el valor debe ser un número"
        if not args or len(args) > 2:
            return "error: musica <" + "|".join(FM.SUBCOMANDOS) + ">   (seek <segundos>, vol <0-100>)"
        try:
            cmd = FM.comando(args[0], n)
        except ValueError as e:
            return "error: " + str(e)
        if not getattr(acciones, "musica", None):
            return "error: la música no está disponible"
        acciones.musica(cmd)
        return "ok"
    if o == "ojos":     # ojos ping: voz-ojos pregunta si esta barra sabe dibujar su panel | ojos cerrar
        if args == ["ping"]:
            return "ok"
        if args == ["cerrar"] and getattr(acciones, "ojos_cerrar", None):
            acciones.ojos_cerrar()
            return "ok"
        return "error: ojos ping|cerrar"
    if o == "recargar":
        acciones.recargar()
        return "ok"
    return "error: orden desconocida (" + " | ".join(ORDENES) + ")"


class Servidor(threading.Thread):
    def __init__(self, estado, acciones, ruta=None):
        super().__init__(daemon=True, name="ctl")
        self.estado, self.acciones, self.ruta = estado, acciones, ruta or ruta_socket()
        self.sock = None

    def abrir(self):
        os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
        try:
            os.unlink(self.ruta)
        except FileNotFoundError:
            pass
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(self.ruta)
        os.chmod(self.ruta, 0o600)
        self.sock.listen(4)

    def run(self):
        while True:
            try:
                con, _ = self.sock.accept()
            except OSError:
                return
            with con:
                con.settimeout(2)
                try:
                    datos = b""
                    while not datos.endswith(b"\n") and len(datos) < 4096:
                        d = con.recv(1024)
                        if not d:
                            break
                        datos += d
                    r = procesar(datos.decode("utf-8", "replace"), self.estado, self.acciones)
                    con.sendall(r.encode("utf-8") + b"\n")
                except (OSError, socket.timeout):
                    pass
                except Exception as e:      # una orden rota no mata el hilo del servidor
                    try:
                        from .fuentes import registrar_lanza
                        registrar_lanza(["ctl-error", type(e).__name__, repr(e)[:120]])
                    except Exception:
                        pass

    def cerrar(self):
        try:
            self.sock.close()
            os.unlink(self.ruta)
        except (OSError, AttributeError):
            pass


def enviar(linea, ruta=None, timeout=2.0):
    """Cliente: manda una orden y devuelve la respuesta. ConnectionError si la barra no está corriendo."""
    ruta = ruta or ruta_socket()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(ruta)
        s.sendall(linea.strip().encode("utf-8") + b"\n")
        datos = b""
        while not datos.endswith(b"\n"):
            d = s.recv(65536)
            if not d:
                break
            datos += d
        return datos.decode("utf-8", "replace").rstrip("\n")
    except (FileNotFoundError, ConnectionRefusedError) as e:
        raise ConnectionError("la barra no está corriendo (voz-barra)") from e
    finally:
        s.close()
