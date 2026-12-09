"""Claves API: guardar enmascarado, probar con red mockeada, nunca loguear valor entero."""
import io
import json
import os
import stat
import tempfile
import urllib.error
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


class _Resp:
    def __init__(self, code=200, body=b'{"ok":true}'):
        self.status = code
        self.code = code
        self._body = body

    def read(self, n=-1):
        if n is None or n < 0:
            out, self._body = self._body, b""
            return out
        out, self._body = self._body[:n], self._body[n:]
        return out

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_enmascarar_solo_ultimos_4():
    from flow_lexa import claves
    assert claves.enmascarar("abcdefghij") == "…ghij"
    m = claves.enmascarar("gsk_ABCDEFGHIJKLMNOPQRSTUV")
    assert m == "…STUV"
    assert "ABCDEF" not in m
    assert claves.enmascarar("") == ""


def test_guardar_anthropic_env_chmod_600():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import claves, paths
        clave = "A" * 20 + "XYZ9"
        info = claves.guardar_anthropic(clave)
        env = Path(paths.voz_env_path())
        assert env.is_file()
        assert stat.S_IMODE(env.stat().st_mode) == 0o600
        assert "LEXA_ANTHROPIC_KEY=" in env.read_text(encoding="utf-8")
        assert clave in env.read_text(encoding="utf-8")
        assert info["mascara"].endswith("XYZ9")
        assert clave not in info["mascara"]
        # upsert preserva otras vars
        env.write_text("OTRA=1\nLEXA_ANTHROPIC_KEY=vieja\n", encoding="utf-8")
        claves.guardar_anthropic("B" * 20 + "ZZZZ")
        txt = env.read_text(encoding="utf-8")
        assert "OTRA=1" in txt
        assert "LEXA_ANTHROPIC_KEY=" + "B" * 20 + "ZZZZ" in txt
        assert p  # entorno


def test_guardar_groq_credentials_y_env():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import claves, paths
        cred = Path(paths.hyprwhspr_credentials())
        # preexistente
        cred.parent.mkdir(parents=True, exist_ok=True)
        cred.write_text(json.dumps({"openai": "keep-me", "groq": "old"}), encoding="utf-8")
        clave = "gsk_" + ("C" * 40) + "LAST"
        info = claves.guardar_groq(clave)
        data = json.loads(cred.read_text(encoding="utf-8"))
        assert data["openai"] == "keep-me"
        assert data["groq"] == clave
        assert stat.S_IMODE(cred.stat().st_mode) == 0o600
        env = Path(paths.voz_env_path()).read_text(encoding="utf-8")
        assert "GROQ_API_KEY=" + clave in env
        assert info["mascara"].endswith("LAST")
        assert clave not in info["mascara"]


def test_probar_anthropic_groq_mock_red():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import claves

        def ok(req, timeout):
            assert timeout <= 8.5
            return _Resp(200)

        def bad(req, timeout):
            raise urllib.error.HTTPError(
                "https://x", 401, "no", {}, io.BytesIO(b"invalid api key")
            )

        def down(req, timeout):
            raise urllib.error.URLError("network down")

        claves.set_http(ok)
        try:
            assert claves.probar_anthropic("k" * 20) == claves.OK
            assert claves.probar_groq("k" * 20) == claves.OK
            assert claves.mensaje_prueba(claves.OK) == "Funciona"
        finally:
            claves.set_http(None)

        claves.set_http(bad)
        try:
            assert claves.probar_anthropic("k" * 20) == claves.INVALIDA
            assert claves.probar_groq("k" * 20) == claves.INVALIDA
            assert claves.mensaje_prueba(claves.INVALIDA) == "Clave inválida"
        finally:
            claves.set_http(None)

        claves.set_http(down)
        try:
            assert claves.probar_anthropic("k" * 20) == claves.SIN_RED
            assert claves.mensaje_prueba(claves.SIN_RED) == "Sin conexión"
        finally:
            claves.set_http(None)

        assert claves.probar_anthropic("corta") == claves.INVALIDA


