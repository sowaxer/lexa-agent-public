"""Cerebro (captura, diario, buscar), gastos unificados y resúmenes.
Fakes: Anthropic/LLM, ~/cerebro temporal, estadísticas falsas.
Nunca red real, ni mic, ni configs vivas, ni el ~/cerebro real.
"""
import json
import os
import stat
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso, _home_login  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


def _vault(tmp, p=None):
    p = p or _entorno(tmp)
    raiz = p["cerebro"]
    (raiz / "Inbox").mkdir(parents=True, exist_ok=True)
    (raiz / "Proyectos").mkdir(parents=True, exist_ok=True)
    (raiz / "Ideas").mkdir(parents=True, exist_ok=True)
    (raiz / "Automatizaciones").mkdir(parents=True, exist_ok=True)
    (raiz / "Diario").mkdir(parents=True, exist_ok=True)
    return p, raiz


def test_captura_nota_inbox_front_matter_y_enlaces():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p, raiz = _vault(tmp)
        (raiz / "Proyectos" / "Plan-Lexa.md").write_text("# Plan Lexa\n", encoding="utf-8")
        os.environ["FLOW_LEXA_AHORA"] = "2026-10-24T13:37:00-04:00"
        from flow_lexa import cerebro, paths
        assert paths.cerebro_raiz() == raiz
        assert paths.cerebro_dir() == raiz / "Inbox"
        r = cerebro.guardar_nota("revisar Plan Lexa para el inbox", origen="cli")
        assert r["ok"] is True
        dest = r["path"]
        assert dest.parent == raiz / "Inbox"
        assert dest.name.startswith("2026-10-24-1337-")
        assert dest.name.endswith(".md")
        txt = dest.read_text(encoding="utf-8")
        assert txt.startswith("---")
        assert "fecha: 2026-10-24 13:37" in txt
        assert "origen: cli" in txt
        assert "[[Plan-Lexa]]" in txt
        modo = stat.S_IMODE(dest.stat().st_mode)
        assert modo == 0o600
        src = (ROOT / "flow_lexa" / "cerebro.py").read_text(encoding="utf-8")
        assert '"git"' not in src and "'git'" not in src
        assert "git add" not in src and "git commit" not in src


def test_captura_rechaza_clave_y_no_escribe():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p, raiz = _vault(tmp)
        from flow_lexa import cerebro
        inbox = raiz / "Inbox"
        antes = list(inbox.glob("*.md"))
        r = cerebro.guardar_nota("password: hunter2hunter2 y la key sk-" + ("a" * 24))
        assert r["ok"] is False
        assert r["sensible"] is True
        assert "clave" in r["aviso"].lower() or "contraseña" in r["aviso"].lower()
        assert list(inbox.glob("*.md")) == antes
        r2 = cerebro.ordenar_ia("api_key: supersecreto123")
        assert r2["ok"] is False
        assert r2.get("sensible") is True


def test_ordenar_ia_fake_propone_antes_de_guardar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p, raiz = _vault(tmp)
        from flow_lexa import cerebro
        r = cerebro.ordenar_ia("una idea para automatizar el mail")
        assert r["ok"] is True
        prop = r["propuesta"]
        assert prop["titulo"]
        assert 1 <= len(prop["etiquetas"]) <= 3
        assert prop["carpeta"] in cerebro.CARPETAS_DESTINO
        assert list((raiz / "Inbox").glob("*.md")) == []
        g = cerebro.guardar_nota(
            "una idea para automatizar el mail",
            origen="cli", propuesta=prop,
        )
        assert g["ok"] is True
        assert g["path"].is_file()
        from flow_lexa.app import main
        rc = main(["nota", "hola mundo"])
        assert rc == 0
        rc2 = main(["nota", "segunda nota", "--ia"])
        assert rc2 == 0
        rc3 = main(["nota"])
        assert rc3 == 2


