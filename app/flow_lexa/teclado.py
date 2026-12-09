"""Foco por teclado dentro de una página: qué controles son paradas y cuál sigue."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402


def paradas(raiz):
    """Controles visibles que reciben foco, en orden de lectura del árbol."""
    out = []

    def ver(w):
        """Agrega las paradas bajo w; True si w o algo adentro recibe foco."""
        if not (w.get_mapped() and w.get_sensitive()):
            return False
        pos = len(out)
        interno = False
        h = w.get_first_child()
        while h is not None:
            interno = ver(h) or interno
            h = h.get_next_sibling()
        if isinstance(w, Gtk.FlowBoxChild):
            return interno  # envoltorio, no un control
        if isinstance(w, Gtk.ListBoxRow):
            if w.get_activatable() or w.get_selectable() or not interno:
                out.insert(pos, w)
                return True
            return interno
        if w.get_focusable() and not interno:
            out.append(w)
            return True
        return interno

    ver(raiz)
    return out


def elegir(actual, candidatos, direccion):
    """Índice del rectángulo más cercano en una dirección, o None.

    Rectángulos (x, y, ancho, alto). direccion: 'arriba', 'abajo', 'izq', 'der'.
    """
    ax, ay = actual[0] + actual[2] / 2, actual[1] + actual[3] / 2
    mejor, puntos = None, None
    for i, (x, y, w, h) in enumerate(candidatos):
        cx, cy = x + w / 2, y + h / 2
        dx, dy = cx - ax, cy - ay
        misma_fila = y < actual[1] + actual[3] and actual[1] < y + h
        if direccion == "abajo":
            ok, p = y >= actual[1] + actual[3] - 2, dy + abs(dx) * 0.3
        elif direccion == "arriba":
            ok, p = y + h <= actual[1] + 2, -dy + abs(dx) * 0.3
        elif direccion == "der":
            ok, p = misma_fila and dx > 0, dx
        else:
            ok, p = misma_fila and dx < 0, -dx
        if ok and (puntos is None or p < puntos):
            mejor, puntos = i, p
    return mejor


def rectangulo(w, raiz):
    ok, r = w.compute_bounds(raiz)
    if not ok:
        return None
    return (r.get_x(), r.get_y(), r.get_width(), r.get_height())


def enfocar(w):
    w.grab_focus()
    if isinstance(w, Gtk.ListBoxRow) and w.get_selectable():
        lista = w.get_parent()
        if lista is not None and lista.get_selection_mode() == Gtk.SelectionMode.SINGLE:
            # Después del evento: elegir puede reconstruir la página (detalle de grabación).
            GLib.idle_add(lambda: lista.select_row(w) or False)
