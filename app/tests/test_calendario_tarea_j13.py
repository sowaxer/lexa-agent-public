"""J13 (versión chica): tarea con hora -> evento de Google Calendar. Todo mockeado."""
import datetime
import io
import json
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


class _Falso:
    """Cambia gcal.logueado / gcal.insertar y los restaura."""

    def __init__(self, logueado=True, falla=None):
        self.logueado, self.falla, self.llamadas = logueado, falla, []

    def __enter__(self):
        from flow_lexa import gcal
        self.g, self.v = gcal, (gcal.logueado, gcal.insertar)
        gcal.logueado = lambda: self.logueado

        def insertar(titulo, inicio, fin=None, **kw):
            if self.falla:
                raise self.falla
            self.llamadas.append((titulo, inicio, fin, kw))
            return {"id": f"ev{len(self.llamadas)}"}
        gcal.insertar = insertar
        return self

    def __exit__(self, *a):
        self.g.logueado, self.g.insertar = self.v


def _tarea_con_hora(texto="llamar a Ana", venc="2026-10-25T16:00:00-04:00", **kw):
    from flow_lexa import tareas
    return f"t:{tareas.crear(texto, vencimiento=venc, **kw)}"


def test_frases_calendario_se_sacan_del_texto():
    from flow_lexa.cli import _sacar_calendario
    casos = {
        "llamar a Ana mañana 4pm en el calendario": ("llamar a Ana mañana 4pm", True),
        "pagar luz el viernes, ponelo en el calendario": ("pagar luz el viernes", True),
        "dentista el martes al calendario": ("dentista el martes", True),
        "reunión a las 3 y avisame en el celular": ("reunión a las 3", True),
        "comprar leche mañana": ("comprar leche mañana", False),
        "ir al calendario escolar": ("ir al calendario escolar", False),
    }
    for entrada, esperado in casos.items():
        assert _sacar_calendario(entrada) == esperado, entrada


def test_sube_evento_con_alerta_y_guarda_id():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora(recordar_min=10)
        with _Falso() as f:
            ok, msg = tareas.subir_a_calendario(uid)
        assert ok and "calendario" in msg.lower()
        titulo, ini, fin, kw = f.llamadas[0]
        assert titulo == "llamar a Ana"
        assert fin - ini == datetime.timedelta(minutes=30)
        assert kw["recordar_min"] == 10
        assert tareas.obtener(int(uid[2:]))["calendar_event_id"] == "ev1"


def test_a_la_hora_usa_alerta_cero():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _Falso() as f:
            tareas.subir_a_calendario(uid)
        assert f.llamadas[0][3]["recordar_min"] == 0


def test_no_duplica_evento():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _Falso() as f:
            tareas.subir_a_calendario(uid)
            ok, msg = tareas.subir_a_calendario(uid)
        assert ok and "ya estaba" in msg.lower()
        assert len(f.llamadas) == 1


def test_sin_hora_va_todo_el_dia_si_se_pide():
    """Fecha sin hora: el interruptor 'En el calendario' crea un evento de todo el día.

    El automático de la CLI sigue salteando las sin hora (ver _subir_calendario).
    """
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora("comprar pan", venc="2026-10-25")
        with _Falso() as f:
            ok, msg = tareas.subir_a_calendario(uid)
        assert ok and "calendario" in msg.lower()
        assert f.llamadas and f.llamadas[0][3].get("todo_el_dia") is True


def test_sin_login_la_tarea_queda_con_aviso_local():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _Falso(logueado=False) as f:
            ok, msg = tareas.subir_a_calendario(uid)
        assert not ok and "sesión de Google" in msg
        assert not f.llamadas
        d = tareas.obtener(int(uid[2:]))
        assert d["calendar_event_id"] == "" and d["recordar_en"]


def test_falla_de_red_no_pierde_la_tarea_y_se_puede_reintentar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _Falso(falla=OSError("sin red")):
            ok, msg = tareas.subir_a_calendario(uid)
        assert not ok and "aviso local" in msg
        assert tareas.obtener(int(uid[2:]))["calendar_event_id"] == ""
        with _Falso() as f:
            ok, _ = tareas.subir_a_calendario(uid)
        assert ok and len(f.llamadas) == 1


def test_cli_calendario_flag_y_frase():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        from flow_lexa.app import main
        with _Falso() as f:
            salida = io.StringIO()
            with redirect_stdout(salida), redirect_stderr(io.StringIO()):
                rc = main(["tarea", "llamar a Ana mañana 4pm en el calendario", "--json"])
        assert rc == 0
        d = json.loads(salida.getvalue())
        assert d["calendario"]["ok"] and len(f.llamadas) == 1
        assert f.llamadas[0][0] == "Llamar a Ana"
        assert tareas.obtener(int(d["uids"][0][2:]))["calendar_event_id"] == "ev1"


def _crear_cli(frase, extra=()):
    from flow_lexa.app import main
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return main(["tarea", frase, *extra])


def test_automatico_tarea_con_hora_va_sola_al_calendario():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        with _Falso() as f:
            assert _crear_cli("llamar a Ana mañana 4pm") == 0
        assert len(f.llamadas) == 1


