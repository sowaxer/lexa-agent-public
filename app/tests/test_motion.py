"""Movimiento: easing, conteo, avisos apilados, reducir movimiento.
Reloj falso (elapsed_ms / ahora_ms). Sin GTK de dibujo, sin micrófono.
"""
import math
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


def test_easing_limites_y_curva():
    from flow_lexa.motion import (
        ease_in_out_cubic, ease_out_cubic, ease_out_quad, progreso, PAGINA_MS,
    )
    assert ease_out_cubic(0) == 0
    assert ease_out_cubic(1) == 1
    assert ease_out_cubic(-3) == 0
    assert ease_out_cubic(4) == 1
    # ease-out: a mitad de camino ya pasó el 50 %
    assert ease_out_cubic(0.5) > 0.5
    assert ease_out_quad(0.5) > 0.5
    mid = ease_in_out_cubic(0.5)
    assert abs(mid - 0.5) < 1e-9
    assert ease_in_out_cubic(0.25) < 0.25
    assert 180 <= PAGINA_MS <= 240
    assert progreso(0, PAGINA_MS) == 0
    assert progreso(PAGINA_MS, PAGINA_MS) == 1
    assert progreso(0, PAGINA_MS, reducir=True) == 1


def test_conteo_con_reloj_falso():
    from flow_lexa.motion import CONTEO_MS, contar
    assert CONTEO_MS == 600
    assert contar(1234, 0) == 0
    assert contar(1234, 600) == 1234
    assert contar(1234, 9999) == 1234
    mitad = contar(100, 300)
    assert 0 < mitad < 100
    # ease-out: a los 300 ms ya más de la mitad
    assert mitad > 50
    assert contar(100, 0, reducir=True) == 100
    assert contar(100, 10, reducir=True) == 100
    assert contar(0, 100) == 0


def test_check_trazo_y_punto():
    from flow_lexa.motion import check_puntos, check_trazo, punto_en_trazo
    assert check_trazo(0) == (0.0, 0.0)
    assert check_trazo(1) == (1.0, 1.0)
    arco, tilde = check_trazo(0.2)
    assert 0 < arco < 1 and tilde == 0
    arco2, tilde2 = check_trazo(0.8)
    assert arco2 == 1.0 and 0 < tilde2 < 1
    pts = check_puntos(0, 0, 10)
    assert len(pts) == 3
    assert punto_en_trazo(pts, 0) == pts[0]
    assert punto_en_trazo(pts, 1) == pts[2]
    mid = punto_en_trazo(pts, 0.5)
    assert mid != pts[0] and mid != pts[2]


def test_barras_escalonadas_reloj_falso():
    from flow_lexa.motion import progreso_barras
    n = 7
    cero = progreso_barras(n, 0)
    assert cero == [0.0] * n
    uno = progreso_barras(n, 1)
    assert all(abs(x - 1.0) < 1e-9 for x in uno)
    mid = progreso_barras(n, 0.35)
    assert len(mid) == 7
    # la primera arranca antes que la última
    assert mid[0] > mid[-1]
    assert mid[-1] >= 0
    red = progreso_barras(n, 0, reducir=True)
    assert red == [1.0] * n


def test_pila_avisos_se_apilan_sin_taparse():
    from flow_lexa.motion import (
        AVISO_ALTO, TOAST_IN_MS, TOAST_OUT_MS, PilaAvisos,
    )
    pila = PilaAvisos(alto=AVISO_ALTO, gap=8, max_n=4)
    pila.empujar("Copiado", ahora_ms=0, check=True)
    pila.empujar("Borrado · Deshacer", ahora_ms=40, con_deshacer=True, dura_ms=8000)
    # todavía entrando: hay dos
    early = pila.tick(80)
    assert len(early) == 2
    # ya asentados
    frames = pila.tick(TOAST_IN_MS + 40)
    assert len(frames) == 2
    ys = sorted(f["y"] for f in frames)
    assert ys[1] - ys[0] >= AVISO_ALTO - 0.01
    assert all(f["opacity"] > 0.99 for f in frames)
    # el nuevo queda abajo (y menor)
    por_id = {f["id"]: f for f in frames}
    nuevo = [x for x in pila.items if x["texto"].startswith("Borrado")][0]
    viejo = [x for x in pila.items if x["texto"] == "Copiado"][0]
    assert por_id[nuevo["id"]]["y"] < por_id[viejo["id"]]["y"]
    # salida: a TOAST_OUT_MS desaparece
    pila.quitar(nuevo["id"], ahora_ms=400)
    still = pila.tick(400)
    assert any(f["id"] == nuevo["id"] for f in still)
    gone = pila.tick(400 + TOAST_OUT_MS)
    assert all(f["id"] != nuevo["id"] for f in gone)
    # tope de 4 vivos
    pila2 = PilaAvisos(alto=AVISO_ALTO, gap=8, max_n=4)
    for i in range(6):
        pila2.empujar(f"n{i}", ahora_ms=i * 10, dura_ms=8000)
    packed = pila2.tick(60)
    vivos = [f for f in packed if f["opacity"] > 0.5]
    assert len(vivos) <= 4
    settled = pila2.tick(60 + TOAST_OUT_MS)
    assert len(settled) == 4
    ys = sorted(f["y"] for f in settled)
    assert ys[1] - ys[0] >= AVISO_ALTO - 0.01


