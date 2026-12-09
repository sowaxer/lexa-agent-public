"""Tests de la fase 1 con datos falsos. Nunca tocan historial/config reales.
Correr: python3 tests/test_fase1.py
"""
import json
import os
import pwd
import stat
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _home_login():
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def entorno_falso(tmp):
    tmp = Path(tmp)
    hist = tmp / "historial.jsonl"
    est = tmp / "estadisticas.jsonl"
    hw = tmp / "hyprwhspr.json"
    data = tmp / "data"
    gasto = tmp / "gasto-dia.json"
    cfg = tmp / "config.txt"
    os.environ["FLOW_LEXA_TEST"] = "1"
    os.environ["HOME"] = str(tmp / "home")
    os.environ["XDG_DATA_HOME"] = str(tmp / "xdg-data")
    os.environ["XDG_STATE_HOME"] = str(tmp / "xdg-state")
    os.environ["XDG_CACHE_HOME"] = str(tmp / "xdg-cache")
    os.environ["XDG_CONFIG_HOME"] = str(tmp / "xdg-config")
    os.environ["FLOW_LEXA_HISTORIAL"] = str(hist)
    os.environ["FLOW_LEXA_ESTADISTICAS"] = str(est)
    os.environ["FLOW_LEXA_HYPRWHSPR_CONFIG"] = str(hw)
    cred = tmp / "hyprwhspr-credentials"
    os.environ["FLOW_LEXA_HYPRWHSPR_CREDENTIALS"] = str(cred)
    os.environ["FLOW_LEXA_VOZ_ENV"] = str(tmp / "xdg-config" / "voz" / ".env")
    bot_data = tmp / "lexa-bot-data"
    bot_data.mkdir(parents=True, exist_ok=True)
    os.environ["LEXA_BOT_DATA"] = str(bot_data)
    os.environ["FLOW_LEXA_MODO_AUDIO"] = str(tmp / "run" / "lexa-modo-audio.json")
    (tmp / "run").mkdir(parents=True, exist_ok=True)
    (tmp / "xdg-config" / "voz").mkdir(parents=True, exist_ok=True)
    os.environ["FLOW_LEXA_DATA_DIR"] = str(data)
    os.environ["FLOW_LEXA_GASTO"] = str(gasto)
    os.environ["FLOW_LEXA_GASTO_LOG"] = str(tmp / "gasto.log")
    os.environ["FLOW_LEXA_CONFIG"] = str(cfg)
    os.environ["FLOW_LEXA_LOG"] = str(tmp / "log.txt")
    os.environ["FLOW_LEXA_VOZ_PID"] = str(tmp / "voz.pid")
    os.environ["FLOW_LEXA_CHARLA_LOCK"] = str(tmp / "charla.lock")
    os.environ["FLOW_LEXA_CHARLA_PID"] = str(tmp / "charla.pid")
    os.environ["FLOW_LEXA_HOY"] = "2026-10-24"
    os.environ.pop("FLOW_LEXA_MODO_CHARLA", None)
    os.environ["VOZ_HOY"] = "2026-10-24"
    os.environ.pop("FLOW_LEXA_WL_COPY", None)
    cerebro = tmp / "cerebro"
    cerebro.mkdir(parents=True, exist_ok=True)
    os.environ["FLOW_LEXA_CEREBRO"] = str(cerebro)
    docs = tmp / "documentos-llamadas"
    docs.mkdir(parents=True, exist_ok=True)
    os.environ["FLOW_LEXA_DOCUMENTOS"] = str(docs)
    (tmp / "home").mkdir(parents=True, exist_ok=True)
    return {
        "hist": hist, "est": est, "hw": hw, "data": data,
        "gasto": gasto, "cfg": cfg, "log": tmp / "log.txt",
        "gasto_log": tmp / "gasto.log",
        "bot_data": bot_data,
        "cerebro": cerebro,
        "documentos": docs,
    }


def _escribir_jsonl(path, filas):
    Path(path).write_text(
        "".join(json.dumps(f, ensure_ascii=False) + "\n" for f in filas),
        encoding="utf-8",
    )


def test_paths_usan_env():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        from flow_lexa import paths
        assert paths.historial_path() == p["hist"]
        assert paths.estadisticas_path() == p["est"]
        assert paths.hyprwhspr_config() == p["hw"]
        assert paths.data_dir() == p["data"]
        assert paths.hoy() == date(2026, 10, 24)


def test_historial_leer_buscar_borrar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _escribir_jsonl(p["hist"], [
            {"fecha": "2026-10-22T10:00:00-04:00", "app": "kitty", "texto": "hola mundo"},
            "esto no es json",
            {"fecha": "2026-10-23T11:00:00-04:00", "app": "LibreWolf", "texto": "abrí Gmail"},
            {"fecha": "2026-10-24T12:00:00-04:00", "app": "discord", "texto": "mandale un mail a papá"},
        ])
        from flow_lexa import historial
        todos = historial.leer()
        assert len(todos) == 3
        assert todos[0]["texto"].startswith("mandale")
        gmail = historial.buscar("gmail")
        assert len(gmail) == 1
        assert gmail[0]["app"] == "LibreWolf"
        acento = historial.buscar("GMAIL")
        assert len(acento) == 1
        assert historial.borrar(todos[1]) is True
        queda = historial.leer()
        assert [e["texto"] for e in queda] == ["mandale un mail a papá", "hola mundo"]
        # línea rota se conservó
        crudo = p["hist"].read_text(encoding="utf-8")
        assert "esto no es json" in crudo


