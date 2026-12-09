"""Reorg menú 6 secciones + aliases + gasto + Ctrl+K + estado + arranque + privacidad + cal."""
import json
import os
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


def test_nav_siete_secciones_y_aliases():
    from flow_lexa import nav, textos as tx
    from flow_lexa.motion import PAGINAS_ORDEN
    claves = [c for c, _t, _i in tx.NAV]
    pie = [c for c, _t, _i in tx.NAV_PIE]
    assert claves == ["inicio", "lexa", "agenda", "grabaciones", "dictado"]
    assert pie == ["ajustes"]
    assert PAGINAS_ORDEN == (
        "inicio", "lexa", "agenda", "grabaciones", "dictado", "ajustes",
    )
    assert [t for _c, t, _i in tx.NAV if _c == "grabaciones"] == ["Grabaciones"]
    assert not any(t in ("Llamadas", "Notas") for _c, t, _i in tx.NAV)
    assert nav.resolver("tareas") == ("agenda", "tareas")
    assert nav.resolver("calendario") == ("agenda", "calendario")
    assert nav.resolver("agenda") == ("agenda", "calendario")
    assert nav.resolver("historial") == ("dictado", "historial")
    assert nav.resolver("diccionario") == ("dictado", "diccionario")
    assert nav.resolver("snippets") == ("dictado", "snippets")
    assert nav.resolver("estilos") == ("dictado", "estilos")
    assert nav.resolver("papelera") == ("ajustes", "papelera")
    assert nav.resolver("gastos") == ("inicio", None)
    assert nav.resolver("notas") == ("grabaciones", None)
    assert nav.resolver("llamadas") == ("grabaciones", None)
    assert nav.resolver("grabaciones") == ("grabaciones", None)
    assert nav.filtro_grabaciones("llamadas") == "llamadas"
    assert nav.filtro_grabaciones("notas") == "todas"
    assert nav.filtro_grabaciones("grabaciones") is None
    assert nav.destino_stack("tareas") == "agenda"
    assert nav.destino_stack("llamadas") == "grabaciones"
    assert nav.PESTANAS["agenda"][0][0] == "calendario"
    assert ("dictado", "Dictado y grabaciones") in nav.PESTANAS["ajustes"]
    assert tx.PESTANA_ATAJOS == "Atajos de texto"
    assert tx.AJUSTES_CAT_DICTADO == "Dictado y grabaciones"
    assert "Snippets" not in [t for _c, t, _i in tx.NAV]
    assert "Guardada en Notas" not in tx.GRABACION_LISTA
    assert "Notas ›" not in (tx.GRABACIONES_VACIO or "")
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "Guardada en Notas" not in src
    assert "_sync_filtro_grab_ui" in src
    assert "_seleccionar_grabacion" in src


def test_filtro_listar_llamadas_excluye_solo_clases():
    """Filtro Llamadas = todo lo que no es Clase."""
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        a = llamadas.guardar(
            titulo="Reunión", fecha="2026-10-26T10:00:00",
            duracion=60, resumen="ok", plantilla="reunion",
        )
        b = llamadas.guardar(
            titulo="Clase de calc", fecha="2026-10-26T11:00:00",
            duracion=60, resumen="ok", plantilla="clase",
        )
        assert a and b
        ids_todas = {c["id"] for c in llamadas.listar(tipo="")}
        ids_llam = {c["id"] for c in llamadas.listar(tipo="llamadas")}
        ids_clas = {c["id"] for c in llamadas.listar(tipo="clases")}
        assert a in ids_todas and b in ids_todas
        assert a in ids_llam and b not in ids_llam
        assert b in ids_clas and a not in ids_clas


def test_privacidad_en_textos():
    from flow_lexa import textos as tx
    assert "Groq" in tx.PRIVACIDAD
    assert "Claude" in tx.PRIVACIDAD or "Anthropic" in tx.PRIVACIDAD
    assert "pantalla" in tx.PRIVACIDAD.lower()
    blob = " ".join(tx.valores_visibles())
    assert tx.PRIVACIDAD in blob


