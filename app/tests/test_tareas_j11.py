"""J11: parser de tareas por voz, listas, ambigüedad, --hablar. Sin red ni mic."""
import datetime
import io
import json
import os
import sqlite3
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402

TZ = ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 10, 24, 14, 0, tzinfo=TZ)  # sábado

# 40+ frases: fechas, listas, ambigüedad, varias tareas.
FRASES = [
    ("comprar leche mañana a las 6, prioridad alta, que lo haga Juan", {
        "texto": "leche", "prio": "p1", "resp": "Juan", "h": 18, "d": 25,
    }),
    ("llamar al banco el lunes", {"texto": "banco", "wd": 0}),
    ("pagar luz pasado mañana", {"texto": "luz", "d": 26}),
    ("sacar turno hoy a las 10", {"texto": "turno", "h": 10, "d": 24}),
    ("ir al super el viernes a las 7 de la tarde", {"texto": "super", "h": 19, "wd": 4}),
    ("dentista el 28 de octubre", {"texto": "dentista", "d": 28}),
    ("mandar mail en 2 días", {"texto": "mail"}),
    ("gym mañana", {"texto": "gym", "d": 25}),
    ("médico el martes a las 9 de la mañana", {"texto": "médico", "h": 9, "wd": 1}),
    ("comprar pan hoy", {"texto": "pan", "d": 24}),
    ("devolver el libro el jueves", {"texto": "libro", "wd": 3}),
    ("reunión pasado mañana a las 3", {"h": 15, "d": 26}),
    ("llamar a Ana el próximo lunes", {"texto": "ana", "wd": 0}),
    ("pagar expensas el 1 de noviembre", {"d": 1}),
    ("llevar el auto el sábado", {"wd": 5}),
    ("che, anotame comprar vino mañana", {"texto": "vino", "d": 25}),
    ("prioridad baja lavar el auto", {"prio": "p3", "texto": "auto"}),
    ("que lo haga María pagar el alquiler el lunes", {"resp": "María", "wd": 0}),
    ("urgente llamar al contador", {"prio": "p1", "texto": "contador"}),
    ("p1 mandar el informe hoy", {"prio": "p1", "d": 24}),
    ("para Juan revisar el contrato mañana", {"resp": "Juan", "d": 25}),
    ("mañana a las 8 sacar la basura", {"h": 8, "d": 25, "texto": "basura"}),
    ("prioridad media revisar contrato", {"prio": "p2"}),
    ("pasado mañana 11am médico", {"d": 26, "h": 11}),
    ("hoy 5pm buscar a los chicos", {"h": 17, "d": 24}),
    ("el lunes a las 9 de la mañana standup", {"h": 9, "wd": 0}),
    ("anotá una tarea de comprar velas mañana", {"texto": "velas", "d": 25}),
    ("que la haga Sofía mandar el mail el viernes", {"resp": "Sofía", "wd": 4}),
    ("a cargo de Pedro copiar las llaves", {"resp": "Pedro"}),
    ("asignada a Lucía imprimir el contrato", {"resp": "Lucía"}),
]

FRASES_LISTA = [
    ("compras: leche, pan y huevos", {
        "accion": "crear", "nombre": "compras",
        "items": ["leche", "pan", "huevos"],
    }),
    ("lista farmacia: ibuprofeno, tapabocas", {
        "accion": "crear", "nombre": "farmacia",
        "items": ["ibuprofeno", "tapabocas"],
    }),
    ("super: tomate, lechuga, cebolla y ajo", {
        "accion": "crear", "nombre": "super",
        "items": ["tomate", "lechuga", "cebolla", "ajo"],
    }),
    ("lista de viaje: pasaporte, cargador", {
        "accion": "crear", "nombre": "viaje",
        "items": ["pasaporte", "cargador"],
    }),
    ("agregá manteca a compras", {
        "accion": "agregar", "nombre": "compras", "items": ["manteca"],
    }),
    ("sumá pan a la lista de compras", {
        "accion": "agregar", "nombre": "compras", "items": ["pan"],
    }),
    ("verdulería: papa, batata y zapallo", {
        "accion": "crear", "nombre": "verdulería",
        "items": ["papa", "batata", "zapallo"],
    }),
    ("compras de la semana: arroz, fideos y aceite", {
        "accion": "crear", "items": ["arroz", "fideos", "aceite"],
    }),
    ("poné huevos en farmacia", {
        "accion": "agregar", "nombre": "farmacia", "items": ["huevos"],
    }),
    ("lista compras", {"accion": "leer", "nombre": "compras"}),
]

