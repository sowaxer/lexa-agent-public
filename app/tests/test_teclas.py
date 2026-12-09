"""Teclas de Lexa y de dictado configurables en cualquier escritorio."""
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


def test_dictar_por_defecto_vacio_y_se_guarda():
    from flow_lexa import tecla_lexa, teclas, ajustes
    with tempfile.TemporaryDirectory() as d:
        _entorno(d)
        assert tecla_lexa.leer_dictar() == ""
        assert tecla_lexa.etiqueta_dictar() == "SUPER+ALT+D"
        ajustes.guardar("tecla_dictar", "super+f9")
        assert tecla_lexa.leer_dictar() == "SUPER + F9"
        assert tecla_lexa.etiqueta_dictar() == "SUPER+F9"


def test_repetida_y_mala_se_rechazan(monkeypatch=None):
    from flow_lexa import tecla_lexa, teclas, ajustes
    with tempfile.TemporaryDirectory() as d:
        _entorno(d)
        teclas.reaplicar = lambda: True   # sin tocar el escritorio real
        try:
            teclas.aplicar(teclas.DICTAR, "F12")   # F12 es la de Lexa
            assert False
        except ValueError:
            pass
        try:
            teclas.aplicar(teclas.LEXA, "a")   # tecla sola
            assert False
        except ValueError:
            pass
        assert teclas.aplicar(teclas.DICTAR, "ctrl+alt+d") == ("CTRL + ALT + D", True)
        assert tecla_lexa.leer_dictar() == "CTRL + ALT + D"
        assert teclas.aplicar(teclas.LEXA, "super+f10")[0] == "SUPER + F10"
        try:
            teclas.aplicar(teclas.LEXA, "ctrl+alt+d")   # la usa el dictado
            assert False
        except ValueError:
            pass


def test_atajos_escritorio_usa_la_tecla_de_dictado():
    from flow_lexa import atajos_escritorio as ae, ajustes
    with tempfile.TemporaryDirectory() as d:
        _entorno(d)
        filas = ae.lista(None, dictado=True)
        assert any(c == "SUPER + ALT + D" for _n, c, _cmd in filas)
        ajustes.guardar("tecla_dictar", "SUPER + F9")
        filas = ae.lista(None, dictado=True)
        assert any(c == "SUPER + F9" for _n, c, _cmd in filas)
        assert not any(c == "SUPER + ALT + D" for _n, c, _cmd in filas)


def test_gnome_cambia_el_atajo_de_hyprwhspr():
    import subprocess
    from flow_lexa import teclas, ajustes
    llamadas = []

    class R:
        def __init__(self, out="", rc=0):
            self.stdout, self.returncode = out, rc

    def falso(args, **kw):
        llamadas.append(args)
        return R("'hyprwhspr dictation'\n") if args[2:3] == [teclas._HW_ESQUEMA] and args[1] == "get" else R()

    with tempfile.TemporaryDirectory() as d:
        _entorno(d)
        ajustes.guardar("tecla_dictar", "CTRL + SHIFT + F9")
        real = subprocess.run
        subprocess.run = falso
        try:
            assert teclas._dictado_de_hyprwhspr_en_gnome() is True
        finally:
            subprocess.run = real
    assert ["gsettings", "set", teclas._HW_ESQUEMA, "binding", "<Control><Shift>F9"] in llamadas
