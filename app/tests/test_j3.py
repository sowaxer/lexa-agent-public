"""Tanda J3: exportar, transcripción, plantillas, cerebro, CLI JSON, ICS.
Fakes y rutas temporales. Nunca ~/cerebro, ~/Documents, mic, red ni configs reales.
"""
import datetime
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso, _home_login  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


def _llamada(tmp_p, **kw):
    from flow_lexa import llamadas
    base = dict(
        titulo="Reunión con Ana",
        fecha="2026-10-24T17:30:00-04:00",
        duracion=34 * 60,
        resumen="Cierre del mes y próximos pasos.",
        tareas=[{"texto": "Entregar documentos", "responsable": "Yo"}],
        decisiones=["Reunión el martes"],
        transcripcion=[
            {"t": 12, "marca": "00:12", "quien": "Otra persona", "texto": "¿viste el cierre?"},
            {"t": 18, "marca": "00:18", "quien": "Yo", "texto": "sí, lo mando mañana"},
            {"t": 40, "marca": "00:40", "quien": "Yo", "texto": "y después el mail"},
        ],
        plantilla="reunion",
    )
    base.update(kw)
    return llamadas.guardar(**base)


def test_exportar_pdf_md_txt_sin_pisar_ni_documents_real():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import exportar, paths
        lid = _llamada(p)
        r = exportar.exportar_llamada(lid, formato="md")
        assert r["ok"]
        dest = r["path"]
        assert dest.parent == p["documentos"]
        txt = dest.read_text(encoding="utf-8")
        assert "Cierre del mes" in txt
        assert "Entregar documentos" in txt
        assert "¿viste el cierre?" in txt
        r2 = exportar.exportar_llamada(lid, formato="md")
        assert r2["path"] != dest
        assert " (2)" in r2["path"].name
        r3 = exportar.exportar_llamada(lid, formato="txt")
        assert r3["path"].suffix == ".txt"
        r4 = exportar.exportar_llamada(lid, formato="pdf")
        assert r4["ok"]
        pdf = r4["path"]
        assert pdf.suffix == ".pdf"
        assert pdf.read_bytes()[:4] == b"%PDF"
        real = _home_login() / "Documents"
        assert paths.es_ruta_real_protegida(real)
        try:
            exportar.exportar_llamada(lid, formato="md", dest_dir=real)
            raise AssertionError("no debía escribir en Documents real")
        except RuntimeError:
            pass


def test_exportar_dictados_hoy_y_seleccion():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import exportar
        ents = [
            {"fecha": "2026-10-24T09:00:00", "app": "kitty", "texto": "abrí gmail", "_i": 0},
            {"fecha": "2026-10-23T09:00:00", "app": "x", "texto": "ayer", "_i": 1},
        ]
        r = exportar.exportar_dictados(ents[:1], formato="md", titulo="Dictados de hoy")
        assert r["ok"]
        body = r["path"].read_text(encoding="utf-8")
        assert "abrí gmail" in body
        assert "ayer" not in body


def test_busca_transcripcion_y_marca():
    from flow_lexa import hablantes
    texto = "¿viste el cierre? sí, lo mando mañana"
    hits = hablantes.coincidencias(texto, "cierre")
    assert hits == [(10, 16)] or hits[0][1] - hits[0][0] == 6
    assert hablantes.siguiente_hit(hits, None, 1) == 0
    grupos = [
        {"marca": "00:12", "texto": "a"},
        {"marca": "00:40", "texto": "b"},
    ]
    assert hablantes.indice_marca(grupos, "00:40") == 1
    assert hablantes.indice_marca(grupos, "0:12") == 0


def test_plantilla_propia_y_tareas_con_responsable():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        clave = resumen.guardar_plantilla_propia(
            "Follow-ups",
            "Listá pendientes con responsable.",
        )
        assert clave.startswith("propia-")
        r = resumen.reglas(clave)
        assert "tareas" in r
        assert "responsable" in r
        assert "Listá pendientes" in r
        assert resumen.ayuda_plantilla("reunion").startswith("Acuerdos")
        assert any(x[0] == "personalizada" for x in resumen.menu_plantillas())
        assert resumen.etiqueta_plantilla(clave) == "Follow-ups"


def test_cerebro_actualiza_mismo_archivo_y_quitar_papelera():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas, papelera
        lid = _llamada(p)
        dest = llamadas.enviar_cerebro(lid)
        assert dest is not None
        assert dest.parent == p["cerebro"] / "Inbox"
        assert dest.is_file()
        est = llamadas.estado_cerebro(lid)
        assert est["enviado"] is True
        assert est["path"] == dest
        dest.write_text("# viejo\n", encoding="utf-8")
        dest2 = llamadas.enviar_cerebro(lid, actualizar=True)
        assert dest2 == dest
        assert "Cierre del mes" in dest.read_text(encoding="utf-8")
        assert "¿viste" not in dest.read_text(encoding="utf-8")
        pid = llamadas.quitar_cerebro(lid)
        assert pid
        assert not dest.exists()
        assert llamadas.estado_cerebro(lid)["enviado"] is False
        items = papelera.listar()
        assert any(i["tipo"] == "nota" for i in items)
        dest.unlink(missing_ok=True)
        # archivo desaparecido → estado limpio
        lid2 = _llamada(p, titulo="Otra")
        d2 = llamadas.enviar_cerebro(lid2)
        d2.unlink()
        est2 = llamadas.estado_cerebro(lid2)
        assert est2["enviado"] is False