FRASES_VARIAS = [
    ("tres tareas: llamar al banco, pagar luz, sacar turno",
     ["banco", "luz", "turno"]),
    ("dos tareas: comprar pan y llamar a ana",
     ["pan", "ana"]),
    ("tareas: copiar llave, pagar expensas, mandar mail",
     ["llave", "expensas", "mail"]),
    ("anotá tres tareas: x-ray uno, x-ray dos, x-ray tres",
     ["uno", "dos", "tres"]),
    ("cuatro tareas: uno, dos, tres y cuatro",
     ["uno", "dos", "tres", "cuatro"]),
    ("dos tareas: llevar el auto y comprar vino",
     ["auto", "vino"]),
]


def _ahora_env():
    os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
    os.environ["FLOW_LEXA_HOY"] = "2026-10-24"


def test_parser_cuarenta_frases_voz_j11():
    _ahora_env()
    from flow_lexa.tarea_parse import parse_lista_frase, parse_tarea, parse_tareas
    n = len(FRASES) + len(FRASES_LISTA) + len(FRASES_VARIAS)
    assert n >= 40, n
    for texto, exp in FRASES:
        p = parse_tarea(texto, ahora=T0)
        assert p.get("ok") and (p.get("texto") or ""), texto
        if exp.get("texto"):
            assert exp["texto"].lower() in (p.get("texto") or "").lower(), (texto, p.get("texto"))
        if exp.get("prio"):
            assert p.get("prioridad") == exp["prio"], (texto, p.get("prioridad"))
        if exp.get("resp"):
            assert (p.get("responsable") or "") == exp["resp"], (texto, p.get("responsable"))
        if exp.get("h") is not None and p.get("inicio") is not None:
            assert p["inicio"].hour == exp["h"], (texto, p["inicio"])
        if exp.get("d") is not None and p.get("inicio") is not None:
            assert p["inicio"].day == exp["d"], (texto, p["inicio"])
        if exp.get("wd") is not None and p.get("inicio") is not None:
            assert p["inicio"].weekday() == exp["wd"], (texto, p["inicio"])
    for texto, exp in FRASES_LISTA:
        p = parse_lista_frase(texto)
        assert p.get("ok"), texto
        assert p.get("accion") == exp["accion"], (texto, p)
        if exp.get("nombre"):
            assert (p.get("nombre") or "").lower() == exp["nombre"].lower(), (texto, p.get("nombre"))
        if exp.get("items"):
            got = [x.lower() for x in (p.get("items") or [])]
            for it in exp["items"]:
                assert it.lower() in got, (texto, got)
    for texto, pedazos in FRASES_VARIAS:
        lote = parse_tareas(texto, ahora=T0)
        assert lote.get("ok") and lote.get("varias"), texto
        assert lote.get("n") == len(pedazos), (texto, lote.get("n"))
        blob = " ".join((t.get("texto") or "").lower() for t in lote["tareas"])
        for ped in pedazos:
            assert ped.lower() in blob, (texto, blob)


def test_ejemplo_leche_juan_y_tres_tareas():
    _ahora_env()
    from flow_lexa.tarea_parse import parse_tarea, parse_tareas
    p = parse_tarea(
        "comprar leche mañana a las 6, prioridad alta, que lo haga Juan",
        ahora=T0,
    )
    assert p["ok"]
    assert "leche" in (p["texto"] or "").lower()
    assert p["prioridad"] == "p1"
    assert p["responsable"] == "Juan"
    assert p["inicio"] is not None
    assert p["inicio"].day == 25
    assert p["inicio"].hour == 18
    lote = parse_tareas(
        "tres tareas: llamar al banco, pagar luz, sacar turno", ahora=T0,
    )
    assert lote["n"] == 3 and lote["varias"]
    textos = [t["texto"].lower() for t in lote["tareas"]]
    assert any("banco" in t for t in textos)
    assert any("luz" in t for t in textos)
    assert any("turno" in t for t in textos)


def test_listas_crear_agregar_leer_sin_borrar_viejas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        _ahora_env()
        from flow_lexa import listas, tareas
        d = listas.crear_con_items("compras", ["leche", "pan", "huevos"])
        assert d["nombre"].lower() == "compras"
        assert [it["texto"].lower() for it in d["items"]] == ["leche", "pan", "huevos"]
        d2 = listas.agregar_items("compras", ["manteca", "pan"])
        textos = [it["texto"].lower() for it in d2["items"]]
        assert textos.count("pan") == 1
        assert "manteca" in textos
        assert len(d2["items"]) == 4
        leida = listas.obtener(nombre="Compras")
        assert leida and leida["id"] == d["id"]
        tid = tareas.crear("no tocar", recordar=False)
        assert tareas.obtener(tid)["texto"] == "no tocar"
        frase = listas.frase_hablar("compras")
        assert "4 cosas" in frase or "manteca" in frase
        assert "leche" in frase


