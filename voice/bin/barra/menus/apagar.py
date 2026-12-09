"""Menú Apagar (ancho 373, ancla = botón apagar): Bloquear, Suspender, Cerrar sesión, Reiniciar y Apagar. Reiniciar y
Apagar piden un segundo toque: el primero deja la fila en `confirma` (peligro) y NO ejecuta; Esc o tocar otra cosa lo cancela."""
from .. import colores as C, medidas as M, widgets as W
from .base import Layout

Si = M.Si

NOMBRE, ANCHO = "apagar", M.MENUS["apagar"][0]
ACCIONES = {
    "bloquear": ("lock", "Bloquear", ["hyprlock"], False),
    "suspender": ("luna", "Suspender", ["systemctl", "suspend"], False),
    "salir": ("salir", "Cerrar sesión", ["hyprctl", "dispatch", "exit"], False),
    "reiniciar": ("reiniciar", "Reiniciar", ["systemctl", "reboot"], True),
    "apagar": ("apagar", "Apagar", ["systemctl", "poweroff"], True),
}


def fixture():
    return {"confirma": None}


def cargar(io=None):
    return fixture()          # estático: no hay fuente de datos


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    L.cabecera("Sesión")
    conf = datos.get("confirma")
    # estilo macOS: dos tarjetas de vidrio (sesión / energía); el rojo aparece solo al pedir la confirmación
    grupos = (("bloquear", "suspender", "salir"), ("reiniciar", "apagar"))
    for k, ids in enumerate(grupos):
        L.tarjeta_abrir()
        for id_ in ids:
            ic, nombre, _cmd, pide = ACCIONES[id_]
            en = conf == id_
            L.fila(id_, ic, nombre, "Tocá de nuevo para confirmar · Esc cancela" if en else None, tipo="fila",
                   peligro=pide and en, activo=en, sel=en)
        L.tarjeta_cerrar(gap=Si(8) if k == 0 else W.GAP)
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    i = accion.get("id")
    if accion.get("tipo") == "cancelar":
        d["confirma"] = None
        return d
    if i not in ACCIONES:
        return d
    _ic, _n, cmd, pide = ACCIONES[i]
    if pide and d.get("confirma") != i:
        d["confirma"] = i                 # primer toque: solo pide confirmación
        return d
    d["confirma"] = None
    d["cerrar"] = True
    io.lanzar(cmd)
    return d
