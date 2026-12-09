"""Fuentes de datos de la barra: escuchan EVENTOS (socket2 de Hyprland, pactl/nmcli/upower en vivo) y avisan por
callback `emitir(clave, valor)`. Sin consultas repetidas; la única lectura periódica permitida es la RAM (10 s).
Todo subproceso se anota en ~/.cache/voz/barra.log. Esto no importa GTK: los callbacks se ejecutan en hilos
de las fuentes y la app los pasa al hilo principal (GLib.idle_add)."""
import os
import subprocess
import threading
import time


def ruta_log():
    return os.environ.get("LEXA_BARRA_LOG") or os.path.expanduser("~/.cache/voz/barra.log")


MAX_LOG = 1024 * 1024


def _sin_secretos(cmd):
    """Texto del comando para el log; los links de `abrir-aqui url <link>` no se guardan."""
    partes = cmd.split() if isinstance(cmd, str) else [str(c) for c in cmd]
    for i, p in enumerate(partes):
        if os.path.basename(p) == "abrir-aqui" and partes[i + 1:i + 2] == ["url"]:
            return " ".join(partes[:i + 2] + ["<oculto>"])
    return " ".join(partes)


def registrar_lanza(cmd):
    """Anota 'AAAA-MM-DD hh:mm:ss lanza <cmd>' (así se mide que en reposo no hay consultas repetidas).
    El log pasa de 1 MB: se renombra a .1 (se pisa). Se crea 0600."""
    try:
        ruta = ruta_log()
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        try:
            if os.path.getsize(ruta) > MAX_LOG:
                os.replace(ruta, ruta + ".1")
        except OSError:
            pass
        fd = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%F %T')} lanza {_sin_secretos(cmd)}\n")
    except OSError:
        pass


def correr(cmd, timeout=5):
    """Subproceso corto (se anota). Devuelve la salida estándar o '' si falla. Nunca lanza excepción."""
    registrar_lanza(cmd)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def esperas(max_s=60):
    """Espera de relanzamiento: 1, 2, 4, ... hasta max_s."""
    n = 1
    while True:
        yield n
        n = min(max_s, n * 2)


class Antirrebote:
    """Junta ráfagas: ejecuta fn una vez, `ms` después del último disparo."""

    def __init__(self, ms, fn):
        self.s, self.fn, self._t, self._l = ms / 1000.0, fn, None, threading.Lock()

    def disparar(self):
        with self._l:
            if self._t:
                self._t.cancel()
            self._t = threading.Timer(self.s, self.fn)
            self._t.daemon = True
            self._t.start()


def _morir_con_el_padre():
    """Linux: el hijo recibe SIGTERM si la barra muere (antes cada reinicio dejaba un playerctl huérfano)."""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, 15)      # PR_SET_PDEATHSIG, SIGTERM
    except (OSError, AttributeError):
        pass


class ProcesoVivo(threading.Thread):
    """Proceso de larga vida (--follow, monitor, subscribe) que entrega cada línea a `al_linea`.
    Si muere, se relanza con espera 1 s, 2 s, 4 s ... hasta 60 s (se reinicia si vivió > 10 s)."""

    def __init__(self, cmd, al_linea, nombre=None):
        super().__init__(daemon=True, name=nombre or cmd[0])
        self.cmd, self.al_linea, self._parar, self.proc = cmd, al_linea, threading.Event(), None

    def run(self):
        espera = esperas()
        while not self._parar.is_set():
            registrar_lanza(self.cmd)
            t0 = time.monotonic()
            try:
                self.proc = subprocess.Popen(self.cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                             preexec_fn=_morir_con_el_padre)
                for linea in self.proc.stdout:
                    self.al_linea(linea.rstrip("\n"))
            except (OSError, ValueError):
                pass
            if self._parar.is_set():
                break
            if time.monotonic() - t0 > 10:
                espera = esperas()
            self._parar.wait(next(espera))

    def parar(self):
        self._parar.set()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except OSError:
                pass


def existe(cmd):
    from shutil import which
    return which(cmd) is not None