def test_ambiguedad_no_actua_ni_borra_a_ciegas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        _ahora_env()
        from flow_lexa import tareas
        from flow_lexa.app import main
        a = tareas.crear("comprar leche", recordar=False)
        b = tareas.crear("comprar leche de almendras", recordar=False)
        c = tareas.crear("llamar al banco", recordar=False)
        r = tareas.resolver_texto("la de la leche")
        assert r["ambiguo"] and not r["ok"]
        assert len(r["candidatas"]) >= 2
        uids = {x["uid"] for x in r["candidatas"]}
        assert f"t:{a}" in uids and f"t:{b}" in uids
        buf = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            rc = main(["tarea", "--borrar", "la de la leche", "--json"])
        assert rc == 1
        out = json.loads(buf.getvalue())
        assert out["ok"] is False and out["ambiguo"] is True
        assert len(out["candidatas"]) >= 2
        pend = [t["texto"] for t in tareas.listar("pendientes")]
        assert "comprar leche" in pend
        assert "comprar leche de almendras" in pend
        buf2 = io.StringIO()
        with redirect_stdout(buf2), redirect_stderr(io.StringIO()):
            rc = main(["tarea", "hecha", "la del banco", "--json"])
        assert rc == 0
        d = json.loads(buf2.getvalue())
        assert d["ok"] is True and d["hecha"] == 1
        assert tareas.obtener(c)["hecha"] == 1
        assert tareas.obtener(a)["hecha"] == 0
        r0 = tareas.resolver_texto("xyzinexistente")
        assert not r0["ok"] and not r0["ambiguo"]


def test_posponer_y_hablar_cli_base_temporal():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        _ahora_env()
        from flow_lexa import tareas
        from flow_lexa.app import main
        tid = tareas.crear(
            "pagar luz", vencimiento="2026-10-24", recordar=False,
        )
        assert tareas.posponer(f"t:{tid}", ahora=T0)
        d = tareas.obtener(tid)
        assert str(d["vencimiento"])[:10] == "2026-10-25"
        tareas.crear("comprar leche", vencimiento="2026-10-24", recordar=False)
        tareas.crear("sacar turno", vencimiento="2026-10-24", recordar=False)
        tareas.crear("llamar al banco", vencimiento="2026-10-24", recordar=False)
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            rc = main(["tareas", "--hablar"])
        assert rc == 0
        frase = buf.getvalue().strip()
        assert frase.startswith("Tenés ")
        assert "tareas hoy" in frase
        assert "primero" in frase
        bufj = io.StringIO()
        with redirect_stdout(bufj):
            rc = main(["tareas", "--hablar", "--json"])
        assert rc == 0
        js = json.loads(bufj.getvalue())
        assert js["ok"] and "frase" in js and js["n"] >= 3


def test_cli_lista_y_varias_tareas_base_temporal():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        _ahora_env()
        from flow_lexa import listas, tareas
        from flow_lexa.app import main
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            rc = main(["lista", "compras: leche, pan y huevos"])
        assert rc == 0
        out = buf.getvalue()
        assert "compras" in out.lower()
        assert "leche" in out.lower()
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc = main(["lista", "compras", "agregar", "manteca"])
        assert rc == 0
        d = listas.obtener(nombre="compras")
        assert any(it["texto"].lower() == "manteca" for it in d["items"])
        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            rc = main(["lista", "compras", "--hablar"])
        assert rc == 0
        frase = buf3.getvalue().strip()
        assert frase.startswith("En compras")
        assert "leche" in frase and "huevos" in frase
        buf4 = io.StringIO()
        with redirect_stdout(buf4):
            rc = main(["lista", "compras", "--json"])
        js = json.loads(buf4.getvalue())
        assert js["ok"] and js["nombre"].lower() == "compras"
        assert len(js["items"]) >= 4
        buf5 = io.StringIO()
        with redirect_stdout(buf5):
            rc = main(["tarea", "tres tareas: llamar al banco, pagar luz, sacar turno", "--json"])
        assert rc == 0
        lote = json.loads(buf5.getvalue())
        assert lote["n"] == 3
        assert len(lote["uids"]) == 3
        pend = " ".join(t["texto"].lower() for t in tareas.listar("pendientes"))
        assert "banco" in pend and "luz" in pend and "turno" in pend
        buf6 = io.StringIO()
        with redirect_stdout(buf6):
            rc = main(["tarea", "comprar leche mañana a las 6, prioridad alta, que lo haga Juan", "--json"])
        assert rc == 0
        una = json.loads(buf6.getvalue())
        assert una["n"] == 1
        uid = una["uids"][0]
        t = tareas.obtener(int(uid.split(":")[1]))
        assert t["prioridad"] == "p1"
        assert t["responsable"] == "Juan"
        assert "leche" in t["texto"].lower()


