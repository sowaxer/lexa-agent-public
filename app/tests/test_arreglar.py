"""Tests de arreglar.py y de las filas IA / atajos de estado_sistema. Todo mockeado.
Correr: FLOW_LEXA_TEST=1 python3 -c "import tests.test_arreglar as m; m.test_x()"
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["FLOW_LEXA_TEST"] = "1"
os.environ.setdefault("FLOW_LEXA_IDIOMA", "es")


def _entorno(tmp):
    tmp = Path(tmp)
    os.environ["HOME"] = str(tmp / "home")
    os.environ["XDG_CONFIG_HOME"] = str(tmp / "xdg-config")
    os.environ["FLOW_LEXA_VOZ_ENV"] = str(tmp / "voz.env")
    for k in ("LEXA_ENV", "VOZ_ENV", "LEXA_IA_PROVEEDOR", "LEXA_IA_KEY", "LEXA_ANTHROPIC_KEY"):
        os.environ.pop(k, None)
    (tmp / "home").mkdir(parents=True, exist_ok=True)
    return tmp


class Run:
    """subprocess falso: guarda los comandos; rc por clave 'systemctl --user cat X' etc."""

    def __init__(self, rcs=None, activos=()):
        self.cmds = []
        self.rcs = rcs or {}
        self.activos = set(activos)

    def __call__(self, cmd):
        self.cmds.append(list(cmd))
        txt = " ".join(cmd)
        if "is-active" in cmd:
            return (0, "active\n") if cmd[-1] in self.activos else (3, "inactive\n")
        for k, rc in self.rcs.items():
            if k in txt:
                return rc, ""
        return 0, ""

    def corrio(self, *partes):
        return any(all(p in " ".join(c) for p in partes) for c in self.cmds)


def _sin_sudo(run):
    assert not any("sudo" in " ".join(c) for c in run.cmds)


def test_bloqueado_en_modo_prueba_sin_inyectar():
    from flow_lexa import arreglar
    for f in (arreglar.arreglar_hyprwhspr, arreglar.arreglar_microfono, arreglar.arreglar_ydotool):
        ok, msg = f()
        assert ok is False and msg


def test_hyprwhspr_reinicia_servicio_caido():
    from flow_lexa import arreglar
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "config.json"
        cfg.write_text("{}")
        r = Run()
        ok, msg = arreglar.arreglar_hyprwhspr(run=r, which=lambda n: "/bin/" + n, config_fn=lambda: cfg)
        assert ok, msg
        assert r.corrio("systemctl --user restart hyprwhspr")
        _sin_sudo(r)


def test_hyprwhspr_ya_activo_no_reinicia():
    from flow_lexa import arreglar
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "config.json"
        cfg.write_text("{}")
        r = Run(activos=["hyprwhspr"])
        ok, msg = arreglar.arreglar_hyprwhspr(run=r, which=lambda n: "/bin/" + n, config_fn=lambda: cfg)
        assert ok and not r.corrio("restart")


def test_hyprwhspr_sin_config_corre_el_script_y_reinicia():
    from flow_lexa import arreglar
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "falta.json"
        r = Run()
        ok, msg = arreglar.arreglar_hyprwhspr(
            run=r, which=lambda n: "/bin/" + n, config_fn=lambda: cfg,
            script_fn=lambda: Path("/x/voz-hyprwhspr-config"))
        assert ok, msg
        assert r.cmds.index(["/x/voz-hyprwhspr-config"]) < r.cmds.index(["systemctl", "--user", "restart", "hyprwhspr"])
        _sin_sudo(r)
        # el script falla → no reinicia y avisa
        r2 = Run(rcs={"voz-hyprwhspr-config": 1})
        ok, msg = arreglar.arreglar_hyprwhspr(
            run=r2, which=lambda n: "/bin/" + n, config_fn=lambda: cfg,
            script_fn=lambda: Path("/x/voz-hyprwhspr-config"))
        assert not ok and not r2.corrio("restart")


def test_hyprwhspr_no_instalado_dice_paru():
    from flow_lexa import arreglar
    r = Run(rcs={"systemctl --user cat": 1})
    ok, msg = arreglar.arreglar_hyprwhspr(run=r, which=lambda n: None, config_fn=lambda: Path("/no/existe"))
    from flow_lexa import distro
    assert not ok and distro.comando_hyprwhspr() in msg
    assert not r.corrio("restart")


def test_microfono_reinicia_pipewire_y_wireplumber():
    from flow_lexa import arreglar
    r = Run()
    ok, _ = arreglar.arreglar_microfono(run=r)
    assert ok
    assert r.cmds == [["systemctl", "--user", "restart", "pipewire", "pipewire-pulse", "wireplumber"]]
    r = Run(rcs={"restart": 1})
    ok, msg = arreglar.arreglar_microfono(run=r)
    assert not ok and "systemctl --user restart" in msg


def test_ydotool_activa_servicio_y_avisa_grupo():
    from flow_lexa import arreglar
    r = Run()
    ok, msg = arreglar.arreglar_ydotool(run=r, which=lambda n: "/bin/ydotool", grupos_fn=lambda: {"input"})
    assert ok, msg
    assert r.corrio("systemctl --user enable --now ydotool")
    _sin_sudo(r)
    r = Run()
    ok, msg = arreglar.arreglar_ydotool(run=r, which=lambda n: "/bin/ydotool", grupos_fn=lambda: {"wheel"})
    assert not ok
    assert "sudo usermod -aG input $USER" in msg  # solo texto, no se ejecuta
    _sin_sudo(r)


def test_ydotool_sin_binario_o_sin_servicio():
    from flow_lexa import arreglar
    r = Run()
    ok, msg = arreglar.arreglar_ydotool(run=r, which=lambda n: None, grupos_fn=lambda: {"input"})
    assert not ok and r.cmds == []
    r = Run(rcs={"systemctl --user cat": 1})
    ok, msg = arreglar.arreglar_ydotool(run=r, which=lambda n: "/bin/ydotool", grupos_fn=lambda: {"input"})
    assert not ok and not r.corrio("enable --now")


def test_piper_solo_mensaje():
    from flow_lexa import arreglar
    ok, msg = arreglar.arreglar_piper(which=lambda n: None)
    assert not ok and "install.sh" in msg
    ok, _ = arreglar.arreglar_piper(which=lambda n: "/bin/piper")
    assert ok
    assert arreglar.es_automatico("piper") is False


def test_atajos_instala_y_no_pisa():
    from flow_lexa import arreglar
    estado = {"inc": False}

    class A:
        pass
    import flow_lexa.atajos_hypr as ah
    llamadas = []

    def inst(out=print):
        llamadas.append(1)
        estado["inc"] = True
        return 0
    orig = ah.tiene_include
    ah.tiene_include = lambda archivos: estado["inc"]
    try:
        ok, msg = arreglar.arreglar_atajos(instalar_fn=inst, archivos_fn=lambda: [("x", "t", "conf")])
        assert ok and llamadas == [1]
        ok, msg = arreglar.arreglar_atajos(instalar_fn=inst, archivos_fn=lambda: [("x", "t", "conf")])
        assert ok  # ya estaban
        estado["inc"] = False
        ok, msg = arreglar.arreglar_atajos(instalar_fn=lambda out=print: (out("ya tenés los tuyos"), 0)[1],
                                           archivos_fn=lambda: [])
        assert not ok
    finally:
        ah.tiene_include = orig


def test_ejecutar_desconocido_y_todo():
    from flow_lexa import arreglar
    ok, msg = arreglar.ejecutar("nada")
    assert not ok and msg
    ok, mal, msg = arreglar.ejecutar_todo([{"id": "x", "estado": "verde", "arreglo": "microfono"}])
    assert (ok, mal) == (0, 0)
    # en modo prueba los automáticos fallan sin tocar nada, piper (no auto) se salta
    ok, mal, msg = arreglar.ejecutar_todo([
        {"id": "microfono", "estado": "rojo", "arreglo": "microfono"},
        {"id": "piper", "estado": "amarillo", "arreglo": "piper"},
    ])
    assert (ok, mal) == (0, 1) and "0" in msg


def _fila_ia(tmp, contenido=None, env=None):
    from flow_lexa import estado_sistema as es
    p = Path(tmp) / "voz.env"
    if contenido is not None:
        p.write_text(contenido)
    return es.chequear_anthropic(env_path_fn=lambda: p, env_fn=lambda: env or {"proveedor": "", "key": ""})


def test_fila_ia_proveedores_y_nunca_la_clave():
    from flow_lexa import estado_sistema as es
    with tempfile.TemporaryDirectory() as tmp:
        _entorno(tmp)
        f = _fila_ia(tmp)
        assert f["estado"] == es.MAL and f["accion"] == "cargar_clave" and f["clave_tipo"] == "ia"
        sec = "SECRETO" + "z" * 20
        f = _fila_ia(tmp, f"LEXA_IA_PROVEEDOR=openai\nLEXA_IA_KEY={sec}\n")
        assert f["estado"] == es.OK and "ChatGPT" in f["detalle"] and f["accion"] is None
        assert sec not in json.dumps(f)
        f = _fila_ia(tmp, f"LEXA_ANTHROPIC_KEY={sec}\n")
        assert f["estado"] == es.OK and "Claude" in f["detalle"]
        f = _fila_ia(tmp, "LEXA_IA_PROVEEDOR=ollama\n")
        assert f["estado"] == es.OK and "Ollama" in f["detalle"] and f["detalle"].count("clave") == 1
        f = _fila_ia(tmp, "LEXA_IA_PROVEEDOR=gemini\nLEXA_IA_KEY=\n")
        assert f["estado"] == es.MAL
        f = _fila_ia(tmp, "", env={"proveedor": "openrouter", "key": sec})
        assert f["estado"] == es.OK and sec not in json.dumps(f)


def test_fila_atajos():
    from flow_lexa import estado_sistema as es
    f = es.chequear_atajos(archivos_fn=lambda: [])
    assert f["estado"] == es.AVISO and f["arreglo"] is None
    f = es.chequear_atajos(archivos_fn=lambda: [(Path("hyprland.conf"), "bind = SUPER, A, exec, x\n", "conf")])
    assert f["estado"] == es.AVISO and f["arreglo"] == "atajos"
    f = es.chequear_atajos(archivos_fn=lambda: [(Path("hyprland.conf"), "source = ~/.config/hypr/flow-lexa-binds.conf\n", "conf")])
    assert f["estado"] == es.OK


def test_chequear_todo_marca_arreglos():
    from flow_lexa import estado_sistema as es
    with tempfile.TemporaryDirectory() as tmp:
        _entorno(tmp)
        filas = es.chequear_todo(mocks={
            "microfono": lambda: False, "hyprwhspr": lambda: False,
            "groq": lambda: {}, "anthropic": lambda: Path(tmp) / "no.env",
            "ydotool": lambda _n: None, "piper": lambda _n: None, "gcal": lambda: False,
            "atajos": lambda: [(Path("h.conf"), "", "conf")],
        })
        by = {f["id"]: f for f in filas}
        assert [f["id"] for f in filas] == list(es.IDS)
        assert by["hyprwhspr"]["arreglo"] == "hyprwhspr" and by["hyprwhspr"]["auto"]
        assert by["microfono"]["auto"] and by["ydotool"]["auto"] and by["atajos"]["auto"]
        assert by["piper"]["arreglo"] == "piper" and not by["piper"]["auto"]
        assert not by["groq"].get("arreglo") and not by["anthropic"].get("arreglo")
        assert not by["gcal"].get("auto")
        for f in filas:
            assert "sudo" not in (f.get("comando") or "").lower() or f["id"] == "ydotool"
