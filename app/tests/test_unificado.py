"""Tanda 2: Lexa + dictado + Inicio unificado + Ctrl+K.
Fakes y tmpdir. Nunca micrófono, ni config/log reales, ni ~/voz-lexa.
"""
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso, _home_login  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


def _log(path, lineas):
    Path(path).write_text("\n".join(lineas) + "\n", encoding="utf-8")


def test_lexa_log_fecha_frase_resultado_y_redacta_mail():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _log(p["log"], [
            "2026-10-24 09:00:00 | abrí gmail | OK: gmail",
            "2026-10-24 09:05:00 | mandale un mail a papá diciendo que llego a las 8 | OK: mail papá cuerpo secreto del mensaje",
            "2026-10-24 09:06:00 | hacé un documento que diga las claves | OK-IA: documento Las claves son XYZ",
            "2026-10-23 18:00:00 | poné spotify | OK: spotify",
            "2026-10-24 09:07:00 | workspace 3",
            "esto no es una orden",
            "2026-10-24 09:08:00 | buscá el clima | NOMATCH",
        ])
        from flow_lexa import lexa
        ords = lexa.leer_ordenes()
        frases = [o["frase"] for o in ords]
        assert "abrí gmail" in frases
        assert "poné spotify" in frases
        mail = [o for o in ords if "mail a papá" in o["frase"]][0]
        assert mail["frase"].startswith("mandale")
        assert "secreto" not in mail["resultado"]
        assert "cuerpo" not in mail["resultado"].lower()
        assert mail["resultado"] == "Mail redactado"
        doc = [o for o in ords if "documento" in o["frase"]][0]
        assert "XYZ" not in doc["resultado"]
        assert doc["resultado"] == "Documento nuevo"
        assert lexa.ordenes_hoy() == 3  # gmail, mail, doc (ni nomatch ni workspace)
        gmail = [o for o in ords if o["frase"] == "abrí gmail"][0]
        assert gmail["resultado"] != "Mail redactado"
        assert "Gmail" in gmail["resultado"] or "gmail" in gmail["resultado"].lower()


def test_lexa_estado_barato_sin_grabar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import lexa
        est = lexa.estado()
        assert est["clave"] in ("activo", "inactivo", "escuchando")
        assert est["clave"] != "escuchando"
        p["rec"].write_text("true\n", encoding="utf-8")
        est2 = lexa.estado()
        assert est2["clave"] == "escuchando"
        blob2 = " ".join([
            est2.get("texto") or "",
            " ".join(est2.get("modos") or []),
            est2.get("dictado_txt") or "",
        ]).lower()
        assert "dictan" in blob2 or "dictad" in blob2  # Dictando / Dictado
        p["rec"].write_text("false\n", encoding="utf-8")
        pidf = Path(os.environ["FLOW_LEXA_VOZ_PID"])
        pidf.parent.mkdir(parents=True, exist_ok=True)
        pidf.write_text(str(os.getpid()) + "\n", encoding="utf-8")
        est3 = lexa.estado()
        assert est3["clave"] == "escuchando"
        assert "Lexa" in (est3.get("texto") or "") or any(
            "lexa" in (m or "").lower() for m in (est3.get("modos") or [])
        )
        pidf.write_text("1\n", encoding="utf-8")  # pid 1 may be vivo; usamos uno muerto
        pidf.write_text("99999999\n", encoding="utf-8")
        est4 = lexa.estado()
        assert est4["clave"] != "escuchando"


def test_modo_charla_deshabilitado_si_no_hay_binario():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        os.environ.pop("FLOW_LEXA_MODO_CHARLA", None)
        from flow_lexa import lexa
        assert lexa.modo_charla_cmd() is None
        motivo = lexa.modo_charla_motivo()
        assert "voz-modo-charla" in motivo
        stub = Path(tmp) / "voz-modo-charla"
        stub.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        stub.chmod(0o755)
        os.environ["FLOW_LEXA_MODO_CHARLA"] = str(stub)
        assert lexa.modo_charla_cmd() == stub
        assert lexa.modo_charla_motivo() == ""
        os.environ.pop("FLOW_LEXA_MODO_CHARLA", None)


