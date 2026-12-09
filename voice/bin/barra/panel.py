"""Animación del panel que cuelga de la barra: tres resortes (ancho, alto, centro). Lógica pura.
En la tanda 1 el panel es solo la forma (vidrio vacío); el contenido de cada menú llega en la tanda 3."""
import os

from voz_isla import Resorte

from . import medidas as M


def _sistema_sin_animacion():
    """"Reducir movimiento" del sistema (gsettings enable-animations=false) o el archivo ~/.config/voz/sin-animacion."""
    if os.path.exists(os.path.expanduser("~/.config/voz/sin-animacion")):
        return True
    try:
        import subprocess
        r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                           capture_output=True, text=True, timeout=0.5)
        return r.stdout.strip() == "false"
    except (OSError, subprocess.SubprocessError):
        return False


def sin_animacion(flag=False):
    return bool(flag) or os.environ.get("LEXA_SIN_ANIMACION") == "1" or _sistema_sin_animacion()


class Panel:
    def __init__(self, reduce=False):
        self.reduce = reduce
        self.w, self.h, self.cx = Resorte(M.PW0), Resorte(0.0), Resorte(float(M.CX))
        self.menu = None
        self.centrado = True

    def abrir(self, menu, cx_boton=None, ancho_boton=0, tam=None):
        """Abre (o cambia a) un menú. Si estaba cerrado (h<3) arranca desde el botón: cx = destino y
        ancho = ancho del disparador + 34 (mín. 136)."""
        pw, ph = tam or M.MENUS.get(menu, (M.PW, M.Si(300)))      # tam: (ancho, alto) medido por el layout
        pw, ph = min(pw, M.PW if menu in M.MENUS_CENTRO else pw), min(ph, M.PH_MAX)     # centro: hasta 791 (escenas de Lexa)
        cx = M.ancla_panel(menu, cx_boton, pw)
        self.centrado = menu in M.MENUS_CENTRO or cx_boton is None
        if self.h.valor < 3:
            self.cx.valor = cx
            self.w.valor = max(136.0, ancho_boton + 34)
        self.menu = menu
        for r in (self.w, self.h, self.cx):             # entrada: resorte suave (ζ≈0,84)
            r.k, r.c = 170.0, 22.0
        self.w.objetivo, self.h.objetivo, self.cx.objetivo = float(pw), float(ph), cx
        if self.reduce:
            self._saltar()

    def cerrar(self):
        """h -> 0 y el ancho se achica a max(136, w*0.7) (centrado o no): cerrar nunca ensancha el panel."""
        self.menu = None
        for r in (self.w, self.h, self.cx):             # salida: más firme y sin rebote (ζ≈0,98, ~0,27 s hasta 1 px): lo descartado no hace esperar
            r.k, r.c = 900.0, 58.0
        self.h.objetivo = 0.0
        # Al esconderse el panel se achica (nunca se ensancha): antes iba a PW0=723 y un aviso/menú angosto se estiraba al cerrar.
        self.w.objetivo = max(136.0, min(self.w.valor, self.w.objetivo) * .7)
        if self.reduce:
            self._saltar()

    def _saltar(self):
        for r in (self.w, self.h, self.cx):
            r.valor, r.vel = r.objetivo, 0.0

    def paso(self, dt):
        """Avanza los resortes dt segundos (tope 1/30 s). Devuelve True si algo se movió."""
        if self.quieto():
            return False
        dt = min(dt, 1 / 30)
        for r in (self.w, self.h, self.cx):
            r.paso(dt)
            # cola del resorte: a <0,6 px del destino y casi parado (<25 px/s) ya no se ve moverse; se ajusta exacto y se
            # deja de pedir cuadros (con la tolerancia de 0,05 px seguía ~0,5 s redibujando todo para nada)
            if abs(r.objetivo - r.valor) < .6 and abs(r.vel) < 25.0:
                r.valor, r.vel = r.objetivo, 0.0
        if self.h.objetivo == 0 and self.h.valor < .3:
            self.h.valor = 0.0
        return True

    def quieto(self):
        return all(r.quieto() for r in (self.w, self.h, self.cx))

    def forma(self):
        """(pw, ph, cx) actuales; ph 0 si no hay panel."""
        return self.w.valor, max(0.0, self.h.valor), self.cx.valor