def test_estado_sistema_cargar_clave_sin_exponer():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import estado_sistema as es
        filas = es.chequear_todo(mocks={
            "microfono": lambda: True,
            "hyprwhspr": lambda: True,
            "groq": lambda: {},
            "anthropic": lambda: "/tmp/no-anthropic-tanda1.env",
            "ydotool": lambda _n: "/bin/true",
            "piper": lambda _n: "/bin/true",
            "gcal": lambda: True,
        })
        by = {f["id"]: f for f in filas}
        assert by["groq"]["estado"] == es.MAL
        assert by["groq"].get("accion") == "cargar_clave"
        assert by["anthropic"].get("accion") == "cargar_clave"
        blob = json.dumps(filas)
        assert "gsk_" not in blob


def test_detectar_proveedor_ia():
    from flow_lexa import claves
    assert claves.detectar_proveedor("sk-ant-abc") == "anthropic"
    assert claves.detectar_proveedor("sk-or-v1-abc") == "openrouter"
    assert claves.detectar_proveedor("AIzaSyXYZ") == "gemini"
    assert claves.detectar_proveedor(" sk-proj-abc ") == "openai"
    assert claves.detectar_proveedor("") == ""
    assert claves.detectar_proveedor("gsk_abc") == ""


def test_detectar_coincide_con_voz_llm():
    sys.path.insert(0, str(ROOT.parent / "voice" / "bin"))
    import voz_llm
    from flow_lexa import claves
    for k in ("sk-ant-1", "sk-or-1", "AIza1", "sk-1", "xx", ""):
        assert claves.detectar_proveedor(k) == voz_llm.detectar_proveedor(k)


def test_guardar_ia_escribe_lexa_ia_y_compat_anthropic():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import claves, paths
        env = paths.voz_env_path()
        env.parent.mkdir(parents=True, exist_ok=True)
        env.write_text("OTRA=1\n", encoding="utf-8")
        k = "sk-ant-" + "q" * 20
        info = claves.guardar_ia("anthropic", k, modelo="claude-x")
        txt = env.read_text(encoding="utf-8")
        assert "LEXA_IA_PROVEEDOR=anthropic" in txt
        assert f"LEXA_IA_KEY={k}" in txt
        assert f"LEXA_ANTHROPIC_KEY={k}" in txt
        assert "LEXA_IA_MODELO=claude-x" in txt
        assert "OTRA=1" in txt
        assert info["mascara"] == claves.enmascarar(k) and k not in info["mascara"]
        assert stat.S_IMODE(env.stat().st_mode) == 0o600
        assert claves.tiene_ia()
        # cambiar a openai: no toca LEXA_ANTHROPIC_KEY, limpia modelo/url
        claves.guardar_ia("openai", "sk-" + "z" * 20)
        c = claves.leer_ia()
        assert c["proveedor"] == "openai" and c["modelo"] == "" and c["url"] == ""


def test_guardar_ia_ollama_sin_clave_url_defecto_y_validaciones():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import claves
        claves.guardar_ia("ollama")
        c = claves.leer_ia()
        assert c["proveedor"] == "ollama" and c["url"] == "http://localhost:11434/v1"
        assert claves.tiene_ia()
        for args in (("anthropic", "corta"), ("compatible", ""), ("nada", "x" * 20)):
            try:
                claves.guardar_ia(*args)
                assert False, args
            except ValueError:
                pass


def test_leer_ia_arranca_con_lexa_anthropic_key():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import claves, paths
        env = paths.voz_env_path()
        env.parent.mkdir(parents=True, exist_ok=True)
        env.write_text("LEXA_ANTHROPIC_KEY=sk-ant-" + "a" * 20 + "\n", encoding="utf-8")
        assert claves.leer_ia()["proveedor"] == "anthropic"
        assert claves.tiene_ia()


def test_sin_nada_configurado_no_hay_proveedor_ni_se_rompe():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import ajustes, claves, doctor, estado_sistema as es
        assert claves.leer_ia()["proveedor"] == ""
        assert not claves.tiene_ia() and not claves.tiene_anthropic()
        assert ajustes.proveedor() == ""
        fila = es.chequear_anthropic(env_fn=lambda: {"proveedor": "", "key": ""})
        assert fila["estado"] == es.MAL and fila["accion"] == "cargar_clave"
        assert "LEXA_ANTHROPIC_KEY" not in fila["detalle"] and "Gemini" in fila["detalle"]
        assert doctor._chequeo_limpieza(tiene_ia_fn=lambda: False)["estado"] == doctor.AVISO


