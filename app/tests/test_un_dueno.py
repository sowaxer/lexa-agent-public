"""Un solo dueño: gasto (uso.jsonl) y diccionario (diccionario.txt). Funciones sueltas, HOME falso."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "app"))
sys.path.insert(0, str(RAIZ / "service"))
sys.path.insert(0, str(RAIZ / "dictation" / "bin"))
sys.path.insert(0, str(RAIZ / "voice" / "bin"))


def _entorno(tmp):
    tmp = Path(tmp)
    os.environ["FLOW_LEXA_TEST"] = "1"
    os.environ["HOME"] = str(tmp / "home")
    for k, d in (("XDG_CONFIG_HOME", "cfg"), ("XDG_DATA_HOME", "data"),
                 ("XDG_CACHE_HOME", "cache"), ("XDG_STATE_HOME", "state")):
        os.environ[k] = str(tmp / d)
    (tmp / "cfg" / "voz").mkdir(parents=True, exist_ok=True)
    for k in ("VOZ_DICCIONARIO", "FLOW_LEXA_DICCIONARIO", "VOZ_CORRECCIONES", "FLOW_LEXA_CORRECCIONES",
              "FLOW_LEXA_HYPRWHSPR_CONFIG", "VOZ_HYPRWHSPR_CONFIG"):
        os.environ.pop(k, None)
    bot = tmp / "bot"
    bot.mkdir(exist_ok=True)
    os.environ["LEXA_BOT_DATA"] = str(bot)
    os.environ["LEXA_BOT_HOY"] = "2026-03-15"
    os.environ["LEXA_BOT_BUDGET_USD"] = "1"
    os.environ["VOZ_GASTO"] = str(tmp / "no-existe-legacy")
    os.environ["LEXA_AGENT_ROOT"] = str(RAIZ)   # voz_gasto encuentra service/ aunque otro test lo haya cargado de una copia
    return tmp


# ---------- diccionario ----------

def _hw(tmp, ov):
    hw = Path(tmp) / "xdg-hw.json"
    hw.write_text(json.dumps({"backend": "x", "word_overrides": ov}, indent=2) + "\n", encoding="utf-8")
    os.environ["FLOW_LEXA_HYPRWHSPR_CONFIG"] = str(hw)
    return hw


def test_sincronizar_importa_y_no_borra():
    with tempfile.TemporaryDirectory(prefix="un-dueno.") as t:
        tmp = _entorno(t)
        hw = _hw(tmp, {"clod": "Claude", "itin": "ITIN"})
        txt = tmp / "cfg" / "voz" / "diccionario.txt"
        txt.write_text("# mío\nlexa|leksa = Lexa\n\nclod = Claude\n", encoding="utf-8")
        from flow_lexa import diccionario
        r = diccionario.sincronizar()
        assert r["importadas"] == 1
        assert "# mío" in txt.read_text(encoding="utf-8")
        assert ("itin", "ITIN") in diccionario.leer_txt(txt)
        ov = json.loads(hw.read_text(encoding="utf-8"))["word_overrides"]
        assert ov == {"clod": "Claude", "itin": "ITIN", "lexa": "Lexa", "leksa": "Lexa"}
        assert json.loads(hw.read_text(encoding="utf-8"))["backend"] == "x"
        assert Path(str(hw) + ".bak").is_file()
        # idempotente: segunda vez no importa nada más
        assert diccionario.sincronizar()["importadas"] == 0


def test_leer_junta_txt_y_overrides_y_guardar_quita_solo_lo_pedido():
    with tempfile.TemporaryDirectory(prefix="un-dueno.") as t:
        tmp = _entorno(t)
        hw = _hw(tmp, {"itin": "ITIN"})
        txt = tmp / "cfg" / "voz" / "diccionario.txt"
        txt.write_text("# nota\na|b = Bien\n", encoding="utf-8")
        from flow_lexa import diccionario
        pares = diccionario.leer()
        assert pares == [("a", "Bien"), ("b", "Bien"), ("itin", "ITIN")]
        # el usuario saca "b" y suma "z"
        diccionario.guardar([("a", "Bien"), ("itin", "ITIN"), ("z", "Zeta")])
        t2 = txt.read_text(encoding="utf-8")
        assert "# nota" in t2 and "a=Bien" in t2 and "b" not in t2.replace("Bien", "")
        assert ("z", "Zeta") in diccionario.leer_txt(txt) and ("itin", "ITIN") in diccionario.leer_txt(txt)
        assert json.loads(hw.read_text(encoding="utf-8"))["word_overrides"] == {"a": "Bien", "itin": "ITIN", "z": "Zeta"}


def test_hw_explicito_sin_txt_mantiene_comportamiento_viejo():
    with tempfile.TemporaryDirectory(prefix="un-dueno.") as t:
        tmp = _entorno(t)
        hw = _hw(tmp, {"clod": "Claude"})
        from flow_lexa import diccionario
        diccionario.guardar([("x", "Y")], path=hw)
        assert not (tmp / "cfg" / "voz" / "diccionario.txt").exists()
        assert diccionario.leer(path=hw) == [("x", "Y")]


def test_script_sincronizar_usa_la_misma_funcion():
    with tempfile.TemporaryDirectory(prefix="un-dueno.") as t:
        tmp = _entorno(t)
        hw = _hw(tmp, {"viejo": "Viejo"})
        txt = tmp / "d.txt"
        txt.write_text("nuevo = Nuevo\n", encoding="utf-8")
        env = dict(os.environ, VOZ_DICCIONARIO=str(txt), VOZ_CORRECCIONES=str(tmp / "no.txt"),
                   VOZ_HYPRWHSPR_CONFIG=str(hw), LEXA_AGENT_ROOT=str(RAIZ))
        r = subprocess.run([str(RAIZ / "dictation" / "bin" / "voz-sincronizar-diccionario")],
                           env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        ov = json.loads(hw.read_text(encoding="utf-8"))["word_overrides"]
        assert ov == {"viejo": "Viejo", "nuevo": "Nuevo"}
        assert "viejo" in txt.read_text(encoding="utf-8")


# ---------- gasto ----------

def test_gasto_voz_gasto_lee_por_el_dueno_y_tope_corta():
    with tempfile.TemporaryDirectory(prefix="un-dueno.") as t:
        tmp = _entorno(t)
        uso = Path(os.environ["LEXA_BOT_DATA"]) / "uso.jsonl"
        filas = [
            {"ts": "2026-03-15T10:00:00", "usd": 0.25, "input_tokens": 10, "output_tokens": 5},
            {"ts": "2026-03-02T10:00:00", "usd": 0.5},
            {"ts": "2026-02-20T10:00:00", "usd": 9},
        ]
        uso.write_text("\n".join(json.dumps(f) for f in filas) + "\nbasura\n", encoding="utf-8")
        import voz_gasto
        voz_gasto._migrado_marcado = True
        e = voz_gasto.leer()
        assert e["usd"] == 0.25 and e["usd_mes"] == 0.75 and e["llamadas"] == 1
        assert e["entrada"] == 10 and e["salida"] == 5
        from lexa_bot import gasto as g
        assert g.gasto_mes(uso, date(2026, 3, 15)) == 0.75
        assert g.resumen_dia(uso, date(2026, 3, 15))["usd_mes"] == 0.75
        # tope: 0.75 de 1 → permite; con 1.0 → corta
        os.environ["VOZ_HABLA_PRUEBA"] = "1"
        voz_gasto._avisar = lambda *a, **k: None
        assert voz_gasto.permitir("t") is True
        with open(uso, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": "2026-03-16T00:00:00", "usd": 0.3}) + "\n")
        assert voz_gasto.permitir("t") is False


def test_gasto_app_lee_uso_jsonl_con_el_lector_del_dueno():
    with tempfile.TemporaryDirectory(prefix="un-dueno.") as t:
        tmp = _entorno(t)
        p = tmp / "uso.jsonl"
        p.write_text(json.dumps({"ts": "2026-03-15T01:00:00", "usd": 0.1}) + "\n{roto\n"
                     + json.dumps({"ts": "2026-03-15T02:00:00", "usd": 0.2}) + "\n", encoding="utf-8")
        from flow_lexa import gasto
        e = gasto.leer_gasto(path=p, dia="2026-03-15")
        assert e["llamadas"] == 2 and abs(e["usd"] - 0.3) < 1e-9


def test_scripts_instalados_encuentran_el_repo_por_config_voz_repo():
    """Copiados a ~/.local/bin y con el clone en cualquier carpeta: gasto y clima lo hallan por ~/.config/voz/repo."""
    import shutil
    with tempfile.TemporaryDirectory(prefix="repo-guardado.") as t:
        home = Path(t) / "home"
        bin_ = home / ".local" / "bin"
        bin_.mkdir(parents=True)
        for d in ("dictation/bin", "voice/bin"):
            for f in (RAIZ / d).iterdir():
                if f.is_file():
                    shutil.copy2(f, bin_ / f.name)
        (home / ".config" / "voz").mkdir(parents=True)
        (home / ".config" / "voz" / "repo").write_text(str(RAIZ) + "\n", encoding="utf-8")
        env = {"HOME": str(home), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "TMPDIR": t,
               "LEXA_BOT_DATA": str(Path(t) / "bot")}
        codigo = ("import sys; sys.path.insert(0, %r); import voz_gasto; voz_gasto._ensure_llm_gasto(); "
                  "import importlib.machinery as m, importlib.util as u, sys; l = m.SourceFileLoader('clima', %r); c = u.module_from_spec(u.spec_from_loader('clima', l)); l.exec_module(c); "
                  "print(c._servicio())") % (str(bin_), str(bin_ / "voz-clima"))
        r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, env=env, cwd=t, timeout=60)
        assert r.returncode == 0, r.stderr
        assert r.stdout.strip() == str(RAIZ / "service")
