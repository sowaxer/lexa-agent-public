"""Órdenes 'tareas:' / 'agregá a tareas' crean una tarea por ítem. Sin red."""
import datetime
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402

T0 = datetime.datetime(2026, 10, 26, 12, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))


def test_parse_tareas_prefijos_y_separadores():
    from flow_lexa.tarea_parse import parse_tareas
    for frase in (
        "tareas: comprar leche, llamar al contador",
        "agregá a tareas: comprar leche, llamar al contador",
        "agrega a tareas comprar leche y llamar al contador",
    ):
        lote = parse_tareas(frase, ahora=T0)
        assert lote["ok"] and lote["varias"]
        assert lote["n"] == 2
        textos = [t["texto"].lower() for t in lote["tareas"]]
        assert any("leche" in x for x in textos)
        assert any("contador" in x or "llamar" in x for x in textos)


def test_cli_crea_una_tarea_por_item():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        from flow_lexa.tarea_parse import parse_tareas
        lote = parse_tareas(
            "agregá a tareas: comprar pan, pagar expensas y mandar mail",
            ahora=T0,
        )
        assert lote["n"] == 3
        uids = []
        for t in lote["tareas"]:
            tid = tareas.crear(
                t["texto"],
                vencimiento=(t.get("inicio").isoformat() if t.get("inicio") else None),
                prioridad=t.get("prioridad") or "p2",
            )
            uids.append(tid)
        assert len(uids) == 3
        lista = tareas.listar(filtro="pendientes")
        textos = " ".join((x.get("texto") or "").lower() for x in lista)
        assert "pan" in textos and "expensas" in textos and "mail" in textos
