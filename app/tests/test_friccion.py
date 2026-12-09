"""Fricción: píldora (umbral, magnetismo, monitor), colores, agrupado, estados.
Fakes. Nunca micrófono real ni config de hyprwhspr.
"""
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


def test_pildora_umbral_clic_vs_arrastre():
    from flow_lexa.pildora import DRAG_UMBRAL, es_arrastre
    assert DRAG_UMBRAL == 4
    assert es_arrastre(0, 0) is False
    assert es_arrastre(3, 0) is False
    assert es_arrastre(0, 3) is False
    assert es_arrastre(4, 0) is True
    assert es_arrastre(0, 4) is True
    assert es_arrastre(3, 3) is True
    assert es_arrastre(-4, 0) is True
    assert es_arrastre(2.9, 0, umbral=4) is False


def test_pildora_magnetismo_bordes_esquinas_centro():
    from flow_lexa.pildora import magnetismo, posicion_default, SNAP_UMBRAL
    assert SNAP_UMBRAL == 24
    mon_w, mon_h, pw, ph = 1920, 1080, 420, 72
    # lejos: no pega
    x, y = magnetismo(500, 400, mon_w, mon_h, pw, ph)
    assert (x, y) == (500, 400)
    # borde izquierdo / derecho / arriba / abajo
    assert magnetismo(20, 200, mon_w, mon_h, pw, ph)[0] == 0
    assert magnetismo(1920 - 420 - 10, 200, mon_w, mon_h, pw, ph)[0] == 1920 - 420
    assert magnetismo(500, 10, mon_w, mon_h, pw, ph)[1] == 0
    assert magnetismo(500, 1080 - 72 - 10, mon_w, mon_h, pw, ph)[1] == 1080 - 72
    # esquina
    cx, cy = magnetismo(8, 8, mon_w, mon_h, pw, ph)
    assert (cx, cy) == (0, 0)
    # centro inferior
    dx, dy = posicion_default(mon_w, mon_h, pw, ph)
    sx, sy = magnetismo(dx + 12, dy + 8, mon_w, mon_h, pw, ph)
    assert (sx, sy) == (dx, dy)
    # fuera de umbral del centro: no pega al centro
    farx, fary = magnetismo(dx + 80, dy, mon_w, mon_h, pw, ph)
    assert farx != dx


def test_pildora_posicion_por_monitor():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import pildora, ajustes
        pildora.guardar_posicion(10, 20, monitor_id="DP-1")
        pildora.guardar_posicion(30, 40, monitor_id="HDMI-A-1")
        assert pildora.leer_posicion("DP-1") == (10, 20)
        assert pildora.leer_posicion("HDMI-A-1") == (30, 40)
        assert ajustes.leer("pildora_pos_DP-1") == "10,20"
        # fallback global sigue existiendo (último guardado)
        assert pildora.leer_posicion() == (30, 40)
        # monitor sin dato propio usa el global
        assert pildora.leer_posicion("eDP-1") == (30, 40)


def test_colores_estables_por_hablante_y_contraste():
    from flow_lexa.hablantes import (
        PALETA, YO_FG, OTRA_FG, color_hablante, contraste, indice_hablante,
    )
    assert color_hablante("Yo")["fg"] == YO_FG == "#2A2145"
    assert color_hablante("Otra persona")["fg"] == OTRA_FG == "#4b7b63"
    assert indice_hablante("Yo") == 0
    assert indice_hablante("vos") == 0
    assert indice_hablante("Otra persona") == 1
    assert indice_hablante("Otra persona 2") == 2
    assert indice_hablante("Otra persona 3") == 3
    a = color_hablante("Ana")
    b = color_hablante("ana")
    c = color_hablante("Ana")
    assert a["indice"] == b["indice"]
    assert a["fg"] == b["fg"]
    assert a["indice"] != 0 and a["indice"] != 1
    # mismo nombre, siempre; distintos nombres no tienen por qué coincidir
    assert color_hablante("Ana")["fg"] == color_hablante("Ana")["fg"]
    for i, (fg, bg) in enumerate(PALETA):
        assert contraste(fg, bg) >= 4.5, (i, fg, bg, contraste(fg, bg))
        assert contraste("#1d1d1f", bg) >= 4.5


def test_agrupar_intervenciones_consecutivas():
    from flow_lexa.hablantes import agrupar_intervenciones, transcripcion_md, transcripcion_plana
    segs = [
        {"t": 1, "marca": "00:01", "quien": "Yo", "texto": "hola"},
        {"t": 2, "marca": "00:02", "quien": "Yo", "texto": "¿todo bien?"},
        {"t": 5, "marca": "00:05", "quien": "Otra persona", "texto": "sí"},
        {"t": 8, "marca": "00:08", "quien": "Otra persona 2", "texto": "yo también"},
        {"t": 9, "marca": "00:09", "quien": "Otra persona 2", "texto": "gracias"},
        {"t": 12, "marca": "00:12", "quien": "Yo", "texto": "joya"},
    ]
    g = agrupar_intervenciones(segs)
    assert [x["quien"] for x in g] == ["Yo", "Otra persona", "Otra persona 2", "Yo"]
    assert g[0]["texto"] == "hola ¿todo bien?"
    assert g[0]["marca"] == "00:01"
    assert g[2]["texto"] == "yo también gracias"
    md = transcripcion_md(segs)
    assert "**Yo:** hola ¿todo bien?" in md
    assert "**Otra persona:** sí" in md
    assert "**Otra persona 2:** yo también gracias" in md
    assert "#" not in md.split("**Yo:**")[0]  # sin colores hex
    plano = transcripcion_plana(segs)
    assert "00:01 Yo:" in plano
    assert "joya" in plano