def test_migracion_listas_no_borra_tareas():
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
                prioridad TEXT NOT NULL DEFAULT 'p2',
                responsable TEXT NOT NULL DEFAULT '',
                creada TEXT NOT NULL,
                orden INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
            """
        )
        conn.execute(
            "INSERT INTO tareas (texto, hecha, vencimiento, prioridad, responsable, creada, orden) "
            "VALUES ('Vieja lista-safe', 0, '2026-10-20', 'p2', '', '2026-10-01', 0)"
        )
        conn.commit()
        conn.close()
        from flow_lexa.store import conectar
        with conectar(str(db)) as c:
            rows = [dict(r) for r in c.execute("SELECT texto FROM tareas").fetchall()]
            tablas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert any(r["texto"] == "Vieja lista-safe" for r in rows)
        assert "listas" in tablas and "lista_items" in tablas
        from flow_lexa import listas
        d = listas.crear_con_items("farmacia", ["ibuprofeno"], path=str(db))
        assert d["n"] == 1
        with conectar(str(db)) as c:
            n = c.execute("SELECT COUNT(*) AS n FROM tareas").fetchone()["n"]
        assert n == 1


def test_aviso_default_a_la_hora_y_sin_hora_no_avisa():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        _ahora_env()
        from flow_lexa import recordatorios, tareas, textos as tx
        tid = tareas.crear(
            "dentista", vencimiento="2026-10-25T16:00:00-04:00", recordar=True,
        )
        d = tareas.obtener(tid)
        assert tareas.tiene_hora(d["vencimiento"])
        assert str(d["recordar_en"]).startswith("2026-10-25T16:00")
        assert tareas.etiqueta_aviso(d["recordar_en"], d.get("recordar_min"), d["vencimiento"]) == tx.CHIP_A_LA_HORA
        recs = recordatorios.listar(estados=("pendiente",))
        assert any(r.get("tarea_id") == tid for r in recs)
        tid2 = tareas.crear("pagar luz", vencimiento="2026-10-26", recordar=True)
        d2 = tareas.obtener(tid2)
        assert not tareas.tiene_hora(d2["vencimiento"])
        assert not (d2.get("recordar_en") or "")
        assert tareas.etiqueta_aviso(d2.get("recordar_en"), d2.get("recordar_min"), d2["vencimiento"]) == tx.CHIP_SIN_AVISO
        recs2 = recordatorios.listar(estados=("pendiente",))
        assert not any(r.get("tarea_id") == tid2 for r in recs2)
        tid3 = tareas.crear("gym", recordar=True)
        d3 = tareas.obtener(tid3)
        assert not (d3.get("recordar_en") or "")
        assert tareas.etiqueta_aviso("", None, "") == tx.CHIP_SIN_AVISO
        assert tareas.etiqueta_aviso("2026-10-25T16:00:00-04:00", 15, "2026-10-25T16:15:00-04:00") == tx.CHIP_MIN_ANTES.format(n=15)
        assert tareas.etiqueta_aviso("2026-10-25T15:00:00-04:00", 60, "2026-10-25T16:00:00-04:00") == tx.CHIP_H_ANTES.format(n=1)


def test_parser_avisame_n_minutos_horas_antes():
    _ahora_env()
    from flow_lexa.tarea_parse import _aviso_antes, parse_tarea
    from flow_lexa import tareas
    casos = [
        ("llamar al banco mañana a las 10, avisame 15 minutos antes", 15, 10),
        ("avisame 10 minutos antes mañana a las 16 reunión", 10, 16),
        ("avisá 2 horas antes mañana a las 16 reunión", 120, 16),
        ("recordame 1 hora antes el lunes a las 9 standup", 60, 9),
        ("avisame media hora antes hoy a las 18 gym", 30, 18),
    ]
    for texto, mins, h in casos:
        p = parse_tarea(texto, ahora=T0)
        assert p.get("ok"), texto
        assert p.get("recordar_min") == mins, (texto, p.get("recordar_min"))
        assert p.get("inicio") is not None and p["inicio"].hour == h, (texto, p.get("inicio"))
        tit = (p.get("texto") or "").lower()
        assert "avisame" not in tit and "avisá" not in tit
    n, resto = _aviso_antes("avisame 20 minutos antes de llamar")
    assert n == 20
    assert "llamar" in resto.lower()
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        _ahora_env()
        from flow_lexa.tarea_parse import parse_tarea
        p = parse_tarea(
            "llamar al banco mañana a las 10, avisame 15 minutos antes", ahora=T0,
        )
        tid = tareas.crear_desde_linea(p, ahora=T0)
        d = tareas.obtener(tid)
        assert d.get("recordar_min") == 15
        assert d.get("recordar_en")
        assert tareas.etiqueta_aviso(
            d["recordar_en"], d["recordar_min"], d["vencimiento"],
        ) == "15 min antes"
        p2 = parse_tarea("sacar turno mañana a las 11", ahora=T0)
        tid2 = tareas.crear_desde_linea(p2, ahora=T0)
        d2 = tareas.obtener(tid2)
        assert tareas.tiene_hora(d2["vencimiento"])
        assert str(d2["recordar_en"])[:16] == str(d2["vencimiento"])[:16]
        p3 = parse_tarea("comprar pan mañana", ahora=T0)
        tid3 = tareas.crear_desde_linea(p3, ahora=T0)
        d3 = tareas.obtener(tid3)
        assert not (d3.get("recordar_en") or "")


def test_ui_tareas_layout_aviso_y_mas_opciones():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    i0 = src.index("def _pag_tareas")
    i1 = src.index("def _subir_a_calendario", i0)
    pag = src[i0:i1]
    # Voice-first: pista F12 + lista; sin campo Nueva ni panel detalle
    assert "tx.FILTRO_HOY" in pag
    assert "tx.PISTA_TAREAS_VOZ" in pag
    assert "tecla-f12" in pag
    assert "tx.TAREAS_NUEVA" not in pag
    assert "pintar_chips" not in pag
    assert "_panel_detalle_tarea" not in pag
    assert "FILTRO_HOY" in pag or "hoy" in pag
    assert "alarm-symbolic" in src
    assert "_combo_aviso" in src
    from flow_lexa import css, textos as tx
    assert css.CONTENIDO_MAX == 1600
    assert "set_maximum_size(CONTENIDO_MAX)" in src
    assert tx.CHIP_A_LA_HORA == "a la hora"
    assert tx.TAREAS_DECILE == "Decile a Lexa"
    assert "expander.mas-opciones" in css.CSS
    assert "tarjeta-ayuda-voz" in css.CSS
    assert "tecla-f12" in css.CSS
    assert "aviso-campana" in css.CSS
    assert "fila-chips" in css.CSS


def test_lista_dicha_en_voz_sin_dos_puntos_se_crea():
    from flow_lexa.tarea_parse import parse_lista_frase
    casos = {
        "compras, leche, pan y huevos": ("compras", ["leche", "pan", "huevos"]),
        "compras con leche, pan y huevos": ("compras", ["leche", "pan", "huevos"]),
        "compras leche pan y huevos": ("compras", None),
        "super: tomate y lechuga": ("super", ["tomate", "lechuga"]),
    }
    for frase, (nombre, items) in casos.items():
        p = parse_lista_frase(frase, crear=True)
        assert p["ok"] and p["accion"] == "crear" and p["nombre"].lower() == nombre, (frase, p)
        if items is not None:
            assert [i.lower() for i in p["items"]] == items, (frase, p)
        else:
            assert p["items"], (frase, p)
    p = parse_lista_frase("compras", crear=True)
    assert p["ok"] and p["accion"] == "crear" and p["items"] == []
    # sin crear=True una palabra sola sigue siendo leer
    assert parse_lista_frase("compras")["accion"] != "crear"


def test_cli_lista_crear_con_coma_en_base_temporal():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa.app import main
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            rc = main(["lista", "--crear", "compras, leche, pan y huevos", "--json"])
        assert rc == 0
        d = json.loads(buf.getvalue())
        assert d["ok"] and d["nombre"].lower() == "compras" and len(d["items"]) == 3, d
