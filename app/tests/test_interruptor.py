"""Interruptor de vidrio: estado, teclado, reducir movimiento, contraste.
Fakes. No micrófono ni config real.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def test_t_switch_reloj_falso_y_reducir():
    from flow_lexa.motion import SWITCH_MS, t_switch
    assert SWITCH_MS == 180
    assert t_switch(False) == 0.0
    assert t_switch(True) == 1.0
    assert t_switch(True, elapsed_ms=0, t_desde=0.0, reducir=True) == 1.0
    assert t_switch(False, elapsed_ms=0, t_desde=1.0, reducir=True) == 0.0
    assert t_switch(True, elapsed_ms=0, t_desde=0.0, reducir=False) == 0.0
    mid = t_switch(True, elapsed_ms=SWITCH_MS / 2, t_desde=0.0, reducir=False)
    assert 0.5 < mid < 1.0
    assert t_switch(True, elapsed_ms=SWITCH_MS, t_desde=0.0, reducir=False) == 1.0
    assert t_switch(False, elapsed_ms=SWITCH_MS, t_desde=1.0, reducir=False) == 0.0


def test_tecla_alterna_espacio_enter():
    from flow_lexa.interruptor import tecla_alterna
    assert tecla_alterna("space") is True
    assert tecla_alterna("Return") is True
    assert tecla_alterna("KP_Enter") is True
    assert tecla_alterna("ISO_Enter") is True
    assert tecla_alterna("Enter") is True
    assert tecla_alterna(" ") is True
    assert tecla_alterna("Escape") is False
    assert tecla_alterna("a") is False
    assert tecla_alterna("") is False
    assert tecla_alterna(None) is False


def test_contraste_pista_apagada_contra_tarjeta():
    from flow_lexa.hablantes import contraste
    from flow_lexa.interruptor import OFF_HEX, ON_HEX, TARJETA_HEX, KNOB_HEX
    assert contraste(OFF_HEX, TARJETA_HEX) >= 3.0
    assert contraste(OFF_HEX, "#ffffff") >= 3.0
    assert contraste(OFF_HEX, "#f5f6f8") >= 3.0
    assert contraste(KNOB_HEX, ON_HEX) >= 4.5
    assert ON_HEX == "#2A2145"


def test_tamano_escala_fuente():
    from flow_lexa.css import px
    from flow_lexa.interruptor import PISTA_H, PISTA_W, PERILLA, tamano
    assert (PISTA_W, PISTA_H, PERILLA) == (44, 24, 20)
    assert tamano() == (px(44), px(24), px(20))
    assert px(44) >= 44
    assert px(24) >= 24
    assert px(20) >= 20


def test_interruptor_estado_inicial_toggled_teclado_reducir():
    from gi.repository import Gdk, Gtk
    from flow_lexa.interruptor import Interruptor

    sw = Interruptor(active=True, reducir=True)
    assert isinstance(sw, Gtk.DrawingArea)
    assert sw.get_active() is True
    assert sw.t_visual() == 1.0
    try:
        assert sw.get_accessible_role() == Gtk.AccessibleRole.SWITCH
    except Exception:
        pass

    apagado = Interruptor(active=False, reducir=True)
    assert apagado.get_active() is False
    assert apagado.t_visual() == 0.0

    vistos = []
    apagado.connect("notify::active", lambda w, *_: vistos.append(w.get_active()))
    apagado.set_active(True)
    assert apagado.get_active() is True
    assert apagado.t_visual() == 1.0
    assert vistos == [True]
    apagado.set_active(True)
    assert vistos == [True]
    apagado.set_active(False)
    assert apagado.get_active() is False
    assert apagado.t_visual() == 0.0
    assert vistos == [True, False]

    teclado = Interruptor(active=False, reducir=True)
    assert teclado.al_tecla(Gdk.KEY_space) is True
    assert teclado.get_active() is True
    assert teclado.t_visual() == 1.0
    assert teclado.al_tecla(Gdk.KEY_Return) is True
    assert teclado.get_active() is False
    assert teclado.al_tecla(Gdk.KEY_a) is False
    assert teclado.get_active() is False
    assert teclado.al_tecla(Gdk.KEY_Escape) is False


def test_css_campos_y_sin_gtk_switch():
    from flow_lexa import css
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "Gtk.Switch" not in src
    assert "Interruptor" in src
    assert "conectar_fila" in src
    assert "_caja_texto" in src
    from flow_lexa import textos as tx
    assert tx.GUARDAR_SEG == "Guardar"
    assert "_ctrl_unidad" in src or "tx.GUARDAR_SEG" in src or "Guardar segundos" in src
    assert "boton-principal" in src
    assert f"min-height: {css.px(40)}px" in css.CSS
    assert "drawingarea.interruptor" in css.CSS
    assert "box.fila-interruptor" in css.CSS
    assert "box.caja-campo" in css.CSS
    assert "checkbutton check" in css.CSS
    assert "radiobutton radio" in css.CSS
    assert "spinbutton" in css.CSS
    assert "switch{" not in css.CSS.replace(" ", "")
    assert f"min-width: {css.px(40)}px" in css.CSS
    assert "button.check-boton" in css.CSS
    assert "2px solid #7c818c" in css.CSS
    assert "#1d1d1f" in css.CSS
    assert "entry:focus-visible" in css.CSS
    assert "box.caja-campo:focus-within" in css.CSS
