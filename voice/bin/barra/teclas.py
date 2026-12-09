"""Avisa (sin leer qué tecla) cuando se pulsa cualquier tecla del teclado físico. Se enciende solo mientras hay un
panel abierto por el usuario, para cerrarlo al escribir en otra ventana. Lee /dev/input (grupo `input`)."""
import selectors
import threading


class VigiaTeclas:
    def __init__(self, al_teclear, al_escape=None):
        self.al_escape = al_escape            # Esc físico (no cuenta como 'tecla de escribir'): cierra el panel de ojos
        self.al_teclear = al_teclear          # se llama desde un hilo: debe ser seguro (GLib.idle_add)
        self._stop = threading.Event()
        self._hilo = None

    def _teclados(self):
        try:
            import evdev
            from evdev import ecodes as e
        except ImportError:
            return []
        out = []
        for ruta in evdev.list_devices():
            try:
                d = evdev.InputDevice(ruta)
                teclas = d.capabilities().get(e.EV_KEY, [])
                if e.KEY_A in teclas and e.KEY_SPACE in teclas:
                    out.append(d)
                else:
                    d.close()
            except OSError:
                continue
        return out

    def _bucle(self):
        from evdev import ecodes as e
        sel = selectors.DefaultSelector()
        devs = self._teclados()
        for d in devs:
            sel.register(d, selectors.EVENT_READ)
        try:
            while not self._stop.is_set():
                for k, _ in sel.select(timeout=0.3):
                    try:
                        for ev in k.fileobj.read():
                            if ev.type == e.EV_KEY and ev.value == 1 and ev.code == e.KEY_ESC and self.al_escape:
                                self.al_escape()
                            elif ev.type == e.EV_KEY and ev.value == 1 and ev.code < 0x100 and ev.code not in _MODIFICADORES:
                                self.al_teclear()
                    except (OSError, BlockingIOError):
                        continue
        finally:
            sel.close()
            for d in devs:
                d.close()

    def encender(self):
        if self._hilo is not None and self._hilo.is_alive():
            return
        self._stop = threading.Event()
        self._hilo = threading.Thread(target=self._bucle, name="teclas", daemon=True)
        self._hilo.start()

    def apagar(self):
        self._stop.set()
        self._hilo = None


try:
    from evdev import ecodes as _e
    _MODIFICADORES = {_e.KEY_UP, _e.KEY_DOWN, _e.KEY_LEFT, _e.KEY_RIGHT, _e.KEY_ENTER, _e.KEY_KPENTER, _e.KEY_TAB,
                      _e.KEY_ESC, _e.KEY_PAGEUP, _e.KEY_PAGEDOWN, _e.KEY_HOME, _e.KEY_END,
                      _e.KEY_LEFTSHIFT, _e.KEY_RIGHTSHIFT, _e.KEY_LEFTCTRL, _e.KEY_RIGHTCTRL, _e.KEY_LEFTALT,
                      _e.KEY_RIGHTALT, _e.KEY_LEFTMETA, _e.KEY_RIGHTMETA, _e.KEY_CAPSLOCK}
except ImportError:
    _MODIFICADORES = set()
