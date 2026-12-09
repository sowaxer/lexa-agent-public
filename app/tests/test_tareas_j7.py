"""Tanda J7: parser, recurrencia, vistas, atajos, migración. Sin red ni mic."""
import datetime
import os
import sqlite3
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402

TZ = ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 10, 24, 14, 0, tzinfo=TZ)  # sábado


FRASES = [
    ("llamar a Ana mañana 4pm #casa p2", {
        "ok": True, "proyecto": "casa", "prio": "p2", "h": 16, "d": 25,
        "ana": True,
    }),
    ("pagar la luz el lunes p1 #acme", {
        "ok": True, "proyecto": "acme", "prio": "p1", "wd": 0,
    }),
    ("mandar el informe prioridad alta", {"prio": "p1"}),
    ("comprar vino prioridad baja", {"prio": "p3"}),
    ("revisar mail p3", {"prio": "p3"}),
    ("llamar a papá p1", {"prio": "p1"}),
    ("gym todos los lunes", {"rrule": True, "wd": 0, "rep": "lunes"}),
    ("estudiar todos los lunes y jueves", {"rrule": True, "rep": "jueves"}),
    ("reporte cada 1 del mes", {"rrule": True, "rep": "1 del mes"}),
    ("alquiler cada 1 del mes p1 #casa", {"rrule": True, "prio": "p1", "proyecto": "casa"}),
    ("correr cada 2 semanas", {"rrule": True, "rep": "2 semanas"}),
    ("vitamina cada semana", {"rrule": True, "rep": "semana"}),
    ("cierre fin de mes", {"rrule": True, "rep": "fin de mes"}),
    ("el último día del mes inventario", {"rrule": True}),
    ("cada mes pagar expensas #casa", {"rrule": True, "proyecto": "casa"}),
    ("recordame en 30 minutos de llamar a Ana", {
        "tipo": "recordatorio", "rel": True,
    }),
    ("recordame mañana 9am de tomar la pastilla", {
        "tipo": "recordatorio", "h": 9, "d": 25,
    }),
    ("dentista el jueves a las 10 #salud p2", {
        "proyecto": "salud", "h": 10, "wd": 3,
    }),
    ("mañana 16hs llamar al banco", {"h": 16, "d": 25}),
    ("hoy 5pm buscar a los chicos", {"h": 17, "d": 24}),
    ("pasar por el super #casa", {"proyecto": "casa"}),
    ("todos los días meditar", {"rrule": True, "rep": "días"}),
    ("cada dos semanas corte de pelo", {"rrule": True, "rep": "2 semanas"}),
    ("el 1 de cada mes impuestos p1", {"rrule": True, "prio": "p1"}),
    ("reunión todos los viernes a las 9", {"rrule": True, "h": 9}),
    ("llamar a Ana", {"ok": True, "ana": True}),
    ("che, llamá a Ana mañana 4pm #casa p2", {
        "proyecto": "casa", "prio": "p2", "h": 16, "d": 25,
    }),
    ("avisame 10 minutos antes mañana a las 16 reunión #acme p1", {
        "proyecto": "acme", "prio": "p1", "h": 16, "rec": 10,
    }),
    ("p2 comprar pan mañana", {"prio": "p2", "d": 25}),
    ("#trabajo mandar propuesta el martes", {"proyecto": "trabajo", "wd": 1}),
    ("cada 3 días agua a las plantas", {"rrule": True}),
    ("los martes y jueves gym", {"rrule": True}),
    ("pasado mañana 11am médico #salud", {"d": 26, "h": 11, "proyecto": "salud"}),
    ("urgente pagar AFIP p1", {"prio": "p1"}),
    ("prioridad media revisar contrato", {"prio": "p2"}),
    ("mañana a las 4 de la tarde #casa llamar a Ana p2", {
        "h": 16, "d": 25, "proyecto": "casa", "prio": "p2",
    }),
    ("todos los lunes y los jueves standup #acme", {
        "rrule": True, "proyecto": "acme",
    }),
    ("recordame a las 19 de sacar la basura", {"tipo": "recordatorio"}),
    ("el 15 de cada mes tarjeta", {"rrule": True, "rep": "15 del mes"}),
    ("cada 2 semanas el lunes reporte", {"rrule": True}),
    ("llamar al contador el jueves a las 10", {"h": 10, "wd": 3}),
    ("4pm mañana café con ana #casa", {"h": 16, "d": 25, "proyecto": "casa"}),
]


