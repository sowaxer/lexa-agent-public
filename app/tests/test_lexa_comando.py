"""Tests del comando `lexa` (bin/lexa), `lexa config` y `lexa doctor`. Todo falso, sin tocar el HOME real.
Correr: bash t1.sh test_lexa_comando
"""
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
os.environ["FLOW_LEXA_TEST"] = "1"
os.environ.setdefault("FLOW_LEXA_IDIOMA", "es")

DESTINOS = [
    "app/bin/flow-lexa", "dictation/bin/voz-test-dictado", "voice/bin/voz", "dictation/bin/voz-gasto",
    "dictation/bin/voz-estadisticas", "dictation/bin/voz-sincronizar-diccionario", "voice/bin/voz-barra",
]


def _repo_falso(tmp):
    """Repo con el shim real y destinos que solo hacen eco de su nombre y argumentos."""
    raiz = Path(tmp) / "repo"
    (raiz / "bin").mkdir(parents=True)
    (raiz / "bin" / "lexa").write_bytes((REPO / "bin" / "lexa").read_bytes())
    (raiz / "bin" / "lexa").chmod(0o755)
    (raiz / "app" / "flow_lexa").mkdir(parents=True)
    (raiz / "app" / "flow_lexa" / "__init__.py").write_text('__version__ = "9.9.9"\n')
    for rel in DESTINOS:
        p = raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f'#!/usr/bin/env bash\necho "{rel} $*"\n')
        p.chmod(0o755)
    return raiz


def _lexa(raiz, *args, link=None, env=None):
    e = dict(os.environ, HOME=str(Path(raiz).parent / "home"), LEXA_PYTHON="echo")
    e.update(env or {})
    exe = link or (raiz / "bin" / "lexa")
    r = subprocess.run([str(exe), *args], capture_output=True, text=True, env=e, timeout=20)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def test_shim_despacha():
    with tempfile.TemporaryDirectory() as tmp:
        raiz = _repo_falso(tmp)
        casos = {
            (): "app/bin/flow-lexa",
            ("hub",): "app/bin/flow-lexa",
            ("tareas", "--json"): "app/bin/flow-lexa tareas --json",
            ("hoy",): "app/bin/flow-lexa hoy",
            ("atajos", "instalar"): "app/bin/flow-lexa atajos instalar",
            ("dictar", "test"): "dictation/bin/voz-test-dictado",
            ("hablar", "hola"): "voice/bin/voz hola",
            ("gasto",): "dictation/bin/voz-gasto",
            ("estadisticas",): "dictation/bin/voz-estadisticas",
            ("diccionario", "sync"): "dictation/bin/voz-sincronizar-diccionario",
            ("barra",): "voice/bin/voz-barra",
        }
        for args, esperado in casos.items():
            rc, out, err = _lexa(raiz, *args)
            assert rc == 0 and out == esperado, (args, rc, out, err)


def test_shim_sigue_symlink():
    with tempfile.TemporaryDirectory() as tmp:
        raiz = _repo_falso(tmp)
        link = Path(tmp) / "home" / ".local" / "bin" / "lexa"
        link.parent.mkdir(parents=True)
        link.symlink_to(raiz / "bin" / "lexa")
        rc, out, _ = _lexa(raiz, "gasto", link=link)
        assert (rc, out) == (0, "dictation/bin/voz-gasto")
        assert _lexa(raiz, "--version", link=link)[1] == "lexa 9.9.9"


def test_shim_cae_a_local_bin():
    with tempfile.TemporaryDirectory() as tmp:
        raiz = _repo_falso(tmp)
        (raiz / "voice/bin/voz-barra").unlink()
        rc, _, err = _lexa(raiz, "barra")
        assert rc == 127 and "voz-barra" in err
        lb = Path(tmp) / "home" / ".local" / "bin"
        lb.mkdir(parents=True)
        (lb / "voz-barra").write_text('#!/usr/bin/env bash\necho local-barra\n')
        (lb / "voz-barra").chmod(0o755)
        assert _lexa(raiz, "barra")[1] == "local-barra"


