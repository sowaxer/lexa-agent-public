"""Editar y borrar tareas, también las que vienen de una grabación. Sin red."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _db():
    return str(Path(tempfile.mkdtemp()) / "t.db")


def _tarea_de_grabacion(db):
    from flow_lexa import llamadas
    lid = llamadas.guardar("Reunión", "2026-10-28T10:00:00", 60, tareas=["Verificar laptop"], path=db)
    return llamadas.obtener(lid, path=db)["tareas"][0]["id"]


def test_tarea_de_grabacion_se_edita():
    from flow_lexa import llamadas, tareas
    db = _db()
    tid = _tarea_de_grabacion(db)
    assert tareas.actualizar(f"l:{tid}", texto="Verificar la laptop nueva", path=db)
    assert llamadas.tareas_pendientes(path=db)[0]["texto"] == "Verificar la laptop nueva"


def test_tarea_de_grabacion_se_borra_y_se_restaura():
    from flow_lexa import llamadas, papelera, tareas
    db = _db()
    tid = _tarea_de_grabacion(db)
    pid = tareas.borrar(f"l:{tid}", path=db)
    assert pid
    assert llamadas.tareas_pendientes(path=db) == []
    assert papelera.restaurar(pid, path=db)
    assert llamadas.tareas_pendientes(path=db)[0]["texto"] == "Verificar laptop"


def test_tarea_propia_cambia_texto_y_fecha():
    from flow_lexa import tareas
    db = _db()
    tid = tareas.crear("Sacar la usura", path=db)
    tid = tid["id"] if isinstance(tid, dict) else tid
    venc = tareas.fecha_de_usuario("25/12/2026", "18:30")
    assert tareas.actualizar(f"t:{tid}", texto="Sacar la basura", vencimiento=venc, path=db)
    d = tareas.obtener(tid, path=db)
    assert d["texto"] == "Sacar la basura"
    assert tareas.fecha_para_mostrar(d["vencimiento"]) == ("25/12/2026", "18:30")


def test_fecha_de_usuario_rechaza_lo_que_no_entiende():
    from flow_lexa import tareas
    assert tareas.fecha_de_usuario("", "") == ""
    assert tareas.fecha_de_usuario("31/02/2026") is None
    assert tareas.fecha_de_usuario("25/12/2026", "25:00") is None
    assert tareas.fecha_de_usuario("", "18:30") is None


def test_ordenes_cuenta_solo_las_ejecutadas():
    from flow_lexa import lexa
    p = Path(tempfile.mkdtemp()) / "log.txt"
    p.write_text(
        "2026-10-31 10:00:00 | abrí youtube | OK: abrir youtube\n"
        "2026-10-31 10:01:00 | gracias | NOMATCH\n"
        "2026-10-31 10:02:00 | qué tal | CHARLA\n",
        encoding="utf-8",
    )
    assert lexa.ordenes_hoy(path=p, dia="2026-10-31") == 1
    assert lexa.kpis(path=p, dia="2026-10-31")["hoy"] == 1


def test_cortesia_no_figura_como_no_entendida():
    from flow_lexa import lexa
    p = Path(tempfile.mkdtemp()) / "log.txt"
    p.write_text(
        "2026-10-31 10:00:00 | ¡Adiós! | NOMATCH\n"
        "2026-10-31 10:01:00 | Gracias, Lexa. | NOMATCH\n"
        "2026-10-31 10:02:00 | abriime el yutub | NOMATCH\n"
        "2026-10-31 10:03:00 | hola | CORTESIA\n",
        encoding="utf-8",
    )
    r = lexa.no_entendidas(path=p, dia="2026-10-31")
    assert [x["frase"] for x in r] == ["abriime el yutub"]
    assert lexa.ordenes_hoy(path=p, dia="2026-10-31") == 0
