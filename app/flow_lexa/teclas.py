"""Cambiar las teclas de Lexa (hablar con Lexa y dictar) en cualquier escritorio.

Hyprland: reescribe el archivo de binds y recarga. Otros (GNOME, KDE, Cinnamon, XFCE, MATE, Budgie, COSMIC,
Sway…): vuelve a poner los atajos del escritorio con las teclas nuevas. Las teclas se guardan en Ajustes
(tecla_lexa, tecla_dictar) y se pueden cambiar cuando quieras, desde Ajustes › Voz y atajos o la guía inicial.
"""
import os

from flow_lexa import ajustes, tecla_lexa
from flow_lexa import textos as tx

LEXA = "lexa"
DICTAR = "dictar"


def en_hyprland():
    return bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"))


def _otra_tecla(que):
    return tecla_lexa.leer_dictar() or tecla_lexa.DICTAR_DEFECTO if que == LEXA else tecla_lexa.leer()


_HW_RUTA = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/hyprwhspr/"
_HW_ESQUEMA = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:" + _HW_RUTA


def _dictado_de_hyprwhspr_en_gnome():
    """En GNOME el atajo de dictado es el 'hyprwhspr dictation' que pone hyprwhspr: se le cambia la tecla."""
    import subprocess
    from flow_lexa import atajos_escritorio as ae
    try:
        nombre = subprocess.run(["gsettings", "get", _HW_ESQUEMA, "name"], capture_output=True,
                                text=True, timeout=5).stdout
        if "hyprwhspr" not in nombre:
            return False
        combo = ae.combo_gnome(tecla_lexa.leer_dictar() or tecla_lexa.DICTAR_DEFECTO)
        r = subprocess.run(["gsettings", "set", _HW_ESQUEMA, "binding", combo],
                           capture_output=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def reaplicar():
    """Escribe en el escritorio las teclas guardadas. → True si quedaron puestas."""
    if en_hyprland():
        from flow_lexa import atajos_hypr
        atajos_hypr.regenerar()
        return bool(tecla_lexa.recargar())
    from flow_lexa import atajos_escritorio as ae
    e = ae.actual()
    if e is None:
        return False
    try:
        e.quitar()
        e.instalar()
    except Exception:
        return False
    _dictado_de_hyprwhspr_en_gnome()
    return True


# Fijas de Lexa en el escritorio (formato de tecla_lexa.normalizar): no se pueden pisar.
FIJAS = ("SUPER + SHIFT + L", "SUPER + SHIFT + H", "SUPER + SHIFT + C")


def aplicar(que, spec):
    """Guarda y pone la tecla nueva de `que` (LEXA | DICTAR). → (tecla normalizada, quedó activa ya).

    ValueError si la tecla no sirve o ya la usa la otra acción.
    """
    if que not in (LEXA, DICTAR):
        raise ValueError(que)
    nueva = tecla_lexa.normalizar(spec)
    if nueva.upper() in FIJAS or nueva == _otra_tecla(que):
        raise ValueError(tx.TECLA_REPETIDA)
    ajustes.guardar("tecla_lexa" if que == LEXA else "tecla_dictar", nueva)
    return nueva, reaplicar()