def test_shim_ayuda_y_uso():
    with tempfile.TemporaryDirectory() as tmp:
        raiz = _repo_falso(tmp)
        rc, out, _ = _lexa(raiz, "--help")
        assert rc == 0 and "lexa doctor" in out and "lexa config" in out
        assert _lexa(raiz, "dictar")[0] == 2
        assert _lexa(raiz, "diccionario")[0] == 2


def test_shim_doctor_config_van_a_python():
    with tempfile.TemporaryDirectory() as tmp:
        raiz = _repo_falso(tmp)  # LEXA_PYTHON=echo: vemos qué ejecutaría
        assert _lexa(raiz, "doctor", "--json", "--arreglar")[1] == "-m flow_lexa.cli doctor --json --arreglar"
        assert _lexa(raiz, "config", "--json")[1] == "-m flow_lexa.cli config --json"


def _entorno(tmp):
    tmp = Path(tmp)
    (tmp / "home").mkdir(exist_ok=True)
    for k in list(os.environ):
        if k.startswith(("FLOW_LEXA_", "VOZ_", "LEXA_")) and k not in ("FLOW_LEXA_TEST", "FLOW_LEXA_IDIOMA"):
            os.environ.pop(k)
    for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        os.environ.pop(k, None)
    os.environ["HOME"] = str(tmp / "home")
    return tmp


def test_raiz_config_orden():
    from flow_lexa import paths
    with tempfile.TemporaryDirectory() as tmp:
        tmp = _entorno(tmp)
        assert paths.raiz_config() == tmp / "home" / ".config" / "voz"
        os.environ["XDG_CONFIG_HOME"] = str(tmp / "x")
        assert paths.raiz_config() == tmp / "x" / "voz"
        os.environ["VOZ_CONFIG_DIR"] = str(tmp / "v")
        assert paths.raiz_config() == tmp / "v"
        os.environ["FLOW_LEXA_CONFIG_DIR"] = str(tmp / "f")
        assert paths.raiz_config() == tmp / "f"
        os.environ["LEXA_CONFIG_DIR"] = str(tmp / "l")
        assert paths.raiz_config() == tmp / "l"


def test_config_json_home_falso():
    from flow_lexa import cli
    with tempfile.TemporaryDirectory() as tmp:
        tmp = _entorno(tmp)
        cfg = tmp / "home" / ".config" / "voz"
        cfg.mkdir(parents=True)
        (cfg / "config.txt").write_text("x=1\n")
        (cfg / ".env").write_text("LEXA_ANTHROPIC_KEY=sk-ant-SECRETO\n")
        out = io.StringIO()
        assert cli.cmd_config(["--json"], out=out) == 0
        filas = {f["clave"]: f for f in json.loads(out.getvalue())}
        assert "SECRETO" not in out.getvalue()
        assert filas["config.txt"]["existe"] is True
        assert filas[".env"]["existe"] is True and filas[".env"]["ruta"] == str(cfg / ".env")
        assert filas["comandos.txt"]["existe"] is False
        assert filas["datos"]["ruta"] == str(tmp / "home" / ".local" / "share" / "flow-lexa")
        assert filas["historial"]["ruta"] == str(tmp / "home" / ".local" / "state" / "voz" / "historial.jsonl")
        assert filas["gasto_uso"]["ruta"].endswith(".local/share/lexa-bot/uso.jsonl")
        assert filas["hyprwhspr_config"]["ruta"].endswith(".config/hyprwhspr/config.json")
        texto = io.StringIO()
        cli.cmd_config([], out=texto)
        assert "config.txt" in texto.getvalue() and "SECRETO" not in texto.getvalue()


