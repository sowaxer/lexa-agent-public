"""Adw.Application: ventana de vidrio. --smoke abre y cierra sin error."""
import os
import signal
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from flow_lexa import css
from flow_lexa.ventana import Ventana

USO = (
    "uso: flow-lexa [--version | --smoke | --ayuda-cli | --background | "
    "grabar | detener | grabacion | pildora | hoy | recordar ... | nota ... | diario | "
    "tareas | tarea ... | lista ... | agenda ... | cal ... | doctor | config | actualizar]"
)


class Estado:
    codigo = 0
    mapeada = False


def _aplicar_css():
    if hasattr(css, "aplicar"):
        css.aplicar(Gtk, Gdk)
        return
    display = Gdk.Display.get_default()
    if display is None:
        raise RuntimeError("sin display")
    provider = Gtk.CssProvider()
    try:
        provider.load_from_string(css.CSS)
    except AttributeError:
        provider.load_from_data(css.CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
    )


class FlowApp(Adw.Application):
    def __init__(self, smoke=False, residente=False, mostrar=True):
        super().__init__(
            application_id="ar.lexa.flow",
            # Una sola Lexa: abrirla otra vez desde el menú trae al frente la que ya está (antes abría una copia
            # entera más, con sus recordatorios y todo). Las pruebas (--smoke, FLOW_LEXA_TEST) corren aparte.
            flags=Gio.ApplicationFlags.NON_UNIQUE if smoke or os.environ.get("FLOW_LEXA_TEST")
            else getattr(Gio.ApplicationFlags, "DEFAULT_FLAGS", Gio.ApplicationFlags.FLAGS_NONE),
        )
        self.smoke = smoke
        self.residente = residente
        self.mostrar_al_inicio = mostrar
        self.win = None
        self.connect("activate", self._activar)

    def _activar(self, _app):
        if self.win is not None:       # segunda apertura (menú, lanzador): la misma ventana, al frente
            self.win.present()
            return
        # Íconos Phosphor Bold propios (data/icons/LexaBold): un solo estilo grueso,
        # igual en cualquier compu. Lo que falte cae a Adwaita. FLOW_LEXA_ICONOS=<tema> lo cambia.
        try:
            from pathlib import Path
            disp = Gdk.Display.get_default()
            Gtk.IconTheme.get_for_display(disp).add_search_path(
                str(Path(__file__).resolve().parent.parent / "data" / "icons"))
            Gtk.Settings.get_default().set_property(
                "gtk-icon-theme-name", os.environ.get("FLOW_LEXA_ICONOS") or "LexaBold")
        except Exception:
            pass
        try:
            from flow_lexa import ajustes
            css.aplicar_esquema(Adw, ajustes.tema())
        except Exception:
            try:
                Adw.StyleManager.get_default().set_color_scheme(
                    Adw.ColorScheme.DEFAULT)
            except Exception:
                pass
        _aplicar_css()
        win = Ventana(self)
        win.connect("map", self._al_map)
        self.win = win
        if self.residente:
            # Queda cargada en memoria: cerrar la esconde y SIGUSR1 (por ejemplo, desde un atajo) la muestra al instante.
            self.hold()
            win.connect("close-request", self._esconder)
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self._mostrar)
            _guardar_pid()
        if self.mostrar_al_inicio:
            win.present()
        if not self.smoke and not os.environ.get("FLOW_LEXA_TEST"):
            threading.Thread(target=self._cifrar_claves, daemon=True).start()
        if self.smoke:
            GLib.timeout_add(4000, self._humo_timeout)

    def _cifrar_claves(self):
        """Al abrir: las claves en texto plano pasan cifradas al llavero (y salen de los archivos).
        Sin llavero sigue todo como antes y se avisa una vez. En hilo: el sondeo del llavero puede tardar."""
        from flow_lexa import claves
        from flow_lexa import textos as tx
        try:
            r = claves.migrar_a_llavero()
        except Exception:
            return
        msg = None
        if r["movidas"]:
            msg = tx.CLAVES_MIGRADAS
        elif r["modo"] == "sin_llavero" and r["texto_plano"]:
            msg = tx.CLAVES_SIN_LLAVERO_AVISO
        if msg and self.win is not None:
            GLib.idle_add(lambda: (self.win._empujar_aviso(msg, dura=9000), False)[1])   # más largo: se lee una vez

    def _esconder(self, win):
        win.set_visible(False)
        GLib.timeout_add(500, self._refrescar_escondida)   # una sola vez por cierre
        return True

    def _refrescar_escondida(self):
        """Rearma las páginas mientras nadie mira: al volver los datos están al día y no hay espera."""
        if not self.win.get_visible():
            if _memoria_mb() > float(os.environ.get("FLOW_LEXA_TOPE_MB", "500")):
                # Cada refresco deja algo de memoria: pasado el tope se reinicia sola, escondida y sin que se note.
                signal.signal(signal.SIGUSR1, signal.SIG_IGN)   # un SUPER+L justo acá no puede matarla
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--residente"])
            try:
                self.win._recargar()
            except Exception as e:
                print(f"flow-lexa: no pude refrescar: {e}", file=sys.stderr)
        return False

    def _mostrar(self):
        self.win.present()
        return True

    def _al_map(self, win):
        Estado.mapeada = True
        if self.smoke:
            GLib.idle_add(self._cerrar_humo, win)

    def _cerrar_humo(self, win):
        win.close()
        self.quit()
        return False

    def _humo_timeout(self):
        if not Estado.mapeada:
            Estado.codigo = 1
            print("flow-lexa --smoke: la ventana no se mapeó", file=sys.stderr)
            self.quit()
        return False