def test_parser_cuarenta_frases_rioplatense():
    os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
    from flow_lexa.cal_parse import chips_de, parse_linea
    assert len(FRASES) >= 40
    for texto, exp in FRASES:
        p = parse_linea(texto, ahora=T0)
        assert p.get("ok") or exp.get("tipo") == "recordatorio" or p.get("texto"), texto
        if exp.get("proyecto"):
            assert (p.get("proyecto") or "").lower() == exp["proyecto"], (texto, p.get("proyecto"))
        if exp.get("prio"):
            assert p.get("prioridad") == exp["prio"], (texto, p.get("prioridad"))
        if exp.get("tipo"):
            assert p.get("tipo") == exp["tipo"], texto
        if exp.get("h") is not None and p.get("inicio") is not None:
            assert p["inicio"].hour == exp["h"], (texto, p["inicio"])
        if exp.get("d") is not None and p.get("inicio") is not None:
            assert p["inicio"].day == exp["d"], (texto, p["inicio"])
        if exp.get("wd") is not None and p.get("inicio") is not None:
            assert p["inicio"].weekday() == exp["wd"], (texto, p["inicio"])
        if exp.get("rrule"):
            assert p.get("rrule"), texto
        if exp.get("rep"):
            assert exp["rep"] in (p.get("rrule_texto") or ""), (texto, p.get("rrule_texto"))
        if exp.get("rel"):
            assert p.get("inicio") == T0 + datetime.timedelta(minutes=30), texto
        if exp.get("rec"):
            assert p.get("recordar_min") == exp["rec"], texto
        if exp.get("ana"):
            assert "ana" in (p.get("texto") or "").lower(), texto
        ch = chips_de(p, ahora=T0)
        assert "prioridad" in ch
    p = parse_linea("llamar a Ana mañana 4pm #casa p2", ahora=T0)
    ch = chips_de(p, ahora=T0)
    assert ch["proyecto"] == "casa"
    assert ch["prioridad"] == "p2"
    assert ch["hora"] == "16:00"