def test_estadisticas_racha_y_grafico():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _escribir_jsonl(p["est"], [
            {"fecha": "2026-10-22T10:00:00", "app": "kitty", "palabras": 10, "fuente": "local"},
            {"fecha": "2026-10-23T10:00:00", "app": "kitty", "palabras": 20, "fuente": "claude"},
            {"fecha": "2026-10-24T10:00:00", "app": "discord", "palabras": 30, "fuente": "local"},
            {"fecha": "2026-10-24T11:00:00", "app": "kitty", "palabras": 5, "fuente": "edicion"},
        ])
        from flow_lexa import estadisticas
        e = estadisticas.calcular()
        assert e["racha_dias"] == 3
        assert e["palabras_total"] == 60  # sin edición
        assert e["palabras_hoy"] == 30
        assert e["wpm"] == 150
        assert e["minutos_ahorrados"] == round(60 / 40 - 60 / 150)
        assert len(e["por_dia"]) == 7
        assert e["por_dia"][-1] == ["2026-10-24", 30]
        assert e["por_dia"][0][0] == "2026-10-18"


def test_estadisticas_caen_al_historial():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _escribir_jsonl(p["hist"], [
            {"fecha": "2026-10-24T09:00:00", "app": "a", "texto": "uno dos tres"},
        ])
        from flow_lexa import estadisticas
        e = estadisticas.calcular()
        assert e["palabras_total"] == 3
        assert e["dictados_total"] == 1


def test_diccionario_backup_y_atomico():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["hw"].write_text(json.dumps({
            "transcription_backend": "onnx-asr",
            "word_overrides": {"clod": "Claude", "itin": "ITIN"},
        }, indent=2) + "\n", encoding="utf-8")
        from flow_lexa import diccionario
        pares = diccionario.leer()
        assert ("clod", "Claude") in pares
        diccionario.guardar([("clod", "Claude"), ("lexa", "Lexa")])
        bak = Path(str(p["hw"]) + ".bak")
        assert bak.is_file()
        viejo = json.loads(bak.read_text(encoding="utf-8"))
        assert viejo["word_overrides"]["itin"] == "ITIN"
        nuevo = json.loads(p["hw"].read_text(encoding="utf-8"))
        assert nuevo["transcription_backend"] == "onnx-asr"
        assert nuevo["word_overrides"] == {"clod": "Claude", "lexa": "Lexa"}
        assert not p["hw"].with_name(p["hw"].name + ".tmp").exists()


def test_snippets_y_estilos_sqlite():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        from flow_lexa import store
        sid = store.agregar_snippet("firma", "Saludos,\nNombre")
        assert sid > 0
        lista = store.listar_snippets()
        assert lista[0]["trigger"] == "firma"
        assert "Nombre" in lista[0]["expansion"]
        assert store.borrar_snippet(sid) is True
        assert store.listar_snippets() == []
        estilos = store.listar_estilos()
        tipos = {e["estilo"] for e in estilos}
        assert tipos == {"mail", "chat", "terminal", "codigo", "normal"}
        eid = store.agregar_estilo("class:cursor", "codigo")
        assert store.actualizar_estilo(eid, "class:cursor", "normal") is True
        assert store.borrar_estilo(eid) is True
        db = p["data"] / "flow-lexa.db"
        assert db.is_file()
        assert stat.S_IMODE(db.stat().st_mode) == 0o600


def test_gasto_solo_lectura():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["gasto"].write_text(json.dumps({
            "fecha": "2026-10-24", "usd": 0.0123, "llamadas": 4,
        }) + "\n", encoding="utf-8")
        p["cfg"].write_text("DICTADO_IDIOMA=es\n", encoding="utf-8")
        from flow_lexa import gasto
        g = gasto.leer_gasto()
        assert g["usd"] == 0.0123
        assert g["llamadas"] == 4
        assert gasto.leer_idioma() == "es"


def test_copiar_con_stub():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        stub = Path(tmp) / "wl-copy"
        clip = Path(tmp) / "clip"
        stub.write_text("#!/bin/sh\ncat > \"$FLOW_LEXA_CLIP\"\n", encoding="utf-8")
        stub.chmod(0o755)
        os.environ["FLOW_LEXA_WL_COPY"] = str(stub)
        os.environ["FLOW_LEXA_CLIP"] = str(clip)
        from flow_lexa import clipboard
        assert clipboard.copiar("hola lexa") is True
        assert clip.read_text(encoding="utf-8") == "hola lexa"


