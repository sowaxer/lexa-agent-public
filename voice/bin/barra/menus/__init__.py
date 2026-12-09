"""Menús del panel. `avisos` (tanda 2) tiene su propio ciclo en app.py; los de la tanda 3 comparten el contrato:
construir(datos, ahora, cr) -> base.Menu · reducir(datos, accion, io) -> datos · fixture() · cargar(io) (real, puede
tardar: la ventana lo llama en un hilo). Cairo puro, sin GTK."""
import importlib

NUEVOS = ("hoy", "calendario", "correo", "red", "audio", "bateria", "control", "apagar", "buscar")


TODOS = NUEVOS + ("musica",)      # música (tanda 4) comparte el contrato pero no está en NUEVOS (los tests de la tanda 3 cuentan 9)


def es_nuevo(nombre):
    return nombre in TODOS


def modulo(nombre):
    if nombre not in TODOS:
        raise KeyError(nombre)
    return importlib.import_module(f"{__name__}.{nombre}")


def fixture(nombre, ahora=None):
    """Datos de ejemplo del menú (el de batería los fecha respecto de `ahora`)."""
    m = modulo(nombre)
    return m.fixture(ahora) if nombre == "bateria" else m.fixture()


def cargando(nombre):
    """Menú provisional (cabecera + 'Cargando…') con el ancho del menú real, mientras llegan los datos."""
    from .. import medidas as M
    from .base import Layout
    L = Layout(nombre, M.MENUS[nombre][0])
    L.cabecera({"hoy": "Hoy", "calendario": "Calendario", "correo": "Correo", "red": "Red", "audio": "Sonido",
                "bateria": "Batería", "control": "Centro de control", "apagar": "Sesión", "buscar": "Buscar", "musica": "Música"}[nombre])
    L.vacio("Cargando…")
    return L.fin()