def test_mensajes_sin_ia_son_neutros():
    from flow_lexa import textos as tx
    for m in (tx.ERR_FALTA_KEY, tx.FALTA_KEY_TRANS, tx.SIST_IA_FALTA, tx.SIST_ANTHROPIC_FALTA):
        assert "LEXA_ANTHROPIC_KEY" not in m and "Gemini" in m
    from flow_lexa.textos_en import EN
    for k in ("ERR_FALTA_KEY", "FALTA_KEY_TRANS", "SIST_IA_FALTA", "SIST_ANTHROPIC_FALTA"):
        assert "LEXA_ANTHROPIC_KEY" not in EN[k] and "Gemini" in EN[k]


def test_selector_gemini_primero_claude_segundo():
    from flow_lexa import claves, textos as tx
    assert claves.PROVEEDORES_IA[:2] == ("gemini", "anthropic")
    assert tx.IA_PROVEEDORES[0] == "Gemini" and tx.IA_PROVEEDORES[1] == "Claude"
    assert len(tx.IA_PROVEEDORES) == len(claves.PROVEEDORES_IA)
    assert claves.URL_CLAVE_IA["gemini"] == "https://aistudio.google.com/apikey"


def test_probar_ia_headers_por_proveedor():
    from flow_lexa import claves
    vistos = []

    def fake(req, timeout):
        vistos.append(req)
        return _Resp(200)
    claves.set_http(fake)
    try:
        assert claves.probar_ia("openai", "sk-" + "a" * 20) == claves.OK
        assert vistos[-1].full_url == "https://api.openai.com/v1/models"
        assert vistos[-1].get_header("Authorization").startswith("Bearer sk-")
        assert claves.probar_ia("gemini", "AIza" + "b" * 20) == claves.OK
        assert vistos[-1].full_url == "https://generativelanguage.googleapis.com/v1beta/openai/models"
        assert claves.probar_ia("ollama") == claves.OK
        assert vistos[-1].full_url == "http://localhost:11434/v1/models"
        assert vistos[-1].get_header("Authorization") is None
        assert claves.probar_ia("compatible", "", "http://x:1/v1/") == claves.OK
        assert vistos[-1].full_url == "http://x:1/v1/models"
        assert claves.probar_ia("anthropic", "sk-ant-" + "c" * 20) == claves.OK
        assert vistos[-1].get_header("X-api-key")
        assert claves.probar_ia("openai", "corta") == claves.INVALIDA
    finally:
        claves.set_http(None)


def test_voz_premium_xai():
    from flow_lexa import claves
    with tempfile.TemporaryDirectory() as d:
        env = Path(d) / "xai.env"
        cfg = Path(d) / "config.txt"
        cfg.write_text("LEXA_CIUDAD=Denver\n", encoding="utf-8")
        assert not claves.tiene_xai(env)
        try:
            claves.guardar_xai("corta", env)
            assert False
        except ValueError:
            pass
        info = claves.guardar_xai("xai-" + "a" * 20, env)
        assert info["mascara"].endswith("aaaa") and "xai-aaaa" not in info["mascara"]
        assert stat.S_IMODE(env.stat().st_mode) == 0o600
        assert claves.tiene_xai(env)
        assert not claves.voz_premium_activa(cfg)
        claves.poner_voz_premium(True, cfg)
        assert claves.voz_premium_activa(cfg)
        claves.poner_voz_premium(True, cfg)
        assert cfg.read_text().count("VOZ_TTS") == 1 and "LEXA_CIUDAD=Denver" in cfg.read_text()
        claves.poner_voz_premium(False, cfg)
        assert not claves.voz_premium_activa(cfg) and "LEXA_CIUDAD=Denver" in cfg.read_text()
        vistos = []

        def ok(req, timeout):
            vistos.append(req)
            return _Resp(200)

        claves.set_http(ok)
        try:
            assert claves.probar_xai("x" * 20) == claves.OK
            assert vistos[-1].full_url == "https://api.x.ai/v1/models"
            assert claves.probar_xai("corta") == claves.INVALIDA
        finally:
            claves.set_http(None)
