"""Guía de primer uso: detección del sistema y validación de claves (HTTP simulado)."""
import io
import urllib.error

from flow_lexa import arranque, claves


class _Resp:
    def __init__(self, code=200):
        self.status = code

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return b"{}"


def _det(env, hw=False, mic=True):
    return arranque.detectar_sistema(env=env, hyprwhspr_fn=lambda: hw, microfono_fn=lambda: mic)


def test_pasos_son_ocho():
    assert len(arranque.PASOS) == 8
    assert arranque.PASOS[-1] == "dictado"


def test_hyprland_con_hyprwhspr():
    d = _det({"HYPRLAND_INSTANCE_SIGNATURE": "abc", "XDG_CURRENT_DESKTOP": "Hyprland"}, hw=True)
    assert d["escritorio"] == "hyprland" and d["f12"] and d["dictado"]
    assert d["mensaje"] == "Hyprland detectado: F12 y dictado disponibles."
    assert d["microfono"] and "detectado" in d["mic_mensaje"]


def test_hyprland_sin_hyprwhspr():
    d = _det({"XDG_CURRENT_DESKTOP": "Hyprland", "HYPRLAND_INSTANCE_SIGNATURE": "x"}, hw=False)
    assert d["f12"] and not d["dictado"]
    assert "hyprwhspr" in d["mensaje"]


def test_gnome_y_derivados():
    d = _det({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}, mic=False)
    assert d["nombre"] == "GNOME" and not d["f12"] and not d["dictado"]
    assert d["mensaje"].startswith("GNOME detectado: la app funciona")
    assert not d["microfono"]
    assert _det({"XDG_CURRENT_DESKTOP": "KDE"})["nombre"] == "KDE Plasma"


def test_desconocido_y_entorno_vacio():
    d = _det({})
    assert d["escritorio"] == "" and "la app funciona" in d["mensaje"]
    d2 = _det({"XDG_CURRENT_DESKTOP": "Raro"})
    assert d2["nombre"] == "Raro"


def test_deteccion_nunca_falla():
    def boom():
        raise RuntimeError("x")
    d = arranque.detectar_sistema(env={}, hyprwhspr_fn=boom, microfono_fn=boom)
    assert d["hyprwhspr"] is False and d["microfono"] is False


def test_validar_anthropic_pide_models_con_headers():
    vistos = []

    def http(req, timeout):
        vistos.append(req)
        return _Resp(200)

    claves.set_http(http)
    try:
        assert arranque.probar_clave("anthropic", "sk-ant-" + "x" * 20) == claves.OK
    finally:
        claves.set_http(None)
    req = vistos[0]
    assert req.full_url == "https://api.anthropic.com/v1/models"
    assert req.get_method() == "GET"
    h = {k.lower(): v for k, v in req.header_items()}
    assert h["x-api-key"].startswith("sk-ant-")
    assert h["anthropic-version"] == "2023-06-01"


def test_validar_xai_bearer():
    vistos = []
    claves.set_http(lambda req, t: vistos.append(req) or _Resp(200))
    try:
        assert arranque.probar_clave("xai", "xai-" + "z" * 20) == claves.OK
    finally:
        claves.set_http(None)
    assert vistos[0].full_url == "https://api.x.ai/v1/models"


def test_validar_groq_bearer():
    vistos = []
    claves.set_http(lambda req, t: vistos.append(req) or _Resp(200))
    try:
        assert arranque.probar_clave("groq", "gsk_" + "y" * 20) == claves.OK
    finally:
        claves.set_http(None)
    req = vistos[0]
    assert req.full_url == "https://api.groq.com/openai/v1/models"
    h = {k.lower(): v for k, v in req.header_items()}
    assert h["authorization"].startswith("Bearer gsk_")


def test_validar_invalida_y_sin_conexion():
    def mala(req, t):
        raise urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO(b"invalid"))

    def caida(req, t):
        raise urllib.error.URLError("down")

    for tipo in ("anthropic", "groq"):
        claves.set_http(mala)
        try:
            assert arranque.probar_clave(tipo, "k" * 20) == claves.INVALIDA
        finally:
            claves.set_http(None)
        claves.set_http(caida)
        try:
            assert arranque.probar_clave(tipo, "k" * 20) == claves.SIN_RED
        finally:
            claves.set_http(None)


def test_resumen_lineas():
    vals = [v for _, v in arranque.resumen_lineas({"idioma": "en", "anthropic": True, "obsidian": "/x"})]
    assert "English" in vals and "/x" in vals