def test_estados_procesamiento_llamada():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        lid = llamadas.guardar(
            titulo="Llamada",
            fecha="2026-10-24T11:00:00-04:00",
            duracion=12,
            estado="transcribiendo",
        )
        d = llamadas.obtener(lid)
        assert d["estado"] == "transcribiendo"
        assert d["subtitulo"] == "Transcribiendo…"
        assert llamadas.en_proceso()[0]["id"] == lid
        segs = [
            {"t": 0, "marca": "00:00", "quien": "Yo", "texto": "hola"},
            {"t": 2, "marca": "00:02", "quien": "Otra persona", "texto": "chau"},
        ]
        assert llamadas.actualizar_resumen(lid, transcripcion=segs, estado="resumiendo")
        d2 = llamadas.obtener(lid)
        assert d2["estado"] == "resumiendo"
        assert d2["subtitulo"] == "Lexa está resumiendo…"
        assert d2["transcripcion"][0]["quien"] == "Yo"
        assert llamadas.actualizar_resumen(
            lid, titulo="Reunión", resumen="Cierre.",
            tareas=[{"texto": "Mandar", "responsable": "Yo"}],
            estado="",
        )
        d3 = llamadas.obtener(lid)
        assert d3["estado"] == ""
        assert d3["titulo"] == "Reunión"
        assert d3["resumen"] == "Cierre."
        assert llamadas.en_proceso() == []


def test_procesar_deja_llamada_lista_sin_estado():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import grabador, llamadas, transcribir
        yo = Path(tmp) / "yo.wav"
        otra = Path(tmp) / "otra.wav"
        transcribir._wav_silencio(yo, 0.4)
        transcribir._wav_tono(otra, 0.4)
        lid = grabador._procesar({
            "yo": yo, "otra": otra,
            "inicio_iso": "2026-10-24T11:20:00-04:00",
            "duracion": 1,
        })
        d = llamadas.obtener(lid)
        assert d["estado"] == ""
        assert d["transcripcion"]
        assert d["id"] == lid
        db = p["data"] / "flow-lexa.db"
        assert db.is_file()


def test_nota_md_negrita_sin_colores():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, transcribir
        yo = Path(tmp) / "audio" / "yo.wav"
        transcribir._wav_silencio(yo, 0.2)
        lid = llamadas.guardar(
            titulo="Tres voces",
            fecha="2026-10-24T11:00:00-04:00",
            duracion=20,
            resumen="Hablaron tres.",
            transcripcion=[
                {"t": 0, "marca": "00:00", "quien": "Yo", "texto": "hola"},
                {"t": 2, "marca": "00:02", "quien": "Otra persona", "texto": "qué tal"},
                {"t": 4, "marca": "00:04", "quien": "Otra persona 2", "texto": "buenas"},
            ],
            audio_yo=yo,
        )
        md = llamadas.nota_completa(lid)
        assert "**Yo:** hola" in md
        assert "**Otra persona:** qué tal" in md
        assert "**Otra persona 2:** buenas" in md
        assert "#2A2145" not in md
        assert "#4b7b63" not in md


def test_friccion_ui_teclado_cursor_y_confirmacion():
    from flow_lexa import css, pildora
    from flow_lexa import textos as tx
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "BUSCA_MS" in src
    assert "timeout_add(BUSCA_MS" in src
    assert "ventana_w" in src
    assert "activate" in src
    assert "_dialogo_borrar" in src
    assert "_confirmar_borrar_snip" in src
    assert "tx.TRANSCRIBIENDO" in src and "Transcribiendo…" in tx.TRANSCRIBIENDO
    assert "tx.RESUMIENDO" in src or "Resumiendo…" in src
    assert "set_cursor_from_name" in src
    assert "error_humano" in src
    assert "button.boton-vidrio:active" in css.CSS
    assert "button.boton-principal:active" in css.CSS
    assert "button.boton-principal:disabled" in css.CSS
    assert "barra-habla" in css.CSS
    assert "#2A2145" in css.CSS
    assert "#4b7b63" in css.CSS
    assert "grab" in (ROOT / "flow_lexa" / "pildora.py").read_text(encoding="utf-8")
    assert "grabbing" in (ROOT / "flow_lexa" / "pildora.py").read_text(encoding="utf-8")
    assert "boton-esconder:hover" in pildora.CSS
    assert "boton-detener:active" in pildora.CSS
    assert pildora.HIT_MIN >= 36
    assert "min-width: 36px" in pildora.CSS or "min-width: 38px" in pildora.CSS or "min-width: 43px" in pildora.CSS
    assert "GestureDrag" in (ROOT / "flow_lexa" / "pildora.py").read_text(encoding="utf-8")
    srcp = (ROOT / "flow_lexa" / "pildora.py").read_text(encoding="utf-8")
    assert "cursorpos" in srcp
    assert "aplicar_posicion" in srcp
    assert "Edge.TOP" in srcp and "Edge.LEFT" in srcp


def test_error_humano_sin_traceback():
    from flow_lexa.util import error_humano
    assert "traceback" not in error_humano("Traceback (most recent call last):\n File \"x.py\"").lower()
    assert "espacio" in error_humano("ENOSPC: no space left").lower() or "disco" in error_humano("ENOSPC").lower()
    msg = error_humano("IntegrityError UNIQUE constraint failed")
    assert "traceback" not in msg.lower()
    assert len(msg) < 160