def test_recurrencia_semanas_y_fin_de_mes():
    from flow_lexa import recurrencia
    rr_lun_jue, txt, _ = recurrencia.extraer("todos los lunes y jueves")
    assert "MO" in rr_lun_jue and "TH" in rr_lun_jue
    assert "lunes" in txt and "jueves" in txt
    due = datetime.date(2026, 10, 19)  # lunes
    nxt = recurrencia.siguiente(due, rr_lun_jue, ahora=T0)
    assert nxt is not None
    nd = nxt.date() if hasattr(nxt, "date") else nxt
    assert nd == datetime.date(2026, 10, 26)  # lunes, saltó el jueves 22 (pasado)

    rr2, _, _ = recurrencia.extraer("cada 2 semanas")
    due2 = datetime.date(2026, 10, 10)
    nxt2 = recurrencia.siguiente(due2, rr2, ahora=T0)
    nd2 = nxt2.date() if hasattr(nxt2, "date") else nxt2
    assert nd2 == datetime.date(2026, 10, 24) or nd2 == datetime.date(2026, 11, 7)

    rr_mes, txtm, _ = recurrencia.extraer("cada 1 del mes")
    assert "BYMONTHDAY=1" in rr_mes
    due_m = datetime.date(2026, 10, 1)
    nxt_m = recurrencia.siguiente(due_m, rr_mes, ahora=T0)
    ndm = nxt_m.date() if hasattr(nxt_m, "date") else nxt_m
    assert ndm == datetime.date(2026, 11, 1)

    rr_fin, txtf, _ = recurrencia.extraer("fin de mes")
    due_f = datetime.date(2026, 1, 31)
    ahora_feb = datetime.datetime(2026, 2, 15, 12, 0, tzinfo=TZ)
    nxt_f = recurrencia.siguiente(due_f, rr_fin, ahora=ahora_feb)
    ndf = nxt_f.date() if hasattr(nxt_f, "date") else nxt_f
    assert ndf == datetime.date(2026, 2, 28)

    ahora_mar = datetime.datetime(2026, 3, 15, 12, 0, tzinfo=TZ)
    nxt_f2 = recurrencia.siguiente(due_f, rr_fin, ahora=ahora_mar)
    ndf2 = nxt_f2.date() if hasattr(nxt_f2, "date") else nxt_f2
    assert ndf2 == datetime.date(2026, 3, 31)

    # 31 → febrero (no bisiesto 2026)
    r31 = "FREQ=MONTHLY;INTERVAL=1;BYMONTHDAY=31"
    nxt31 = recurrencia.siguiente(datetime.date(2026, 1, 31), r31, ahora=ahora_feb)
    n31 = nxt31.date() if hasattr(nxt31, "date") else nxt31
    assert n31 == datetime.date(2026, 2, 28)

    prim = recurrencia.primera("FREQ=WEEKLY;INTERVAL=1;BYDAY=MO", ahora=T0)
    pd = prim.date() if hasattr(prim, "date") else prim
    assert pd.weekday() == 0 and pd >= T0.date()


def test_completar_serie_crea_siguiente_desde_vencimiento():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        from flow_lexa import tareas
        tid = tareas.crear(
            "Standup",
            vencimiento="2026-10-19",
            rrule="FREQ=WEEKLY;INTERVAL=1;BYDAY=MO,TH",
            rrule_texto="todos los lunes y jueves",
            recordar=False,
        )
        assert tareas.marcar(f"t:{tid}", True, serie="esta", ahora=T0)
        hechas = [t["texto"] for t in tareas.listar("hechas")]
        assert "Standup" in hechas
        pend = [t for t in tareas.listar("pendientes") if t["texto"] == "Standup"]
        assert pend
        venc = (pend[0].get("vencimiento") or "")[:10]
        assert venc == "2026-10-26"
        tid2 = tareas.crear(
            "Serie corta",
            vencimiento="2026-10-19",
            rrule="FREQ=WEEKLY;INTERVAL=1;BYDAY=MO",
            recordar=False,
        )
        assert tareas.marcar(f"t:{tid2}", True, serie="detener", ahora=T0)
        assert not any(
            t["texto"] == "Serie corta" and not t["hecha"]
            for t in tareas.listar("pendientes")
        )


def test_vistas_hoy_vencidas_proximas_proyectos():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        os.environ["FLOW_LEXA_HOY"] = "2026-10-24"
        from flow_lexa import tareas
        tareas.crear("Vencida luz", vencimiento="2026-10-20", prioridad="p1", recordar=False)
        tareas.crear("Hoy banco", vencimiento="2026-10-24", recordar=False)
        tareas.crear("Sin fecha", recordar=False)
        tareas.crear("Mañana ana", vencimiento="2026-10-25", proyecto="casa", recordar=False)
        tareas.crear("Lunes 26", vencimiento="2026-10-26", proyecto="acme", recordar=False)
        tareas.crear("Lejos", vencimiento="2026-11-20", recordar=False)
        v = tareas.vista_hoy()
        assert [t["texto"] for t in v["vencidas"]][0] == "Vencida luz"
        assert any(t["texto"] == "Hoy banco" for t in v["hoy"])
        assert any(t["texto"] == "Sin fecha" for t in v["sin_fecha"])
        flat = tareas.listar("hoy")
        assert flat[0]["texto"] == "Vencida luz"
        prox = tareas.vista_proximas()
        titulos = [g["titulo"] for g in prox]
        assert "Mañana" in titulos
        assert any(g["titulo"].startswith("Lunes") for g in prox)
        textos_prox = [t["texto"] for g in prox for t in g["items"]]
        assert "Mañana ana" in textos_prox
        assert "Lejos" not in textos_prox
        assert "Vencida luz" not in textos_prox
        pros = tareas.listar_proyectos()
        noms = {p["nombre"].lower(): p["n"] for p in pros}
        assert noms.get("casa", 0) >= 1
        assert noms.get("acme", 0) >= 1
        assert tareas.encabezado_dia(datetime.date(2026, 10, 25), hoy=datetime.date(2026, 10, 24)) == "Mañana"
        assert tareas.encabezado_dia(datetime.date(2026, 10, 26), hoy=datetime.date(2026, 10, 24)) == "Lunes 26"