def test_diario_preserva_texto_del_usuario():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p, raiz = _vault(tmp)
        os.environ["FLOW_LEXA_AHORA"] = "2026-10-24T22:10:00-04:00"
        from flow_lexa import diario, llamadas, tareas
        p["hist"].write_text(json.dumps({
            "fecha": "2026-10-24T12:00:00", "app": "kitty",
            "texto": "dicté treinta palabras de prueba acá mismo",
        }) + "\n", encoding="utf-8")
        p["est"].write_text(json.dumps({
            "fecha": "2026-10-24T12:00:00", "app": "kitty",
            "palabras": 8, "segundos": 12,
        }) + "\n", encoding="utf-8")
        p["log"].write_text(
            "2026-10-24 09:00:00 | abrí gmail | OK: gmail\n",
            encoding="utf-8",
        )
        lid = llamadas.guardar(
            titulo="Cierre",
            fecha="2026-10-24T10:00:00",
            duracion=180,
            resumen="Papeles del mes",
            tareas=[{"texto": "Mandar informe", "hecha": 1, "responsable": "Yo"}],
        )
        llamadas.enviar_cerebro(lid)
        tareas.crear("Llamar a Ana", vencimiento="2026-10-24", recordar=False)
        dest = raiz / "Diario" / "2026-10-24.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(
            "# Sábado 24 de octubre\n\nNotas personales secretas del usuario.\n",
            encoding="utf-8",
        )
        out = diario.escribir()
        assert out == dest
        txt = dest.read_text(encoding="utf-8")
        assert "Notas personales secretas del usuario." in txt
        assert diario.MARCA_INICIO in txt and diario.MARCA_FIN in txt
        i, j = txt.find(diario.MARCA_INICIO), txt.find(diario.MARCA_FIN)
        auto = txt[i:j]
        assert "Palabras dictadas" in auto
        assert "Órdenes de Lexa" in auto
        assert "abrí gmail" in auto
        assert "Cierre" in auto or "cierre" in auto.lower()
        assert "Mandar informe" in auto or "Llamar a Ana" in auto
        assert "Gasto" in auto
        # segundo write no duplica el bloque ni borra al usuario
        diario.escribir()
        txt2 = dest.read_text(encoding="utf-8")
        assert txt2.count(diario.MARCA_INICIO) == 1
        assert "Notas personales secretas del usuario." in txt2
        from flow_lexa.app import main
        assert main(["diario"]) == 0


def test_buscar_cerebro_solo_lectura_abre_con_stub():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p, raiz = _vault(tmp)
        (raiz / ".git").mkdir()
        (raiz / ".git" / "secret.md").write_text("token sk-no-debe-salir", encoding="utf-8")
        (raiz / "Proyectos" / "Plan-Lexa.md").write_text(
            "# Plan Lexa\n\narquitectura del vault\n", encoding="utf-8",
        )
        from flow_lexa import buscar, cerebro
        hits = cerebro.buscar("arquitectura")
        assert hits
        assert hits[0]["tipo"] == "nota"
        assert "Plan" in hits[0]["titulo"]
        assert not any("secret" in (h.get("sub") or "") for h in hits)
        abiertos = []
        cerebro.set_abrir(lambda path: abiertos.append(str(path)) or True)
        try:
            assert cerebro.abrir(hits[0]["path"]) is True
            assert abiertos and "Plan-Lexa.md" in abiertos[0]
        finally:
            cerebro.set_abrir(None)
        todos = buscar.buscar("arquitectura")
        assert any(h.get("tipo") == "nota" for h in todos)


def test_gastos_unificados_groq_estimado_y_avisos():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        p["gasto"].write_text(json.dumps({
            "fecha": "2026-10-24", "usd": 2.40, "llamadas": 3,
        }) + "\n", encoding="utf-8")
        log = Path(os.environ["FLOW_LEXA_GASTO_LOG"])
        log.write_text(
            json.dumps({"fecha": "2026-10-01", "usd": 28.0}) + "\n"
            + json.dumps({"fecha": "2026-10-10", "usd": 22.0}) + "\n",
            encoding="utf-8",
        )
        p["est"].write_text(
            json.dumps({
                "fecha": "2026-10-24T10:00:00", "app": "kitty",
                "palabras": 150, "segundos": 3600,
            }) + "\n"
            + json.dumps({
                "fecha": "2026-10-10T10:00:00", "app": "kitty",
                "palabras": 300,
            }) + "\n",
            encoding="utf-8",
        )
        from flow_lexa import gasto
        assert abs(gasto.segundos_dictado({"palabras": 150}) - 60.0) < 1e-9
        assert abs(gasto.segundos_dictado({"segundos": 12}) - 12) < 1e-9
        u = gasto.unificado()
        assert u["presupuesto"] == 60.0
        assert u["hoy"]["groq"] > 0
        # 1 h * 0.04
        assert abs(u["hoy"]["groq"] - 0.04) < 1e-9
        assert u["hoy"]["claude_texto"] >= 2.39
        assert u["mes_p"]["total"] > 50.0
        assert u["fraccion"] > 0.8
        assert any("80" in a or "presupuesto" in a.lower() for a in u["avisos"])
        assert "ESTIMACIÓN" in u["nota_groq"] or "estimación" in u["nota_groq"].lower()
        assert u["proyeccion"] > 0
        assert gasto.groq_usd_hora() == 0.04


