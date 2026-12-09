"""Arreglos UI: wrap de textos, selector Reunión, posición/estado de la píldora.
Fakes (tmpdir + SQLite). Nunca toca historial/config reales.
"""
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


def test_preview_plano_limpia_markdown():
    from flow_lexa.util import preview_plano
    bruto = "## Temas vistos\n- **Contrato** firmado ayer. Más detalle."
    out = preview_plano(bruto, 72)
    assert "##" not in out
    assert "**" not in out
    assert "Temas" in out or "Contrato" in out
    assert not out.startswith("-")


def test_wrap_palabras_400_chars_y_preview_2_lineas():
    from flow_lexa.util import envolver_palabras
    texto = ("Quiero que hagas un nuevo chat, quiero que se mantenga esto "
             "en lo de Lomi de Instagram, y te voy a explicar el resto. ") * 4
    texto = texto[:400]
    assert len(texto) == 400
    for ancho in (48, 70, 40):
        u = envolver_palabras(texto, ancho)
        assert "\n" in u
        for ln in u.split("\n"):
            assert len(ln) <= ancho or " " not in ln
    preview = envolver_palabras(texto, 48, max_lineas=2)
    assert preview.count("\n") == 1
    assert preview.endswith("…")
    hist = envolver_palabras(texto, 48)
    assert "…" not in hist
    assert hist.count("\n") > 2


def test_label_wrap_measure_1000_y_1900():
    """TextoWrap: min horizontal 0, alto crece al achicar el ancho; hexpand llena la tarjeta."""
    from flow_lexa.ventana import TextoWrap, _lab
    from gi.repository import Gtk
    texto = ("Quiero que hagas un nuevo chat, quiero que se mantenga esto "
             "en lo de Lomi de Instagram, y te voy a explicar el resto. ") * 4
    texto = texto[:400]
    lab = _lab(texto, "cuerpo", wrap=True)
    assert isinstance(lab, TextoWrap)
    assert lab.get_hexpand() is True
    mn, nat, _, _ = lab.measure(Gtk.Orientation.HORIZONTAL, -1)
    assert mn == 0
    assert nat == 0
    w1000 = 1000 - 278 - 80
    w1900 = 1900 - 278 - 80
    _h1, nat1000, _, _ = lab.measure(Gtk.Orientation.VERTICAL, w1000)
    _h2, nat1900, _, _ = lab.measure(Gtk.Orientation.VERTICAL, w1900)
    assert nat1000 > 30
    assert nat1900 > 20
    assert nat1000 >= nat1900
    prev = _lab(texto, "cuerpo-dictado", wrap=True, lineas=2)
    assert isinstance(prev, TextoWrap)
    assert prev.get_hexpand() is True
    _h3, nat2, _, _ = prev.measure(Gtk.Orientation.VERTICAL, w1000)
    assert 20 <= nat2 <= 80
    assert nat2 < nat1000


def test_grabaciones_sin_selector_tipo_y_auto_clasifica():
    """Lexa detecta clase/llamada al resumir; no hay menú de tipo en Grabaciones."""
    from flow_lexa import resumen, css, textos as tx
    assert resumen.clasificar_local("Hoy en clase el profesor explicó el parcial") == "clase"
    assert resumen.clasificar_local("Quedamos en llamar al cliente mañana") == "llamada"
    assert resumen.plantilla_de_tipo("clase") == "clase"
    assert resumen.plantilla_de_tipo("llamada") == "reunion"
    assert "tipo" in resumen.reglas("auto")
    assert "clase" in resumen.reglas("auto")
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "self._combo_plantilla()" not in src
    assert "Plantilla por defecto" not in src
    assert "tx.GRABAR_SUB" in src or tx.GRABAR_SUB in src
    assert "tx.NOTAS_RERESUMIR" in src
    assert "enlace-nota" in src
    assert "panel-sin-voz" in src or "NOTAS_PROCESAR_NUEVO" in src
    assert "pill-duracion" not in src or src.count("pill-duracion") == 0
    assert "boton-vidrio" in css.CSS
    assert "box.ico-grabar-mic" in css.CSS
    assert "button.enlace-nota" in css.CSS
    assert "text-transform: uppercase" in css.CSS
    assert "color: #1d1d1f" in css.CSS
    assert "popover > contents" in css.CSS
    assert "background: transparent" in css.CSS
    assert "min-height: 40px" in css.CSS
    # Estilo vidrio del combo (otras pantallas) sigue vivo.
    assert "dropdown.combo-vidrio" in css.CSS
    assert "menubutton.combo-vidrio" in css.CSS


def test_boton_grabar_al_contenido_y_centrado():
    from flow_lexa import css
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "boton-grabar" in src
    assert "fila.set_halign(Gtk.Align.CENTER)" in src
    assert f"min-width: {css.px(148)}px" not in css.CSS
    assert "button.boton-grabar" in css.CSS
    assert "min-width: 0" in css.CSS


def test_grafico_llena_alto_proporcional_y_hoy():
    from flow_lexa.dibujo import _letra, altos_barras
    src = (ROOT / "flow_lexa" / "dibujo.py").read_text(encoding="utf-8")
    assert "set_vexpand(True)" in src
    assert '"hoy"' in src
    assert _letra("2026-10-24") == "S"
    assert _letra("2026-10-23") == "V"
    altos = altos_barras([0, 0, 0, 0, 0, 0, 182], 200, stub=20)
    assert altos[-1] == 200
    assert altos[0] == 20
    altos2 = altos_barras([10, 20, 40], 100, stub=8)
    assert altos2[2] == 100
    assert altos2[0] == max(8, 100 * 10 / 40)
    assert altos2[1] == max(8, 100 * 20 / 40)


def test_pildora_posicion_guardar_leer():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import pildora, ajustes
        assert pildora.leer_posicion() is None
        x, y = pildora.posicion_default(1920, 1080, 420, 72)
        assert x == (1920 - 420) // 2
        assert y == 1080 - 72 - pildora.MARGEN_INF_DEFAULT
        assert y == 1080 - 72 - 40
        pildora.guardar_posicion(120, 640)
        assert ajustes.leer("pildora_x") == "120"
        assert ajustes.leer("pildora_y") == "640"
        assert pildora.leer_posicion() == (120, 640)
        cx, cy = pildora.clamp_posicion(-40, 9000, 1920, 1080, 420, 72)
        assert cx == 0
        assert cy == 1080 - 72
        assert pildora.parsear_posicion("", "10") is None
        assert pildora.parsear_posicion("a", "b") is None


def test_pildora_esconder_expandir():
    from flow_lexa.pildora import EstadoPildora, AVISO, CSS
    e = EstadoPildora()
    assert e.escondida is False
    assert e.esconder() is True
    assert e.escondida is True
    assert e.expandir() is False
    assert e.escondida is False
    assert "Avisá a la otra persona" in AVISO
    assert "boton-esconder" in CSS
    assert "pildora.mini" in CSS
    src = (ROOT / "flow_lexa" / "pildora.py").read_text(encoding="utf-8")
    assert "Edge.TOP" in src and "Edge.LEFT" in src
    assert "GestureDrag" in src
    assert "al_esconder" in src or "esconder()" in src
    assert "lab_a" in src and "AVISO" in src