def test_buscar_paleta_acciones_y_nav():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import buscar, store, tareas
        hits = buscar.buscar("")
        tipos = {h["tipo"] for h in hits}
        assert "ir" in tipos and "accion" in tipos
        acciones = {h.get("accion") for h in hits if h.get("tipo") == "accion"}
        assert "nueva_tarea" in acciones
        assert "grabar" in acciones
        assert "captura" in acciones
        tareas.crear("llamar a Ana por el contrato", vencimiento="2030-01-02T10:00:00")
        store.agregar_snippet("firma-x", "Saludos")
        hits2 = buscar.buscar("ana")
        assert any(h.get("tipo") == "tarea" for h in hits2)
        hits3 = buscar.buscar("firma")
        assert any(h.get("tipo") in ("snippet", "ir", "accion") or "firma" in (h.get("titulo") or "").lower()
                   for h in hits3)


def test_estado_sistema_mockeado_sin_sudo_ni_claves():
    from flow_lexa import estado_sistema as es
    filas = es.chequear_todo(mocks={
        "microfono": lambda: True,
        "hyprwhspr": lambda: False,
        "groq": lambda: {"api_key": "x" * 20},
        "anthropic": lambda: "/tmp/no-existe-anthropic.env",
        "ydotool": lambda _n: None,
        "piper": lambda _n: "/usr/bin/piper",
        "gcal": lambda: False,
    })
    ids = [f["id"] for f in filas]
    assert ids == list(es.IDS)
    by = {f["id"]: f for f in filas}
    assert by["microfono"]["estado"] == es.OK
    assert by["hyprwhspr"]["estado"] == es.MAL
    assert by["hyprwhspr"]["comando"] and "sudo" not in by["hyprwhspr"]["comando"]
    assert by["groq"]["estado"] == es.OK
    # nunca el valor de la clave
    blob = json.dumps(filas)
    assert "x" * 20 not in blob
    assert by["anthropic"]["estado"] == es.MAL
    assert by["anthropic"].get("accion") == "cargar_clave"
    assert by["ydotool"]["estado"] == es.AVISO
    assert by["piper"]["estado"] == es.OK
    assert by["gcal"]["estado"] == es.AVISO
    for f in filas:
        if f.get("comando"):
            assert "sudo" not in f["comando"].lower()
        # nunca filtrar un valor de clave en el blob
        assert "api_key" not in (f.get("detalle") or "").lower() or "x" * 8 not in blob


def test_arranque_marca_en_data_dir():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = Path(tmp) / "data"
        p.mkdir()
        from flow_lexa import arranque
        assert arranque.ya_completo(p) is False
        assert arranque.debe_mostrar(p) is True
        arranque.marcar_completo(p)
        assert arranque.ya_completo(p) is True
        assert arranque.debe_mostrar(p) is False
        assert arranque.resetear(p) is True
        assert arranque.debe_mostrar(p) is True


def test_ui_fuente_menu_gasto_ctrl_y_privacidad():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "_pag_agenda" in src and "_pag_dictado" in src
    assert "_pag_grabaciones" in src
    assert "_pag_llamadas" not in src and "_pag_notas" not in src
    assert "_pag_gastos" in src  # método legacy puede quedar; no se monta en stack
    assert 'add_named(self._pag_gastos()' not in src
    assert "nav.resolver" in src or "from flow_lexa import" in src
    assert "KEY_k" in src and "KEY_f" in src
    assert "PRIVACIDAD" in src
    assert "_tarjeta_estado_sistema" in src
    assert "COMO_ARREGLAR" in src or "Cómo arreglarlo" in src
    assert "_abrir_arranque" in src
    assert "TAREAS_EN_CAL" in src
    assert "fila-gasto-hoy" in src or 'mostrar("lexa")' in src
    from flow_lexa import textos as tx
    assert tx.TAREAS_CALENDARIO == "En el calendario"


def test_completar_tarea_deja_el_evento():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        from tests.test_calendario_tarea_j13 import _FalsoEvento, _tarea_con_hora
        uid = _tarea_con_hora()
        with _FalsoEvento() as f:
            tareas.subir_a_calendario(uid)
            assert tareas.marcar(uid, True)
        d = tareas.obtener(int(uid[2:]))
        assert d["hecha"] == 1
        assert d["calendar_event_id"] == "ev1"
        assert not f.borrados


def test_fecha_sola_crea_todo_el_dia():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        from tests.test_calendario_tarea_j13 import _Falso
        uid = f"t:{tareas.crear('comprar pan', vencimiento='2026-10-25')}"
        with _Falso() as f:
            ok, msg = tareas.subir_a_calendario(uid)
        assert ok and "calendario" in msg.lower()
        assert f.llamadas
        # kw todo_el_dia
        _tit, _ini, _fin, kw = f.llamadas[0]
        assert kw.get("todo_el_dia") is True