def _memoria_mb():
    try:
        with open("/proc/self/statm", encoding="ascii") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576
    except (OSError, ValueError, IndexError):
        return 0.0


def _pid_path():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz", "flow-lexa.pid")


def _guardar_pid():
    try:
        os.makedirs(os.path.dirname(_pid_path()), exist_ok=True)
        with open(_pid_path(), "w", encoding="utf-8") as f:
            f.write(f"{os.getpid()}\n")
    except OSError:
        pass


def correr(smoke=False, residente=False, mostrar=True):
    Estado.codigo = 0
    Estado.mapeada = False
    app = FlowApp(smoke=smoke, residente=residente, mostrar=mostrar)
    app.run(["flow-lexa"])
    return Estado.codigo


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-V", "--version", "version"):
        from flow_lexa import __version__
        print(f"flow-lexa {__version__}")
        return 0
    if argv and argv[0] in ("-h", "--help", "help"):
        print(USO)
        return 0
    if argv and argv[0] in ("--ayuda-cli", "ayuda-cli", "--ayuda-claude", "ayuda-claude"):
        from flow_lexa.cli import cmd_ayuda_claude
        return cmd_ayuda_claude(argv[1:])
    if argv and argv[0] == "grabar":
        from flow_lexa.grabador import cmd_grabar
        return cmd_grabar(argv[1:])
    if argv and argv[0] == "detener":
        from flow_lexa.grabador import cmd_detener
        return cmd_detener()
    if argv and argv[0] in ("grabacion", "grabación"):
        from flow_lexa.grabador import cmd_grabacion
        return cmd_grabacion(argv[1:])
    if argv and argv[0] == "pildora":
        from flow_lexa.pildora import cmd_pildora
        return cmd_pildora(argv[1:])
    if argv and argv[0] == "hoy":
        from flow_lexa.cli import cmd_hoy
        return cmd_hoy(argv[1:])
    if argv and argv[0] == "tareas":
        from flow_lexa.cli import cmd_tareas
        return cmd_tareas(argv[1:])
    if argv and argv[0] == "tarea":
        from flow_lexa.cli import cmd_tarea
        return cmd_tarea(argv[1:])
    if argv and argv[0] in ("lista", "listas"):
        from flow_lexa.cli import cmd_lista
        return cmd_lista(argv[1:])
    if argv and argv[0] == "anotar":
        from flow_lexa.cli import cmd_anotar
        return cmd_anotar(argv[1:])
    if argv and argv[0] == "agenda":
        from flow_lexa.cli import cmd_agenda
        return cmd_agenda(argv[1:])
    if argv and argv[0] == "atajos":
        from flow_lexa.atajos_hypr import cmd_atajos
        return cmd_atajos(argv[1:])
    if argv and argv[0] in ("doctor", "config"):
        from flow_lexa import cli
        return (cli.cmd_doctor if argv[0] == "doctor" else cli.cmd_config)(argv[1:])
    if argv and argv[0] == "actualizar":
        from flow_lexa import actualizar
        return actualizar.cmd_actualizar(argv[1:])
    if argv and argv[0] == "cal":
        from flow_lexa.gcal import cmd_cal
        return cmd_cal(argv[1:])
    if argv and argv[0] == "recordar":
        from flow_lexa.recordatorios import cmd_recordar
        return cmd_recordar(argv[1:])
    if argv and argv[0] == "nota":
        from flow_lexa.cerebro import cmd_nota
        return cmd_nota(argv[1:])
    if argv and argv[0] == "diario":
        from flow_lexa.diario import cmd_diario
        return cmd_diario(argv[1:])
    if argv and argv[0] in ("--background", "background"):
        from flow_lexa.recordatorios import correr_background
        una = "--once" in argv or os.environ.get("FLOW_LEXA_BG_ONCE") == "1"
        return correr_background(una_vez=una)
    extras = [a for a in argv if a not in ("--smoke", "--residente", "--mostrar")]
    if extras:
        print(USO, file=sys.stderr)
        return 2
    return correr(smoke="--smoke" in argv, residente="--residente" in argv,
                  mostrar="--residente" not in argv or "--mostrar" in argv)
