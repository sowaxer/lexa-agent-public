"""Escenas de aviso a PNG con cairo puro (sin GTK, sin pantalla, sin D-Bus): voz-barra --prueba --escena <nombre> --png.
Usa los datos de fixtures/avisos.json y el mismo motor que la ventana (dibujo.render_png + vista / menus.avisos)."""
import copy

from .. import dibujo, estado as E, medidas as M
from . import vista as V

ESCENAS = ("corto", "largo", "botones", "pila", "pila_abierta", "historial", "ninguna")


def escena_panel(nombre, datos=None, cr=None):
    """(contenido, pw, ph, cx) de una escena con los datos de prueba. 'ninguna' = barra sola (el aviso ya venció)."""
    datos = datos or E.cargar_fixture("avisos")
    if nombre == "ninguna":
        return None, M.PW0, 0.0, float(M.CX)
    if nombre == "historial":
        from ..menus import avisos as MA
        m = MA.construir(datos["historial"], False, 0, datos["ahora"], cr)
        cx = M.ancla_panel("avisos", 1850, m.pw)          # anclado a la campana, acotado
        return (lambda c, x, w, h: m.dibujar(c, x, w, h, 10.0, {})), float(m.pw), float(m.ph), cx
    av = copy.deepcopy(datos["avisos"]["pila" if nombre.startswith("pila") else nombre])
    esc = V.construir(nombre, av, cr)
    return (lambda c, x, w, h: esc.dibujar(c, x, w, h, 10.0, {})), float(esc.pw), float(esc.ph), float(M.CX)


def escena_png(nombre, ruta, prueba=True, datos=None):
    """Renderiza la escena sobre la barra de prueba. Devuelve (pw, ph)."""
    est = E.Estado(E.cargar_fixture("estado")).copia() if prueba else E.Estado().copia()
    contenido, pw, ph, cx = escena_panel(nombre, datos)
    dibujo.render_png(ruta, est, 1.0, None, pw, ph, cx, prueba=prueba, contenido=contenido)
    return pw, ph
