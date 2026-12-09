"""Workspaces desde el socket2 de Hyprland (eventos). `hyprctl` solo una vez al arrancar (workspaces + clients).
Eventos: workspacev2, createworkspacev2, destroyworkspacev2, focusedmonv2/focusedmon, openwindow, closewindow,
movewindowv2. La lógica (EstadoWS) es pura y se prueba con líneas de ejemplo."""
import json
import os
import socket
import threading
import time

from . import correr, esperas, registrar_lanza


def parsear_evento(linea):
    """'workspacev2>>2,2' -> ('workspacev2', ['2', '2']). Los argumentos se parten en comas (el último puede
    llevar comas: título de ventana)."""
    nombre, _, resto = (linea or "").partition(">>")
    return nombre, resto.split(",") if resto else []


def _entero(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


class EstadoWS:
    """Workspaces normales (id > 0): cuántos mostrar, cuál está activo y cuáles tienen ventanas."""

    def __init__(self, minimo=5):
        self.minimo = minimo
        self.activo = 1
        self.existentes = set()
        self.ventanas = {}      # dirección -> id de workspace
        self.nombre_a_id = {}   # nombre -> id (por si el nombre no es el número)

    def cargar(self, workspaces, activo=None, clientes=()):
        """workspaces: lista de `hyprctl workspaces -j`; clientes: lista de `hyprctl clients -j`."""
        for w in workspaces or []:
            i = _entero(w.get("id"))
            if i and i > 0:
                self.existentes.add(i)
                self.nombre_a_id[str(w.get("name"))] = i
        if activo:
            self.activo = _entero(activo) or self.activo
        for c in clientes or []:
            i = _entero((c.get("workspace") or {}).get("id"))
            if i and i > 0 and c.get("address"):
                self.ventanas[c["address"].replace("0x", "")] = i

    def aplicar(self, nombre, a):
        """Aplica un evento. Devuelve True si cambió algo visible."""
        antes = self.estado()
        if nombre == "workspacev2" and a:
            i = _entero(a[0])
            if i and i > 0:
                self.activo = i
                self.existentes.add(i)
        elif nombre == "focusedmonv2" and len(a) >= 2:
            i = _entero(a[1])
            if i and i > 0:
                self.activo = i
        elif nombre == "focusedmon" and len(a) >= 2:
            i = self.nombre_a_id.get(a[1]) or _entero(a[1])
            if i and i > 0:
                self.activo = i
        elif nombre == "createworkspacev2" and len(a) >= 2:
            i = _entero(a[0])
            if i and i > 0:
                self.existentes.add(i)
                self.nombre_a_id[a[1]] = i
        elif nombre == "destroyworkspacev2" and a:
            i = _entero(a[0])
            self.existentes.discard(i)
            for d in [d for d, w in self.ventanas.items() if w == i]:
                del self.ventanas[d]
        elif nombre == "openwindow" and len(a) >= 2:
            i = self.nombre_a_id.get(a[1]) or _entero(a[1])
            if i and i > 0:
                self.ventanas[a[0]] = i
        elif nombre == "closewindow" and a:
            self.ventanas.pop(a[0], None)
        elif nombre == "movewindowv2" and len(a) >= 2:
            i = _entero(a[1])
            if i and i > 0:
                self.ventanas[a[0]] = i
            else:
                self.ventanas.pop(a[0], None)   # a un especial: ya no cuenta
        return self.estado() != antes

    def estado(self):
        n = max([self.minimo, self.activo] + list(self.existentes))
        return {"n": n, "activo": self.activo, "ocupados": sorted(set(self.ventanas.values()))}


def ruta_socket2(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    firma = env.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    return os.path.join(base, "hypr", firma, ".socket2.sock") if firma else None


class Hypr(threading.Thread):
    """Lee el socket2 en un hilo; relanza la conexión con espera creciente si se corta."""

    def __init__(self, emitir, env=None):
        super().__init__(daemon=True, name="hypr")
        self.emitir, self.env, self.ws, self._p = emitir, env, EstadoWS(), threading.Event()

    def _inicial(self):
        try:
            w = json.loads(correr(["hyprctl", "workspaces", "-j"]) or "[]")
            a = json.loads(correr(["hyprctl", "activeworkspace", "-j"]) or "{}")
            c = json.loads(correr(["hyprctl", "clients", "-j"]) or "[]")
        except ValueError:
            return
        self.ws = EstadoWS()
        self.ws.cargar(w, a.get("id"), c)
        self.emitir("ws", self.ws.estado())

    def run(self):
        ruta = ruta_socket2(self.env)
        if not ruta:
            return
        espera = esperas()
        while not self._p.is_set():
            try:
                registrar_lanza(f"socket {ruta}")
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(ruta)
                self._inicial()   # tras conectar: no se pierde ningún evento entre la lectura y la escucha
                t0 = time.monotonic()
                buf = b""
                while not self._p.is_set():
                    d = s.recv(4096)
                    if not d:
                        break
                    buf += d
                    *lineas, buf = buf.split(b"\n")
                    cambio = False
                    for l in lineas:
                        n, a = parsear_evento(l.decode("utf-8", "replace"))
                        cambio = self.ws.aplicar(n, a) or cambio
                    if cambio:
                        self.emitir("ws", self.ws.estado())
                if time.monotonic() - t0 > 10:
                    espera = esperas()
            except OSError:
                pass
            self._p.wait(next(espera))

    def parar(self):
        self._p.set()