def test_atajos_solo_sin_foco_de_texto():
    from flow_lexa import atajos
    r = atajos.interpretar("n", pagina="tareas")
    assert r and r["accion"] == "nueva"
    assert atajos.interpretar("n", pagina="tareas", foco_texto=True) is None
    assert atajos.interpretar("n", pagina="inicio") is None
    assert atajos.interpretar("n", pagina="tareas", ctrl=True) is None
    assert atajos.interpretar("x", pagina="tareas")["accion"] == "completar"
    assert atajos.interpretar("/", pagina="tareas")["accion"] == "buscar"
    assert atajos.interpretar("Up", pagina="tareas")["accion"] == "arriba"
    assert atajos.interpretar("Down", pagina="tareas")["accion"] == "abajo"
    assert atajos.interpretar("e", pagina="tareas")["accion"] == "editar"
    assert atajos.interpretar("Delete", pagina="tareas")["accion"] == "papelera"
    assert atajos.interpretar("?", pagina="tareas")["accion"] == "ayuda"
    assert atajos.foco_es_texto("Entry")
    assert atajos.foco_es_texto("TextView")
    assert not atajos.foco_es_texto("Button")
    labs = dict(atajos.ayuda())
    assert "n" in labs and "Supr" in labs
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "_al_atajo_tareas" in src
    assert "REC_TITULO" not in src.split("def _pag_tareas")[1].split("def _editar_chip")[0]


def test_migracion_prioridad_y_recordatorios():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        db = Path(os.environ["FLOW_LEXA_DATA_DIR"]) / "flow-lexa.db"
        db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db))
        conn.executescript(
            """
            CREATE TABLE tareas (
                id INTEGER PRIMARY KEY,
                texto TEXT NOT NULL,
                hecha INTEGER NOT NULL DEFAULT 0,
                vencimiento TEXT,
                prioridad TEXT NOT NULL DEFAULT 'normal',
                responsable TEXT NOT NULL DEFAULT '',
                creada TEXT NOT NULL,
                orden INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE recordatorios (
                id INTEGER PRIMARY KEY,
                texto TEXT NOT NULL,
                cuando TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente',
                origen TEXT NOT NULL DEFAULT 'app',
                tarea_id INTEGER,
                disparado_en TEXT,
                visto_perdido INTEGER NOT NULL DEFAULT 0,
                creada TEXT NOT NULL
            );
            CREATE TABLE ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
            """
        )
        conn.execute(
            "INSERT INTO tareas (texto, hecha, vencimiento, prioridad, responsable, creada, orden) "
            "VALUES ('Vieja alta', 0, '2026-10-20', 'alta', '', '2026-10-01', 0)"
        )
        conn.execute(
            "INSERT INTO tareas (texto, hecha, vencimiento, prioridad, responsable, creada, orden) "
            "VALUES ('Vieja baja', 0, NULL, 'baja', '', '2026-10-01', 0)"
        )
        conn.execute(
            "INSERT INTO recordatorios (texto, cuando, estado, origen, tarea_id, creada) "
            "VALUES ('Tomar agua', '2026-10-24T18:00:00-04:00', 'pendiente', 'cli', NULL, '2026-10-24')"
        )
        conn.commit()
        conn.close()
        from flow_lexa.store import conectar
        with conectar(str(db)) as c:
            rows = [dict(r) for r in c.execute("SELECT texto, prioridad, notas, rrule FROM tareas").fetchall()]
        prios = {r["texto"]: r["prioridad"] for r in rows}
        assert prios["Vieja alta"] == "p1"
        assert prios["Vieja baja"] == "p3"
        assert any(r["texto"] == "Tomar agua" for r in rows)
        assert all("notas" in r for r in rows)
        from flow_lexa import tareas
        d = tareas.obtener(1, path=str(db))
        assert d["prioridad"] == "p1"