def test_automatico_tarea_sin_hora_no_llama_a_google():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        with _Falso() as f:
            _crear_cli("comprar pan mañana")
        assert not f.llamadas


def test_solo_en_la_compu_evita_el_calendario():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        for frase in ("llamar a Ana mañana 4pm solo en la compu",
                      "llamar a Ana mañana 4pm, sin calendario",
                      "llamar a Ana mañana 4pm no lo pongas en el calendario"):
            with _Falso() as f:
                _crear_cli(frase)
            assert not f.llamadas, frase
        textos = [d["texto"] for d in (tareas.obtener(i) for i in (1, 2, 3)) if d]
        assert all("calendario" not in t.lower() and "compu" not in t.lower() for t in textos), textos


def test_ajuste_apagado_desactiva_el_automatico_pero_no_el_explicito():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import ajustes
        ajustes.guardar("tareas_calendario_auto", "0")
        with _Falso() as f:
            _crear_cli("llamar a Ana mañana 4pm")
            assert not f.llamadas
            _crear_cli("llamar a Ana mañana 5pm en el calendario")
        assert len(f.llamadas) == 1


def test_cli_vence_con_hora_avisa_y_sin_hora_no():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        from flow_lexa.app import main
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            main(["tarea", "con hora", "--vence", "2030-01-02 09:30"])
            main(["tarea", "sin hora", "--vence", "2030-01-02"])
            main(["tarea", "de evento", "--vence", "2030-01-02 09:30", "--cal-event", "ev9"])
        datos = {d["texto"]: d for d in (tareas.obtener(i) for i in (1, 2, 3)) if d}
        assert datos["con hora"]["recordar_en"]
        assert not datos["sin hora"]["recordar_en"]
        assert not datos["de evento"]["recordar_en"]


def test_zona_horaria_para_google_es_un_nombre_iana():
    from flow_lexa import gcal
    ini = datetime.datetime(2026, 10, 25, 16, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-4)))
    body = gcal._a_google("x", ini, ini + datetime.timedelta(minutes=30))
    for k in ("start", "end"):
        assert "/" in body[k]["timeZone"], body[k]["timeZone"]


class _FalsoEvento(_Falso):
    """Además de insertar, registra patch y borrar de gcal."""

    def __enter__(self):
        super().__enter__()
        g = self.g
        self.v2 = (g.patch, g.borrar)
        self.patches, self.borrados = [], []
        g.patch = lambda eid, **kw: self.patches.append((eid, kw)) or {"id": eid}

        def borrar(eid, calendar_id=None, confirmar=True, argv=None):
            if self.falla:
                raise self.falla
            self.borrados.append(eid)
            return True
        g.borrar = borrar
        return self

    def __exit__(self, *a):
        self.g.patch, self.g.borrar = self.v2
        super().__exit__(*a)


def test_posponer_mueve_el_evento():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora(recordar_min=10)
        with _FalsoEvento() as f:
            tareas.subir_a_calendario(uid)
            tareas.posponer(uid, hasta="2026-10-27 18:00")
        assert len(f.patches) == 1
        eid, kw = f.patches[0]
        assert eid == "ev1" and kw["titulo"] == "llamar a Ana"
        assert kw["inicio"].day == 27 and kw["inicio"].hour == 18
        assert kw["recordar_min"] == 10


def test_cambiar_solo_prioridad_no_toca_el_evento():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _FalsoEvento() as f:
            tareas.subir_a_calendario(uid)
            tareas.actualizar(uid, prioridad="p1")
        assert not f.patches


def test_cambiar_el_texto_renombra_el_evento():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _FalsoEvento() as f:
            tareas.subir_a_calendario(uid)
            tareas.actualizar(uid, texto="llamar a Ana por el contrato")
        assert f.patches[0][1]["titulo"] == "llamar a Ana por el contrato"


def test_borrar_la_tarea_borra_el_evento_y_restaurar_no_deja_id_viejo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _FalsoEvento() as f:
            tareas.subir_a_calendario(uid)
            tareas.borrar(uid)
        assert f.borrados == ["ev1"]
        assert tareas.obtener(int(uid[2:])) is None
        from flow_lexa import papelera
        items = papelera.listar()
        assert items, "la tarea borrada tiene que estar en la papelera"
        for it in items:
            assert (it.get("payload") or {}).get("calendar_event_id", "") == "", it


def test_si_google_falla_la_tarea_igual_se_mueve_y_se_borra():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _FalsoEvento() as f:
            tareas.subir_a_calendario(uid)
            f.falla = OSError("sin red")
            f.g.patch = lambda *a, **k: (_ for _ in ()).throw(OSError("sin red"))
            with redirect_stderr(io.StringIO()) as err:
                assert tareas.posponer(uid, hasta="2026-10-27 18:00")
            assert "No pude mover el evento" in err.getvalue()
            with redirect_stderr(io.StringIO()) as err:
                tareas.borrar(uid)
            assert "No pude borrar el evento" in err.getvalue()
        assert tareas.obtener(int(uid[2:])) is None


def test_tarea_sin_evento_no_llama_a_google_al_moverse():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        uid = _tarea_con_hora()
        with _FalsoEvento() as f:
            tareas.posponer(uid, hasta="2026-10-27 18:00")
            tareas.borrar(uid)
        assert not f.patches and not f.borrados