def _fila(id_, estado, comando=None, arreglo=None):
    return {"id": id_, "nombre": id_, "estado": estado, "detalle": "d", "comando": comando, "arreglo": arreglo}


def test_doctor_json_falta_algo():
    from flow_lexa import doctor
    with tempfile.TemporaryDirectory() as tmp:
        _entorno(tmp)
        filas = [_fila("microfono", "verde"), _fila("hyprwhspr", "rojo", "systemctl --user enable --now hyprwhspr", "hyprwhspr"),
                 _fila("piper", "amarillo", "x")]
        out = io.StringIO()
        rc = doctor.cmd_doctor(["--json"], filas=filas, audio_fn=lambda: ("ok", "ok"),
                               run=lambda c: (1, ""), which_fn=lambda n: None, out=out)
        d = json.loads(out.getvalue())
        por_id = {i["id"]: i for i in d["items"]}
        assert rc == 1 and d["resumen"]["ok"] is False and d["resumen"]["faltan"] == 1
        assert por_id["hyprwhspr"]["estado"] == "falta" and por_id["hyprwhspr"]["accion"] == __import__("flow_lexa.distro", fromlist=["x"]).comando_hyprwhspr(lambda n: None)
        assert por_id["piper"]["estado"] == "aviso" and por_id["microfono"]["estado"] == "ok"
        assert por_id["mic_mute"]["estado"] == "ok"


def test_doctor_todo_ok_y_mic_mute():
    from flow_lexa import doctor
    with tempfile.TemporaryDirectory() as tmp:
        tmp = _entorno(tmp)
        cfg = tmp / "home" / ".config" / "voz"
        cfg.mkdir(parents=True)
        (cfg / "config.txt").write_text("")
        (cfg / ".env").write_text("")
        filas = [_fila("microfono", "verde")]
        kw = dict(filas=filas, run=lambda c: (1, ""), which_fn=lambda n: "/x")
        out = io.StringIO()
        assert doctor.cmd_doctor(["--json"], audio_fn=lambda: ("ok", "ok"), out=out, **kw) == 0
        assert json.loads(out.getvalue())["resumen"]["faltan"] == 0
        out = io.StringIO()
        assert doctor.cmd_doctor([], audio_fn=lambda: ("mute", "mute"), out=out, **kw) == 1
        assert "[falta]" in out.getvalue() and "wpctl set-mute" in out.getvalue()


def test_doctor_arreglar_inyectado():
    from flow_lexa import doctor
    with tempfile.TemporaryDirectory() as tmp:
        _entorno(tmp)
        llamadas = []

        def falso(filas):
            llamadas.append([f["arreglo"] for f in filas if f["estado"] != "verde" and f["arreglo"]])
            return 1, 0, "listo"
        out = io.StringIO()
        rc = doctor.cmd_doctor(["--json", "--arreglar"], filas=[_fila("hyprwhspr", "rojo", "c", "hyprwhspr")],
                               audio_fn=lambda: ("ok", "ok"), run=lambda c: (1, ""), which_fn=lambda n: "/x",
                               arreglar_fn=falso, out=out)
        assert llamadas == [["hyprwhspr"]] and rc == 1
        assert json.loads(out.getvalue())["arreglos"] == {"ok": 1, "mal": 0, "mensaje": "listo"}


def test_cli_main_lexa_real():
    """python -m flow_lexa.cli config --json con HOME falso (proceso aparte, sin GTK)."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        home.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("FLOW_LEXA_", "VOZ_", "LEXA_", "XDG_"))}
        env.update(HOME=str(home), FLOW_LEXA_TEST="1", PYTHONPATH=str(ROOT))
        r = subprocess.run([sys.executable, "-m", "flow_lexa.cli", "config", "--json"],
                           capture_output=True, text=True, env=env, cwd=str(ROOT), timeout=30)
        assert r.returncode == 0, r.stderr
        assert any(f["clave"] == "config.txt" and not f["existe"] for f in json.loads(r.stdout))