def test_reducir_movimiento_salta_al_final():
    from flow_lexa.motion import (
        anillo_arco, contar, debe_animar, progreso, progreso_barras,
        pulso_opacidad, transicion_stack, PilaAvisos,
    )
    assert debe_animar(reducir=True, gtk_anim=True, visible=True) is False
    assert debe_animar(reducir=False, gtk_anim=False, visible=True) is False
    assert debe_animar(reducir=False, gtk_anim=True, visible=False) is False
    assert debe_animar(reducir=False, gtk_anim=True, visible=True) is True
    assert progreso(0, 400, reducir=True) == 1
    assert contar(88, 0, reducir=True) == 88
    assert progreso_barras(3, 0, reducir=True) == [1.0, 1.0, 1.0]
    assert pulso_opacidad(0, reducir=True) == 1.0
    a0, s0 = anillo_arco(0, reducir=True)
    a1, s1 = anillo_arco(500, reducir=True)
    assert (a0, s0) == (a1, s1)
    kind, ms = transicion_stack("inicio", "grabaciones", reducir=True)
    assert kind == "none" and ms == 0
    pila = PilaAvisos()
    pila.empujar("Copiado", ahora_ms=0)
    pila.empujar("Borrado · Deshacer", ahora_ms=0, con_deshacer=True)
    frames = pila.tick(0, reducir=True)
    assert len(frames) == 2
    assert all(f["opacity"] == 1 for f in frames)
    ys = sorted(f["y"] for f in frames)
    assert ys[1] - ys[0] >= pila.alto - 0.01


def test_transicion_stack_vecinas_y_salto():
    from flow_lexa.motion import PAGINA_MS, PAGINAS_ORDEN, transicion_stack
    assert PAGINAS_ORDEN[0] == "inicio" and PAGINAS_ORDEN[1] == "lexa"
    a, d = transicion_stack("inicio", "lexa")
    assert a == "slide-left" and d == PAGINA_MS
    b, _ = transicion_stack("lexa", "inicio")
    assert b == "slide-right"
    vec, _ = transicion_stack("agenda", "grabaciones")
    assert vec == "slide-left"
    # salto de 2+ secciones = crossfade
    c, d2 = transicion_stack("inicio", "agenda")
    assert c == "crossfade" and d2 == PAGINA_MS
    salto, _ = transicion_stack("inicio", "grabaciones")
    assert salto == "crossfade"
    n, z = transicion_stack("inicio", "inicio")
    assert n == "none" and z == 0


def test_ajuste_reducir_movimiento_sqlite():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import ajustes
        assert ajustes.reducir_movimiento() is False
        ajustes.guardar("reducir_movimiento", "1")
        assert ajustes.reducir_movimiento() is True
        ajustes.guardar("reducir_movimiento", "0")
        assert ajustes.reducir_movimiento() is False
        os.environ["FLOW_LEXA_REDUCIR_MOVIMIENTO"] = "1"
        try:
            assert ajustes.reducir_movimiento() is True
        finally:
            os.environ.pop("FLOW_LEXA_REDUCIR_MOVIMIENTO", None)


def test_ui_motion_en_css_y_ventana():
    from flow_lexa import css, motion, papelera
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8") + (ROOT / "flow_lexa" / "textos.py").read_text(encoding="utf-8")
    srcp = (ROOT / "flow_lexa" / "pildora.py").read_text(encoding="utf-8")
    from flow_lexa import textos as tx
    assert tx.REDUCIR == "Reducir movimiento"
    assert "tx.REDUCIR" in src or "reducir_movimiento" in src
    assert "reducir_movimiento" in src
    assert "SLIDE_LEFT" in src and "CROSSFADE" in src
    assert "indicador-nav" in src
    assert "item-entra" in src
    assert "anillo" in src.lower() or "anillo_progreso" in src
    assert "timeout_add(papelera.UNDO_MS" in src
    assert "Borrado ·" in src
    assert "box.aviso-deshacer" in css.CSS
    assert "pulso-rojo" in css.CSS
    assert "pulso-rojo" in css.CSS_PILDORA
    # Sin sombra/lift de tarjetas: animaciones solo opacity/transform útiles
    assert "ease-out" in css.CSS or "200ms" in css.CSS
    assert "reducir-movimiento" in css.CSS
    assert "FADE_SLIDE" in src or "FADE_SLIDE_UP" in src
    assert "Revealer" in srcp or "FADE_SLIDE" in srcp or "CROSSFADE" in srcp
    assert motion.PAGINA_MS == 180
    assert papelera.UNDO_MS == 8000
    assert math.isclose(motion.ease_out_cubic(1), 1.0)
