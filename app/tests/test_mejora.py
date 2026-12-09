"""Mejoras del notetaker: responsable, plantillas, .ics, nota.md."""
import datetime
import json
import os
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


ICS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:Standup
DTSTART:20261024T120000
DTEND:20261024T123000
END:VEVENT
BEGIN:VEVENT
SUMMARY:Reunion con Ana
DTSTART:20261024T170000
DTEND:20261024T180000
END:VEVENT
END:VCALENDAR
"""


def test_parsea_tareas_con_responsable():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        d = resumen._parsear(json.dumps({
            "titulo": "Cierre",
            "resumen": "Tres oraciones. Dos. Tres.",
            "tareas": [
                {"texto": "Mandar papeles", "responsable": "yo"},
                {"texto": "Confirmar", "responsable": "Ana"},
                "Sin dueño",
            ],
            "decisiones": ["Martes 10"],
        }))
        assert d["ok"] is True
        assert d["tareas"][0] == {"texto": "Mandar papeles", "responsable": "Yo"}
        assert d["tareas"][1]["responsable"] == "Ana"
        assert d["tareas"][2] == {"texto": "Sin dueño", "responsable": ""}


def test_migra_llamadas_viejas_sin_perder():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        db = p["data"] / "flow-lexa.db"
        db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db))
        conn.executescript("""
            CREATE TABLE llamadas (
                id INTEGER PRIMARY KEY,
                titulo TEXT NOT NULL,
                fecha TEXT NOT NULL,
                duracion INTEGER NOT NULL DEFAULT 0,
                resumen TEXT NOT NULL DEFAULT '',
                decisiones TEXT NOT NULL DEFAULT '[]',
                transcripcion TEXT NOT NULL DEFAULT '[]',
                audio_yo TEXT,
                audio_otra TEXT
            );
            CREATE TABLE tareas_llamada (
                id INTEGER PRIMARY KEY,
                llamada_id INTEGER NOT NULL,
                texto TEXT NOT NULL,
                hecha INTEGER NOT NULL DEFAULT 0,
                orden INTEGER NOT NULL DEFAULT 0
            );
        """)
        conn.execute(
            "INSERT INTO llamadas (titulo, fecha, duracion, resumen) "
            "VALUES ('Vieja llamada', '2026-10-23T11:00:00', 120, 'Sigue ahí.')"
        )
        conn.execute(
            "INSERT INTO tareas_llamada (llamada_id, texto, hecha, orden) "
            "VALUES (1, 'Tarea vieja', 1, 0)"
        )
        conn.commit()
        conn.close()
        from flow_lexa import llamadas
        d = llamadas.obtener(1)
        assert d["titulo"] == "Vieja llamada"
        assert d["resumen"] == "Sigue ahí."
        assert d["plantilla"] == "reunion"
        assert d["tareas"][0]["texto"] == "Tarea vieja"
        assert d["tareas"][0]["hecha"] == 1
        assert d["tareas"][0]["responsable"] == ""


def test_plantillas_cambian_el_prompt():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        assert "reunion de trabajo" in resumen.reglas("reunion")
        assert "clase" in resumen.reglas("clase")
        assert "cliente" in resumen.reglas("cliente")
        assert "entrevista" in resumen.reglas("entrevista")
        assert resumen.reglas("clase") != resumen.reglas("reunion")
        assert resumen.clave_plantilla("Cliente/seguimiento") == "cliente"


def test_reresumir_respeta_tope_y_no_pisa():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from tests.test_fase2 import _uso_mes_sobre_presupuesto
        _uso_mes_sobre_presupuesto(p)
        os.environ["VOZ_GASTO"] = str(p["gasto"])
        from flow_lexa import llamadas
        lid = llamadas.guardar(
            titulo="Original",
            fecha="2026-10-24T17:30:00-04:00",
            duracion=60,
            resumen="Resumen original que debe quedar.",
            tareas=[{"texto": "Seguir", "responsable": "Yo"}],
            transcripcion=[{"t": 0, "marca": "00:00", "quien": "Yo", "texto": "hola"}],
            plantilla="reunion",
        )
        r = llamadas.re_resumir(lid, "clase")
        assert r["ok"] is False
        d = llamadas.obtener(lid)
        assert d["resumen"] == "Resumen original que debe quedar."
        assert d["titulo"] == "Original"
        assert d["tareas"][0]["texto"] == "Seguir"


def test_reresumir_detecta_tipo_y_plantilla():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        lid = llamadas.guardar(
            titulo="X",
            fecha="2026-10-24T17:30:00-04:00",
            duracion=10,
            resumen="viejo",
            transcripcion=[{
                "t": 0, "marca": "00:00", "quien": "Yo",
                "texto": "En la clase de hoy el profesor explicó el examen parcial",
            }],
            plantilla="reunion",
        )
        r = llamadas.re_resumir(lid)
        assert r["ok"] is True
        d = llamadas.obtener(lid)
        assert d["plantilla"] == "clase"
        assert d["tipo"] == "clase"
        assert d["resumen"] != "viejo"


def test_titulo_desde_ics_en_curso_o_cercano():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import calendario
        ics = Path(tmp) / "cal.ics"
        ics.write_text(ICS, encoding="utf-8")
        os.environ["FLOW_LEXA_ICS"] = str(ics)
        assert calendario.titulo_para("2026-10-24T17:30:00") == "Reunion con Ana"
        assert calendario.titulo_para("2026-10-24T12:10:00") == "Standup"
        cercano = calendario.titulo_para("2026-10-24T15:30:00")
        assert cercano == "Reunion con Ana"
        assert calendario.titulo_para("2026-10-24T08:00:00") is None


def test_sin_ics_queda_titulo_de_prueba():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        os.environ.pop("FLOW_LEXA_ICS", None)
        os.environ["FLOW_LEXA_MAX_SEG"] = "1"
        os.environ["FLOW_LEXA_RESUMIR_AUTO"] = "1"   # el título sale del resumen
        from flow_lexa import grabador, llamadas
        assert grabador.cmd_grabar() == 0
        d = llamadas.listar()[0]
        assert d["titulo"] == "Llamada de prueba"


def test_grabar_usa_titulo_del_ics():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        ahora = datetime.datetime.now().astimezone()
        start = (ahora - datetime.timedelta(minutes=10)).strftime("%Y%m%dT%H%M%S")
        end = (ahora + datetime.timedelta(minutes=50)).strftime("%Y%m%dT%H%M%S")
        ics = Path(tmp) / "cal.ics"
        ics.write_text(
            "BEGIN:VCALENDAR\nBEGIN:VEVENT\n"
            f"SUMMARY:Reunion con Ana\nDTSTART:{start}\nDTEND:{end}\n"
            "END:VEVENT\nEND:VCALENDAR\n",
            encoding="utf-8",
        )
        os.environ["FLOW_LEXA_ICS"] = str(ics)
        os.environ["FLOW_LEXA_MAX_SEG"] = "1"
        from flow_lexa import grabador, llamadas
        assert grabador.cmd_grabar() == 0
        d = llamadas.listar()[0]
        assert d["titulo"] == "Reunion con Ana"


def test_ics_rechaza_url():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ICS"] = "https://ejemplo.com/cal.ics"
        from flow_lexa import calendario
        assert calendario.ruta_ics() is None
        assert calendario.titulo_para("2026-10-24T17:30:00") is None


def test_resumen_solo_anthropic_aunque_pidan_otro():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_PROVEEDOR"] = "ollama"
        from flow_lexa import ajustes, resumen
        assert ajustes.proveedor() == ""  # sin IA elegida: ningún proveedor de fábrica
        d = resumen.resumir("texto", proveedor="ollama")
        assert d["ok"] is True
        assert d["titulo"] == "Llamada de prueba"
        assert not hasattr(resumen, "ollama_ok")


def test_nota_md_junto_al_audio_y_cerebro_sin_transcripcion():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas, transcribir
        carpeta = Path(tmp) / "llamadas" / "2026-10-24" / "173000"
        yo = carpeta / "yo.wav"
        otra = carpeta / "otra.wav"
        transcribir._wav_silencio(yo, 0.4)
        transcribir._wav_silencio(otra, 0.4)
        lid = llamadas.guardar(
            titulo="Seguimiento",
            fecha="2026-10-24T17:30:00-04:00",
            duracion=40,
            resumen="Hablamos del mes.",
            tareas=[{"texto": "Enviar PDF", "responsable": "Otra persona"}],
            transcripcion=[
                {"t": 1, "marca": "00:01", "quien": "Otra persona", "texto": "frase secreta xyz"},
            ],
            audio_yo=yo,
            audio_otra=otra,
            plantilla="cliente",
        )
        dest = llamadas.enviar_cerebro(lid)
        inbox = dest.read_text(encoding="utf-8")
        local = (carpeta / "nota.md").read_text(encoding="utf-8")
        assert "frase secreta xyz" not in inbox
        assert "Enviar PDF · Otra persona" in inbox
        assert "Hablamos del mes." in local
        assert "frase secreta xyz" in local
        assert "Enviar PDF · Otra persona" in local
        assert "## Transcripción" in local
        assert "## Transcripción" not in inbox


def test_ajustes_ics_y_proveedor():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ.pop("FLOW_LEXA_PROVEEDOR", None)
        os.environ.pop("FLOW_LEXA_ICS", None)
        from flow_lexa import ajustes, calendario
        assert ajustes.proveedor() == ""  # sin IA elegida: ningún proveedor de fábrica
        ajustes.guardar("resumen_proveedor", "anthropic")
        ajustes.guardar("ics_path", "/tmp/no-existe-flow-lexa.ics")
        assert ajustes.proveedor() == ""  # sin IA elegida: ningún proveedor de fábrica
        assert calendario.ruta_ics() == Path("/tmp/no-existe-flow-lexa.ics")
        assert calendario.titulo_para("2026-10-24T17:00:00") is None