def test_cerebro_nunca_fuera_de_inbox():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas
        lid = _llamada(p)
        afuera = Path(tmp) / "afuera"
        afuera.mkdir()
        dest = llamadas.enviar_cerebro(lid, dest=afuera)
        assert dest is not None
        assert dest.parent == p["cerebro"] / "Inbox"
        assert dest.parent.name == "Inbox"


def test_cli_tareas_agenda_hoy_ics_cal_event():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa.app import main
        from flow_lexa import tareas, cli
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tarea", "Llamar al dentista", "--vence", "2026-10-28",
                       "--resp", "Yo", "--prioridad", "alta"])
        assert rc == 0
        uid = buf.getvalue().strip()
        assert uid.startswith("t:")
        tid = int(uid.split(":")[1])
        d = tareas.obtener(tid)
        assert d["texto"] == "Llamar al dentista"
        assert d["prioridad"] == "p1"
        assert str(d["vencimiento"]).startswith("2026-10-28")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tarea", "--id", uid, "--cal-event", "evt_abc"])
        assert rc == 0
        assert tareas.obtener(tid)["calendar_event_id"] == "evt_abc"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tareas", "--json", "--pendientes"])
        assert rc == 0
        data = json.loads(buf.getvalue())
        assert any(x["uid"] == uid for x in data)
        assert any(x.get("calendar_event_id") == "evt_abc" for x in data)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tareas", "--json", "--hoy"])
        assert rc == 0
        json.loads(buf.getvalue())
        ics = Path(tmp) / "tareas.ics"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tareas", "--exportar-ics", str(ics)])
        assert rc == 0
        ics_txt = ics.read_text(encoding="utf-8")
        assert "BEGIN:VTODO" in ics_txt
        assert "BEGIN:VEVENT" in ics_txt
        assert "Llamar al dentista" in ics_txt
        assert "evt_abc" in ics_txt
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tarea", "--hecha", uid])
        assert rc == 0
        assert tareas.obtener(tid)["hecha"] == 1
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tarea", "x"])
        uid2 = buf.getvalue().strip()
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["tarea", "--borrar", uid2])
        assert rc == 0
        assert tareas.obtener(int(uid2.split(":")[1])) is None
        evs = {
            "eventos": [{
                "titulo": "Standup",
                "inicio": "2026-10-24T09:00:00-04:00",
                "fin": "2026-10-24T09:15:00-04:00",
                "lugar": "Meet",
                "enlace": "https://meet.google.com/xxx",
            }]
        }
        src = Path(tmp) / "ag.json"
        src.write_text(json.dumps(evs), encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["agenda", "--importar", str(src)])
        assert rc == 0
        dest = Path(buf.getvalue().strip())
        assert dest.is_file()
        assert dest.stat().st_mode & 0o077 == 0
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["agenda", "--json"])
        assert rc == 0
        ag = json.loads(buf.getvalue())
        assert any(e["titulo"] == "Standup" for e in ag)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["hoy", "--json"])
        assert rc == 0
        hoy = json.loads(buf.getvalue())
        assert "saludo" in hoy
        assert "tareas" in hoy
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--ayuda-claude"])
        assert rc == 0
        ayuda = buf.getvalue()
        assert "tareas --json" in ayuda
        assert ayuda.count("\n") < 60
        from flow_lexa.app import USO
        assert "tareas" in USO
        assert "--ayuda-cli" in USO


def test_ui_j3_textos_y_popover_limpio():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8") + (ROOT / "flow_lexa" / "textos.py").read_text(encoding="utf-8")
    assert "tx.NOTAS_RESUMIR" in src or "Resumir con Lexa" in src
    assert "Re-resumir" not in src
    assert "tx.NOTAS_RERESUMIR" in src or "Volver a resumir" in src
    assert "Lexa está resumiendo…" in src
    assert "Enviado a Obsidian" in src
    assert "Actualizar nota" in src or "tx.NOTAS_MENU_ACTUALIZAR" in src
    assert "Quitar de Obsidian" in src or "tx.NOTAS_MENU_QUITAR" in src
    assert "Guardar como" in src or "tx.NOTAS_MENU_GUARDAR" in src
    from flow_lexa import textos as tx
    assert tx.NOTAS_RESUMIR == "Resumir con Lexa"
    assert tx.NOTAS_RERESUMIR == "Volver a resumir"
    assert "Ctrl+F" in src
    assert "Confirmar antes de enviar a Obsidian" in src
    from flow_lexa import css
    assert "popover > contents" in css.CSS
    assert "background: transparent" in css.CSS
    docs = (ROOT / "docs" / "claude-code.md").read_text(encoding="utf-8")
    assert docs.count("\n") < 60
    assert "calendar_event_id" in docs


def test_ajustes_confirmar_cerebro_default_on():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import ajustes
        assert ajustes.confirmar_cerebro() is True
        ajustes.guardar("confirmar_cerebro", "0")
        assert ajustes.confirmar_cerebro() is False