def test_dictado_escribe_solo_tres_claves_con_bak():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["cfg"].write_text(
            "# comentario\nZONA=Denver\nDICTADO_ESC=1\nVOZ_HABLA=1\n"
            "DICTADO_IDIOMA=auto\n",
            encoding="utf-8",
        )
        from flow_lexa import dictado
        d = dictado.leer()
        assert d["DICTADO_ESC"] == "1"
        assert d["DICTADO_MANOS_LIBRES"] == "1"
        assert d["DICTADO_MAX_SEGUNDOS"] == "300"
        dictado.guardar({
            "DICTADO_ESC": "0",
            "DICTADO_MANOS_LIBRES": "0",
            "DICTADO_MAX_SEGUNDOS": "0",
        })
        bak = Path(str(p["cfg"]) + ".bak")
        assert bak.is_file()
        assert "ZONA=Denver" in bak.read_text(encoding="utf-8")
        nuevo = p["cfg"].read_text(encoding="utf-8")
        assert "ZONA=Denver" in nuevo
        assert "VOZ_HABLA=1" in nuevo
        assert "# comentario" in nuevo
        assert "DICTADO_IDIOMA=auto" in nuevo
        assert "DICTADO_ESC=0" in nuevo
        assert "DICTADO_MANOS_LIBRES=0" in nuevo
        assert "DICTADO_MAX_SEGUNDOS=0" in nuevo
        assert not p["cfg"].with_name(p["cfg"].name + ".tmp").exists()
        otra = dictado.leer()
        assert otra["DICTADO_ESC"] == "0"
        assert otra["DICTADO_MAX_SEGUNDOS"] == "0"
        try:
            dictado.guardar({"ZONA": "no"})
            raise AssertionError("no debía escribir ZONA")
        except ValueError:
            pass
        assert "ZONA=Denver" in p["cfg"].read_text(encoding="utf-8")
        modo = stat.S_IMODE(p["cfg"].stat().st_mode)
        assert modo == 0o600


def test_dictado_test_no_toca_config_real():
    os.environ["FLOW_LEXA_TEST"] = "1"
    real = _home_login() / ".config" / "voz" / "config.txt"
    bak = Path(str(real) + ".bak")
    mt = real.stat().st_mtime_ns if real.exists() else 0
    bak_m = bak.stat().st_mtime_ns if bak.exists() else 0
    from flow_lexa import dictado
    try:
        dictado.guardar({"DICTADO_ESC": "0"}, path=real)
        raise AssertionError("guardar en config real debía fallar")
    except RuntimeError:
        pass
    assert (real.stat().st_mtime_ns if real.exists() else 0) == mt
    assert (bak.stat().st_mtime_ns if bak.exists() else 0) == bak_m


def test_gasto_mes_suma_log_o_solo_hoy():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["gasto"].write_text(json.dumps({
            "fecha": "2026-10-24", "usd": 0.01, "llamadas": 2,
        }) + "\n", encoding="utf-8")
        from flow_lexa import gasto
        g = gasto.leer_gasto_mes()
        assert g["usd"] == 0.01
        assert g["origen_mes"] == "log_diario"
        assert g["nota_mes"] == ""
        assert g["usd_mes"] == 0.01
        log = Path(os.environ["FLOW_LEXA_GASTO_LOG"])
        log.write_text(
            json.dumps({"fecha": "2026-10-01", "usd": 0.04}) + "\n"
            + json.dumps({"fecha": "2026-10-10", "usd": 0.02}) + "\n"
            + json.dumps({"fecha": "2026-09-30", "usd": 9.99}) + "\n",
            encoding="utf-8",
        )
        g2 = gasto.leer_gasto_mes()
        assert g2["origen_mes"] == "log_diario"
        assert g2["nota_mes"] == ""
        # 0.04 + 0.02 + hoy 0.01
        assert abs(g2["usd_mes"] - 0.07) < 1e-9
        assert g2["tope_mes"] == 60.0
        assert "tope_dia" not in g2


def test_inicio_tareas_pendientes_y_resumen_mes():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        llamadas.guardar(
            titulo="Cierre con Ana",
            fecha="2026-10-24T10:00:00",
            duracion=180,
            resumen="Papeles",
            tareas=[
                {"texto": "Mandar informe", "hecha": 0, "responsable": "Yo"},
                {"texto": "Ya hecho", "hecha": 1, "responsable": "Ana"},
            ],
        )
        llamadas.guardar(
            titulo="Clase",
            fecha="2026-09-01T10:00:00",
            duracion=600,
            tareas=[{"texto": "Vieja", "hecha": 0, "responsable": "Yo"}],
        )
        mes = llamadas.resumen_mes()
        assert mes["n"] == 1
        assert mes["minutos"] == 3
        pend = llamadas.tareas_pendientes()
        textos = [t["texto"] for t in pend]
        assert "Mandar informe" in textos
        assert "Ya hecho" not in textos
        yo = [t for t in pend if t["texto"] == "Mandar informe"][0]
        assert yo["responsable"] == "Yo"
        assert yo["llamada"] == "Cierre con Ana"
        assert llamadas.marcar_tarea(yo["id"], True)
        pend2 = llamadas.tareas_pendientes()
        assert "Mandar informe" not in [t["texto"] for t in pend2]


