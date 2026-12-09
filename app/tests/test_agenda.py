"""Agenda, Hoy, tareas y recordatorios. Reloj falso, .ics de prueba, URL local.
Nunca red real, ni micrófono, ni configs vivas.
"""
import datetime
import json
import os
import stat
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402

TZ = ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 10, 24, 9, 0, tzinfo=TZ)

ICS_RRULE = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:daily-1
SUMMARY:Pildora
DTSTART;TZID=America/New_York:20261020T080000
DTEND;TZID=America/New_York:20261020T081500
RRULE:FREQ=DAILY;COUNT=10
EXDATE;TZID=America/New_York:20261024T080000
END:VEVENT
BEGIN:VEVENT
UID:weekly-1
SUMMARY:Standup
DTSTART;TZID=America/New_York:20261020T090000
DTEND;TZID=America/New_York:20261020T091500
RRULE:FREQ=WEEKLY;BYDAY=MO,WE,FR
LOCATION:Meet
END:VEVENT
BEGIN:VEVENT
UID:monthly-1
SUMMARY:Cierre
DTSTART;TZID=America/New_York:20260924T170000
DTEND;TZID=America/New_York:20260924T180000
RRULE:FREQ=MONTHLY;COUNT=4
END:VEVENT
BEGIN:VEVENT
UID:allday-1
SUMMARY:Viaje
DTSTART;VALUE=DATE:20261024
DTEND;VALUE=DATE:20261025
LOCATION:Denver
END:VEVENT
END:VCALENDAR
"""


def _ahora_fijo():
    return T0


def test_ics_rrule_zonas_todo_el_dia_y_exdate():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import calendario
        evs = calendario.parsear_ics(ICS_RRULE)
        desde = datetime.datetime(2026, 10, 24, 0, 0, tzinfo=TZ)
        hasta = desde + datetime.timedelta(days=1)
        occ = calendario.ocurrencias(evs, desde, hasta)
        titulos = [e["titulo"] for e in occ]
        assert "Pildora" not in titulos  # EXDATE del 24
        # 2026-10-24 es sábado: weekly MO,WE,FR no entra
        assert "Standup" not in titulos
        viaje = [e for e in occ if e["titulo"] == "Viaje"]
        assert len(viaje) == 1
        assert viaje[0]["todo_el_dia"] is True
        assert viaje[0]["lugar"] == "Denver"
        cierre = [e for e in occ if e["titulo"] == "Cierre"]
        assert len(cierre) == 1
        assert cierre[0]["start"].astimezone(TZ).hour == 17
        # lunes 26: standup sí
        lun = datetime.datetime(2026, 10, 26, 0, 0, tzinfo=TZ)
        occ2 = calendario.ocurrencias(evs, lun, lun + datetime.timedelta(days=1))
        assert "Standup" in [e["titulo"] for e in occ2]
        pild = [e for e in occ2 if e["titulo"] == "Pildora"]
        assert pild and pild[0]["start"].tzinfo is not None


def test_agenda_json_une_sin_duplicados():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        ics = Path(tmp) / "cal.ics"
        ics.write_text(
            "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Standup\n"
            "DTSTART;TZID=America/New_York:20261024T090000\n"
            "DTEND;TZID=America/New_York:20261024T091500\n"
            "LOCATION:Meet\nEND:VEVENT\nEND:VCALENDAR\n",
            encoding="utf-8",
        )
        os.environ["FLOW_LEXA_ICS"] = str(ics)
        js = p["data"] / "agenda.json"
        js.parent.mkdir(parents=True, exist_ok=True)
        js.write_text(json.dumps({
            "eventos": [
                {
                    "titulo": "Standup",
                    "inicio": "2026-10-24T09:00:00-04:00",
                    "fin": "2026-10-24T09:15:00-04:00",
                    "lugar": "Meet",
                },
                {
                    "titulo": "Café con Ana",
                    "inicio": "2026-10-24T10:30:00-04:00",
                    "fin": "2026-10-24T11:00:00-04:00",
                    "lugar": "Oficina",
                    "enlace": "https://meet.google.com/abc",
                },
            ]
        }), encoding="utf-8")
        os.environ["FLOW_LEXA_AGENDA_JSON"] = str(js)
        from flow_lexa import agenda
        evs = agenda.eventos_hoy(ahora=T0)
        tits = [e["titulo"] for e in evs]
        assert tits.count("Standup") == 1
        assert "Café con Ana" in tits
        cafe = [e for e in evs if e["titulo"] == "Café con Ana"][0]
        assert cafe["lugar"] == "Oficina"
        assert "en" in agenda.en_cuanto(cafe["start"], ahora=T0)


def test_url_secreta_https_y_servidor_local():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import agenda
        assert agenda.url_permitida("https://calendar.google.com/calendar/ical/x/basic.ics")
        assert not agenda.url_permitida("http://calendar.google.com/x.ics")
        assert not agenda.url_permitida("https://evil.example/cal.ics")
        assert agenda.url_permitida("http://127.0.0.1:9/x.ics")  # test

        class H(BaseHTTPRequestHandler):
            def log_message(self, *_a, **_k):
                pass

            def do_GET(self):
                raw = ICS_RRULE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/calendar")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        url = f"http://127.0.0.1:{httpd.server_address[1]}/basic.ics"
        try:
            agenda.guardar_url_secreta(url)
            dest = agenda.ics_url_path()
            assert dest.is_file()
            assert stat.S_IMODE(dest.stat().st_mode) == 0o600
            assert dest.read_text(encoding="utf-8") == url
            texto = agenda.refrescar_url(forzar=True)
            assert "Viaje" in texto
            cache = agenda.cache_ics_path()
            assert cache.is_file()
            assert stat.S_IMODE(cache.stat().st_mode) == 0o600
            httpd.shutdown()
            # sin internet: cache
            texto2 = agenda.refrescar_url(forzar=True)
            assert "Viaje" in texto2
        finally:
            try:
                httpd.shutdown()
            except Exception:
                pass
        src = (ROOT / "flow_lexa" / "agenda.py").read_text(encoding="utf-8")
        assert "print(url" not in src
        assert "print(u)" not in src.lower()


def test_hoy_texto_inbox_tareas_gasto():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        cerebro = p["cerebro"]
        cerebro.mkdir(parents=True, exist_ok=True)
        (cerebro / "2026-10-24-compra.md").write_text("# Comprar leche\n\ncuerpo secreto\n", encoding="utf-8")
        (cerebro / "vieja.md").write_text("# Nota vieja\n", encoding="utf-8")
        vieja = cerebro / "vieja.md"
        old = datetime.datetime(2026, 10, 1).timestamp()
        os.utime(vieja, (old, old))
        p["gasto_log"].write_text(json.dumps({
            "fecha": "2026-10-23", "usd": 0.04,
        }) + "\n", encoding="utf-8")
        from flow_lexa import hoy as hoy_mod, llamadas, tareas
        llamadas.guardar(
            titulo="Cierre",
            fecha="2026-10-24T08:00:00",
            duracion=60,
            tareas=[{"texto": "Mandar informe", "hecha": 0, "responsable": "Yo"}],
        )
        tareas.crear("Llamar a Ana", vencimiento="2026-10-23", prioridad="alta", recordar=False)
        d = hoy_mod.armar(ahora=T0, cerebro=cerebro)
        assert d["saludo"] == "Buenos días"
        textos = [t["texto"] for t in d["tareas"]]
        assert "Mandar informe" in textos
        assert "Llamar a Ana" in textos
        inb = [n["titulo"] for n in d["inbox"]]
        assert "Comprar leche" in inb
        assert "Nota vieja" not in inb
        assert abs(d["gasto_ayer"]["usd"] - 0.04) < 1e-9
        txt = hoy_mod.como_texto(d)
        assert "Buenos días" in txt
        assert "Comprar leche" in txt
        assert "cuerpo secreto" not in txt
        assert "Ayer gastaste" in txt
        from flow_lexa.app import main
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            assert main(["hoy"]) == 0
        assert "Buenos días" in buf.getvalue()


def test_tareas_unificadas_filtros_papelera():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        from flow_lexa import llamadas, papelera, tareas
        llamadas.guardar(
            titulo="Clase",
            fecha="2026-10-24T10:00:00",
            duracion=30,
            tareas=[{"texto": "Estudiar", "hecha": 0, "responsable": "Yo"}],
        )
        tid = tareas.crear("Comprar", vencimiento="2026-10-24", prioridad="alta", responsable="Yo", recordar=False)
        tareas.crear("Futuro", vencimiento="2026-11-02", recordar=False)
        hoy_l = tareas.listar("hoy")
        textos = [t["texto"] for t in hoy_l]
        assert "Comprar" in textos
        assert "Estudiar" in textos
        assert "Futuro" not in textos
        prox = [t["texto"] for t in tareas.listar("proximas")]
        assert "Futuro" in prox
        assert "Comprar" not in prox
        uid = f"t:{tid}"
        assert tareas.marcar(uid, True)
        hechas = [t["texto"] for t in tareas.listar("hechas")]
        assert "Comprar" in hechas
        tareas.crear("Tirar esto", recordar=False)
        uid2 = [t["uid"] for t in tareas.listar("hoy") if t["texto"] == "Tirar esto"][0]
        pid = tareas.borrar(uid2)
        assert pid
        assert all(t["texto"] != "Tirar esto" for t in tareas.listar("hoy"))
        items = papelera.listar()
        assert any(i["tipo"] == "tarea" and "Tirar" in i["titulo"] for i in items)
        papelera.restaurar(pid)
        assert any(t["texto"] == "Tirar esto" for t in tareas.listar("hoy"))


def test_recordatorios_cli_reloj_falso_perdidos_tick():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        os.environ["FLOW_LEXA_AVISOS_AUTO"] = "1"   # el disparo está apagado por defecto; el test lo pide él
        from flow_lexa import recordatorios, tareas
        recordatorios.set_reloj(_ahora_fijo)
        vistos = []

        def fake_aviso(texto, rid):
            vistos.append((texto, rid))
            return "listo"

        recordatorios.set_avisar(fake_aviso)
        try:
            texto, cuando = recordatorios.parsear_cli(["tomar agua", "--en", "30m"], ahora_dt=T0)
            assert texto == "tomar agua"
            assert cuando == T0 + datetime.timedelta(minutes=30)
            t2, c2 = recordatorios.parsear_cli(["x", "--a", "15:30"], ahora_dt=T0)
            assert c2.hour == 15 and c2.minute == 30
            t3, c3 = recordatorios.parsear_cli(
                ["reunion", "--el", "2026-11-02", "09:00"], ahora_dt=T0
            )
            assert c3.date() == datetime.date(2026, 11, 2)
            assert c3.hour == 9
            rid = recordatorios.crear("ya pasó", T0 - datetime.timedelta(hours=2), origen="cli")
            perd = recordatorios.perdidos(ahora_dt=T0)
            assert any(x["id"] == rid for x in perd)
            assert "perdiste 1 recordatorio" == recordatorios.frase_perdidos(1)
            assert "perdiste 2 recordatorios" == recordatorios.frase_perdidos(2)
            rid2 = recordatorios.crear("sonar", T0 - datetime.timedelta(seconds=5))
            hechos = recordatorios.tick(ahora_dt=T0)
            assert any(h["id"] == rid2 for h in hechos)
            assert recordatorios.obtener(rid2)["estado"] == "listo"
            assert vistos
            tid = tareas.crear("Con aviso", vencimiento="2026-10-24T18:00:00-04:00", recordar=True)
            recs = recordatorios.listar(estados=("pendiente",))
            assert any(r.get("tarea_id") == tid for r in recs)
            from flow_lexa.app import main
            rc = main(["recordar", "cafe", "--en", "10m"])
            assert rc == 0
        finally:
            recordatorios.set_reloj(None)
            recordatorios.set_avisar(None)


def test_background_once_y_ui_paginas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_BG_ONCE"] = "1"
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        from flow_lexa.app import main, USO
        from flow_lexa import recordatorios
        recordatorios.set_avisar(lambda *_a: "ok")
        try:
            assert main(["--background"]) == 0
        finally:
            recordatorios.set_avisar(None)
            os.environ.pop("FLOW_LEXA_BG_ONCE", None)
        assert "--background" in USO
        assert "hoy" in USO
        assert "recordar" in USO
        src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
        from flow_lexa import textos as tx
        assert "_tarjeta_hoy" in src
        assert tx.HOY_LEER == "Leer en voz alta"
        vis = " ".join(tx.valores_visibles()).lower()
        assert "dirección secreta" in vis or "secreta" in vis
        assert tx.MOSTRAR == "Mostrar" and tx.OCULTAR == "Ocultar"
        assert tx.REC_SONIDO == "Sonido"
        from flow_lexa.motion import PAGINAS_ORDEN
        assert PAGINAS_ORDEN.index("agenda") < PAGINAS_ORDEN.index("grabaciones")
        assert "tareas" not in PAGINAS_ORDEN
        assert "llamadas" not in PAGINAS_ORDEN
        assert "notas" not in PAGINAS_ORDEN
        auto_sh = (ROOT / "install.sh").read_text(encoding="utf-8")
        assert "flow-lexa --background" in auto_sh
        doc = (ROOT / "docs" / "agenda-json.md").read_text(encoding="utf-8")
        assert "inicio" in doc and "ISO 8601" in doc
        from flow_lexa import css
        assert "tarjeta-hoy" in css.CSS
        assert "en-min" in css.CSS


def test_link_ical_outlook_icloud_webcal():
    entorno_falso(tempfile.mkdtemp())
    os.environ["FLOW_LEXA_ICS_HOSTS"] = ""
    from flow_lexa import agenda
    assert agenda.url_permitida("https://outlook.office365.com/owa/calendar/x/reachcalendar.ics")
    assert agenda.url_permitida("webcal://p42-caldav.icloud.com/published/2/abc")
    assert agenda.normalizar_url("webcal://p42-caldav.icloud.com/x") == "https://p42-caldav.icloud.com/x"
    assert not agenda.url_permitida("https://evil-icloud.com.attacker.net/x")
    assert not agenda.url_permitida("https://xicloud.com/x")
    assert not agenda.url_permitida("http://calendar.google.com/x")