def test_resumir_texto_fake_y_umbral_003():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        d = resumen.resumir_texto("transcripción corta de prueba", tipo="ejecutivo")
        assert d["ok"] is True
        assert "prueba" in d["texto"].lower() or "Resumen" in d["texto"]
        p = resumen.resumir_texto("puntos", tipo="puntos")
        assert p["ok"] is True
        assert "-" in p["texto"] or "Punto" in p["texto"]
        m = resumen.resumir_texto("mail", tipo="mail")
        assert m["ok"] is True
        assert "Hola" in m["texto"] or "seguimiento" in m["texto"].lower()
        # umbral: forzar estimado alto
        old = resumen.usd_turno()
        os.environ["FLOW_LEXA_USD_TURNO"] = "0.05"
        try:
            # recargar estimado usa env
            c = resumen.resumir_texto("hola", tipo="ejecutivo")
            assert c.get("pide_confirmar") is True
            assert c["ok"] is False
            c2 = resumen.resumir_texto("hola", tipo="ejecutivo", confirmar_usd=True)
            assert c2["ok"] is True
        finally:
            os.environ.pop("FLOW_LEXA_USD_TURNO", None)
        src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8") + (ROOT / "flow_lexa" / "textos.py").read_text(encoding="utf-8")
        assert "nunca se envía" in src.lower() or "NUNCA" in src or "nunca se envía" in src
        # el overlay de resumir no tiene botón Enviar (sí hay Enviar a mi cerebro en llamadas)
        assert "_al_copiar_resumir" in src
        assert "KEY_n" in src and "KEY_N" in src


def test_papelera_nota_y_no_toca_cerebro_real():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p, raiz = _vault(tmp)
        from flow_lexa import cerebro, papelera, paths
        r = cerebro.guardar_nota("nota para tirar")
        dest = r["path"]
        assert dest.is_file()
        pid = papelera.tirar_nota(dest)
        assert pid
        assert not dest.exists()
        assert papelera.restaurar(pid)
        assert dest.is_file() or any((raiz / "Inbox").glob("*.md"))
        real = _home_login() / "cerebro"
        assert paths.es_ruta_real_protegida(real)
        try:
            cerebro.guardar_nota("no", raiz=real)
            raise AssertionError("no debía escribir en el cerebro real")
        except RuntimeError:
            pass


def test_ui_gastos_diario_captura_y_resumir():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    from flow_lexa import textos as tx
    # Gastos ya no es página del menú: el estimado Groq vive en Lexa
    assert not any(c == "gastos" for c, _t, _i in tx.NAV)
    assert "unificado()" in src or "gasto.unificado" in src
    assert tx.HOY_RESUMEN == "Resumen del día"
    assert tx.CAL_ORDENAR_IA == "Ordenar con IA"
    assert tx.CAPTURA_RAPIDA == "Captura rápida"
    assert tx.HIST_HOY == "Los de hoy"
    assert tx.HIST_PEGAR == "Pegar texto"
    assert "FLOW_LEXA_MOSTRAR_NOTA" in src
    assert "FLOW_LEXA_MOSTRAR_RESUMIR" in src
    assert "FLOW_LEXA_MOSTRAR_DIARIO" in src
    assert "groq_usd_hora" in src
    from flow_lexa.app import USO
    assert "nota" in USO
    assert "diario" in USO
    from flow_lexa.motion import PAGINAS_ORDEN
    assert "gastos" not in PAGINAS_ORDEN
    assert "lexa" in PAGINAS_ORDEN
    from flow_lexa import css
    assert "overlay-dialogo" in css.CSS
    from flow_lexa import resumen
    assert resumen.USD_AVISO_TEXTO == 0.03
    from flow_lexa import gasto
    assert gasto.GROQ_USD_HORA == 0.04
    assert gasto.presupuesto_mes() == 60.0


def test_parece_secreto_formatos_modernos():
    from flow_lexa import cerebro
    claves = [
        "sk-ant-api03-" + "Ab1_" * 8,
        "gsk_" + "a1B2" * 8,
        "xai-" + "a1B2" * 8,
        "sk-proj-" + "Zz9_" * 8,
    ]
    for k in claves:
        assert cerebro.parece_secreto("mi clave es " + k), k
    assert not cerebro.parece_secreto("la tarea sk-8 y el xai de ayer")