def test_no_escribe_hyprwhspr_real():
    os.environ["FLOW_LEXA_TEST"] = "1"
    real = _home_login() / ".config" / "hyprwhspr" / "config.json"
    bak = Path(str(real) + ".bak")
    mtime = real.stat().st_mtime if real.exists() else None
    bak_m = bak.stat().st_mtime if bak.exists() else None
    from flow_lexa import diccionario
    try:
        diccionario.guardar([("no", "debes")], path=real)
        raise AssertionError("guardar en config real debía fallar")
    except RuntimeError:
        pass
    assert (real.stat().st_mtime if real.exists() else None) == mtime
    assert (bak.stat().st_mtime if bak.exists() else None) == bak_m


def test_no_borra_historial_real():
    os.environ["FLOW_LEXA_TEST"] = "1"
    real = _home_login() / ".local" / "state" / "voz" / "historial.jsonl"
    mtime = real.stat().st_mtime if real.exists() else None
    from flow_lexa import historial
    try:
        historial.borrar({"fecha": "x", "texto": "y"}, path=real)
        # si el archivo no existe, borrar devuelve False sin escribir
    except RuntimeError:
        pass
    assert (real.stat().st_mtime if real.exists() else None) == mtime


def test_css_escala_fuente_y_esquinas():
    """Escala 1.2 (tipografía voice-first); el CSS recorta las esquinas."""
    from flow_lexa import css
    from flow_lexa.pildora import CSS as CSS_PILDORA
    assert css.ESCALA_FUENTE == 1.2
    assert css.CONTENIDO_MAX == 1600
    assert css.RADIO_BOTON == 8
    assert css.RADIO_TARJETA == 12
    assert css.px(14) == 17
    assert css.px(15) == 18
    assert css.px(13) == 16
    assert css.px(26) == 31
    assert f"border-radius: {css.RADIO_VENTANA}px" in css.CSS
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "set_overflow" in src and "HIDDEN" in src
    assert "HeaderBar" not in src and "WindowTitle" not in src
    assert "border-top-left-radius:" in css.CSS
    assert "border-bottom-left-radius:" in css.CSS
    assert "windowtitle" in css.CSS and "opacity: 0" in css.CSS
    assert f"font-size: {css.px(15)}px" in css.CSS
    assert f"font-size: {css.px(32)}px" in css.CSS
    assert f"font-size: {css.px(13)}px" in css.CSS
    assert f"min-width: {css.px(248)}px" in css.CSS
    assert f"min-width: {css.px(300)}px" in css.CSS
    assert f"font-size: {css.px(14)}px" in CSS_PILDORA
    assert f"font-size: {css.px(12)}px" in CSS_PILDORA
    assert f"font-size: {css.px(13.5)}px" in CSS_PILDORA
    assert "boton-ghost" in css.CSS or "boton-icono" in css.CSS
    assert "tema-oscuro" in css.CSS
    assert "rgba(255, 255, 255, 0.72)" in css.CSS or "rgba(255, 255, 255, 0.60)" in css.CSS
    assert "_aplicar_tema" in src
    assert "boton-principal" in src and "ARRANQUE_REABRIR" in src


def test_smoke_abre_y_cierra():
    """flow-lexa --smoke con env falso: abre y cierra, no toca config real."""
    real_hw = _home_login() / ".config" / "hyprwhspr" / "config.json"
    mt = real_hw.stat().st_mtime_ns if real_hw.exists() else 0
    with tempfile.TemporaryDirectory(prefix="flow-lexa-smoke.") as tmp:
        entorno_falso(tmp)
        env = dict(os.environ)
        r = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "flow-lexa"), "--smoke"],
            env=env,
            cwd=str(ROOT),
            timeout=20,
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, f"smoke={r.returncode}\nstdout={r.stdout}\nstderr={r.stderr}"
    assert (real_hw.stat().st_mtime_ns if real_hw.exists() else 0) == mt


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    ok = 0
    for nombre, fn in tests:
        try:
            fn()
        except Exception as err:
            print(f"MAL {nombre}: {err}")
        else:
            ok += 1
            print(f"OK  {nombre}")
    print()
    print(f"{ok}/{len(tests)} OK")
    sys.exit(0 if ok == len(tests) else 1)


def test_io_atomico_modo_sin_ventana_y_no_toca_el_padre():
    import stat
    import tempfile
    from pathlib import Path
    from flow_lexa import io_atomico
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        d = Path(tmp) / "Diario"
        d.mkdir()
        os.chmod(d, 0o755)
        antes = os.umask(0o022)
        try:
            vistos = []
            orig = os.replace

            def espia(a, b):
                vistos.append(stat.S_IMODE(os.stat(a).st_mode))
                return orig(a, b)
            os.replace = espia
            try:
                io_atomico.escribir_atomico(d / "x.md", "hola")
            finally:
                os.replace = orig
        finally:
            os.umask(antes)
        assert vistos == [0o600], vistos          # el tmp nunca fue legible por otros
        assert stat.S_IMODE((d / "x.md").stat().st_mode) == 0o600
        assert stat.S_IMODE(d.stat().st_mode) == 0o755  # el padre queda como estaba
        assert (d / "x.md").read_text(encoding="utf-8") == "hola"