def test_buscar_global_llamadas_dictados_snippets():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import buscar, llamadas, store
        p["hist"].write_text(json.dumps({
            "fecha": "2026-10-24T12:00:00",
            "app": "LibreWolf",
            "texto": "abrí el mail de Ana",
        }) + "\n", encoding="utf-8")
        llamadas.guardar(
            titulo="Reunión Ana",
            fecha="2026-10-24T09:00:00",
            duracion=60,
            resumen="Seguimiento de la reunión del martes",
            tareas=[{"texto": "Llamar a Ana", "hecha": 0, "responsable": "Yo"}],
        )
        store.agregar_snippet("firma-ana", "Saludos,\nAna")
        hits = buscar.buscar("ana")
        tipos = {h["tipo"] for h in hits}
        assert {"llamada", "dictado"}.issubset(tipos) or {"llamada", "dictado", "snippet"}.issubset(tipos) or "llamada" in tipos
        assert any(h["tipo"] == "llamada" for h in hits)
        assert any(h["tipo"] == "dictado" for h in hits)
        assert any(h.get("pagina") in ("grabaciones", "dictado", "historial") for h in hits)
        # q vacío ahora muestra destinos/acciones de la paleta
        assert buscar.buscar("") 
        assert buscar.buscar("xyzzy-no-esta-qqq") == [] or all(
            h.get("tipo") in ("ir", "accion") for h in buscar.buscar("xyzzy-no-esta-qqq")
        )


def test_ui_lexa_dictado_inicio_y_ctrl_k():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    src_lexa = (ROOT / "flow_lexa" / "lexa.py").read_text(encoding="utf-8")
    css = (ROOT / "flow_lexa" / "css.py").read_text(encoding="utf-8")
    from flow_lexa import textos as tx
    assert any(c == "lexa" and t == "Lexa" for c, t, _i in tx.NAV)
    assert "_pag_lexa" in src
    assert tx.MODO_CHARLA == "Modo charla"
    assert tx.ULTIMAS_ORDENES == "Últimas órdenes"
    assert tx.LO_QUE_MAS.startswith("Lo que más")
    assert not hasattr(tx, "LEXA_APRENDIO")
    assert tx.BTN_GRABAR == "Grabar"
    assert tx.BTN_GRABAR_CLASE == "Grabar clase"
    assert tx.OLVIDAR == "Olvidar lo aprendido"
    assert "Duración máxima" in tx.LLAMADAS_MAX
    assert "lexa.ATAJOS" in src
    assert "SUPER+SHIFT+C" in src_lexa
    assert "SUPER+SHIFT+H" in src_lexa
    assert tx.AT_DOBLE_TOQUE == "Doble toque" and "AT_DOBLE_TOQUE" in src_lexa
    assert tx.KPI_DICTADO_HOY == "Dictado hoy"
    assert tx.KPI_ORDENES_HOY == "Órdenes Lexa hoy"
    assert tx.KPI_LLAMADAS_MES == "Llamadas del mes"
    assert tx.HOY_LEER == "Leer en voz alta"
    assert "_pag_tareas" in src
    assert any(c == "agenda" and t == "Agenda" for c, t, _i in tx.NAV)
    assert "DICTADO_ESC" in src
    assert "DICTADO_MANOS_LIBRES" in src
    assert "DICTADO_MAX_SEGUNDOS" in src
    assert tx.ESC_CANCELA.startswith("Esc cancela")
    assert tx.MANOS_LIBRES == "Manos libres"
    assert "KEY_k" in src and "KEY_K" in src
    assert "KEY_Escape" in src
    assert "_abrir_buscar" in src
    assert "_cerrar_buscar" in src
    assert "FLOW_LEXA_MOSTRAR_BUSCAR" in src
    assert "buscar-vidrio" in css
    assert "buscar-fondo" in css
    assert "punto-estado" in css
    assert "label.kbd" in css
    from flow_lexa.motion import PAGINAS_ORDEN
    assert "lexa" in PAGINAS_ORDEN
    assert PAGINAS_ORDEN.index("lexa") == 1
    assert PAGINAS_ORDEN.index("agenda") == 2