def test_cli_t_y_recordar_crea_tarea():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
        from flow_lexa.app import main
        from flow_lexa import tareas, cli
        import io
        from contextlib import redirect_stdout, redirect_stderr
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            rc = main(["tarea", "llamar a Ana mañana 4pm #casa p2"])
        assert rc == 0
        uid = buf.getvalue().strip()
        assert uid.startswith("t:")
        d = tareas.obtener(int(uid.split(":")[1]))
        assert d["proyecto"].lower() == "casa"
        assert d["prioridad"] == "p2"
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc = main(["tarea", "prox"])
        assert rc == 0
        assert "Ana" in buf2.getvalue() or "ana" in buf2.getvalue().lower()
        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            rc = main(["tarea", "hoy", "--json"])
        assert rc == 0
        assert "[" in buf3.getvalue()
        buf4 = io.StringIO()
        with redirect_stdout(buf4), redirect_stderr(io.StringIO()):
            rc = main(["recordar", "cafe", "--en", "10m"])
        assert rc == 0
        assert any("cafe" in (t["texto"] or "").lower() for t in tareas.listar("pendientes"))
        buf5 = io.StringIO()
        with redirect_stdout(buf5):
            rc = main(["tarea", "hecha", uid])
        assert rc == 0
        tbin = (ROOT / "bin" / "t").read_text(encoding="utf-8")
        assert "tarea" in tbin
        inst = (ROOT / "install.sh").read_text(encoding="utf-8")
        assert "ya existe" in inst
        assert "no lo piso" in inst
        assert "_imprimir_lista" in (ROOT / "flow_lexa" / "cli.py").read_text(encoding="utf-8")


def test_ui_tareas_sin_seccion_recordatorios_y_atajos():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    pag = src.split("def _pag_tareas")[1].split("def _llenar_lista_tareas")[0]
    assert "recordatorios.listar" not in pag
    assert "tx.REC_TITULO" not in pag
    assert "_panel_detalle_tarea" in src
    assert "view-refresh-symbolic" in src
    from flow_lexa import textos as tx, css
    assert tx.FILTRO_PROYECTOS == "Proyectos"
    assert "fila-tarea.vencida" in css.CSS
    vis = "\n".join(tx.valores_visibles())
    for j in tx.JERGA_PROHIBIDA:
        assert j not in vis
    assert "ntfy" not in src.lower()
    assert "ntfy" not in (ROOT / "flow_lexa" / "tareas.py").read_text(encoding="utf-8")


def test_hechas_hoy_cuenta_solo_las_de_hoy_y_se_descuenta_al_desmarcar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        a = tareas.crear("Uno", vencimiento="2026-10-24", recordar=False)
        tareas.crear("Dos", vencimiento="2026-10-24", recordar=False)
        assert tareas.hechas_hoy(ahora=T0) == 0
        assert tareas.marcar(f"t:{a}", True, ahora=T0)
        assert tareas.hechas_hoy(ahora=T0) == 1
        assert tareas.hechas_hoy(ahora=T0 + datetime.timedelta(days=1)) == 0
        assert tareas.marcar(f"t:{a}", False, ahora=T0)
        assert tareas.hechas_hoy(ahora=T0) == 0
