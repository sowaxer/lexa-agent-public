"""Efectos de los menús: todo lo que toca el sistema pasa por un objeto IO (en pruebas se reemplaza por uno falso que
solo anota). Cada subproceso se anota en barra.log ('lanza ...'). Sin GTK."""
import subprocess

from ..fuentes import menus as D, registrar_lanza


class IO:
    def __init__(self, dnd=None):
        self._dnd = dnd             # callable(bool) que cambia No molestar (lo da la app)

    def run(self, cmd, timeout=4):
        """Orden corta y síncrona (wpctl, brightnessctl, nmcli...). Devuelve True si salió bien."""
        registrar_lanza(cmd)
        try:
            return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def lanzar(self, cmd):
        """Proceso suelto y desacoplado (walker, hyprlock, apagar...)."""
        registrar_lanza(cmd)
        try:
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return True
        except OSError:
            return False

    def abrir(self, url):
        """Entrar a una reunión / abrir un enlace: `abrir-aqui url <link>` si existe; si no, xdg-open."""
        p = D.script("abrir-aqui")
        return self.lanzar([p, "url", url] if p else ["xdg-open", url])

    def dnd(self, v):
        if self._dnd:
            self._dnd(bool(v))

    def script(self, nombre):
        return D.script(nombre)

    def cargar_mes(self, anio, mes):
        return D.cargar_mes(anio, mes)

    def cargar_correo(self):
        """Actualizar a pedido (botón): ignora la caché."""
        c = D.Cache("correo")
        try:
            import os
            os.unlink(c.ruta)
        except OSError:
            pass
        return D.cargar_correo(c)
