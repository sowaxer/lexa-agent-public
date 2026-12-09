"""Claves cifradas en el llavero: guardar, leer, migrar desde texto plano, sin llavero, excluida, borrar.

Usa un llavero falso (secreto.set_backend). El llavero real lo prueba test_llavero_real (solo si
LEXA_TEST_LLAVERO_REAL=1, dentro de un D-Bus y gnome-keyring propios: ver docs/claves-cifradas.md).
"""
import contextlib
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "voice" / "bin"))

IA = "sk-ant-api03-" + "x" * 30 + "AB12"
GROQ = "gsk_" + "g" * 30 + "CD34"
XAI = "xai-" + "z" * 30 + "EF56"


class LlaveroFalso:
    def __init__(self, ok=True, rompe_guardar=False):
        self.d, self.ok, self.rompe = {}, ok, rompe_guardar

    def disponible(self):
        return self.ok

    def leer(self, n):
        return self.d.get(n)

    def guardar(self, n, v):
        self.d[n] = "otra-cosa" if self.rompe else v

    def borrar(self, n):
        self.d.pop(n, None)


@contextlib.contextmanager
def entorno(llavero=None):
    """Carpeta falsa (XDG_CONFIG_HOME, .env, xai.env) + llavero falso. Restaura todo al salir."""
    from flow_lexa import secreto
    vs = secreto.cargar()
    antes = dict(os.environ)
    with tempfile.TemporaryDirectory(prefix="lexa-cifrado.") as tmp:
        cfg = Path(tmp) / "config"
        (cfg / "voz").mkdir(parents=True)
        # TODO lo que Lexa lee o borra cae adentro de tmp: casa, datos, estado y caché falsos.
        # (Sin esto, «Borrar mis datos» borraba los datos reales de la persona que corre los tests.)
        for k in list(os.environ):
            if k.startswith(("FLOW_LEXA_", "VOZ_", "LEXA_")) and k not in ("FLOW_LEXA_IDIOMA",):
                os.environ.pop(k)
        os.environ.update({
            "HOME": str(Path(tmp) / "casa"),
            "XDG_DATA_HOME": str(Path(tmp) / "datos"),
            "XDG_STATE_HOME": str(Path(tmp) / "estado"),
            "XDG_CACHE_HOME": str(Path(tmp) / "cache"),
            "FLOW_LEXA_HYPRWHSPR_CREDENTIALS": str(Path(tmp) / "datos" / "hyprwhspr" / "credentials"),
            "FLOW_LEXA_CEREBRO": str(Path(tmp) / "cerebro"),
            "XDG_CONFIG_HOME": str(cfg),
            "FLOW_LEXA_VOZ_ENV": str(cfg / "voz" / ".env"),
            "LEXA_ENV": str(cfg / "voz" / ".env"),
            "LEXA_XAI_ENV": str(cfg / "xai.env"),
            "FLOW_LEXA_TEST": "1",
        })
        for k in ("LEXA_SIN_LLAVERO", "LEXA_CLAVES_SIN_CIFRAR", "VOZ_ENV", "LEXA_IA_KEY",
                  "LEXA_IA_PROVEEDOR", "LEXA_ANTHROPIC_KEY", "GROQ_API_KEY", "XAI_API_KEY"):
            os.environ.pop(k, None)
        if llavero is None:
            os.environ["LEXA_SIN_LLAVERO"] = "1"
        vs.set_backend(llavero)
        try:
            yield cfg
        finally:
            vs.set_backend(None)
            os.environ.clear()
            os.environ.update(antes)


def _env(cfg):
    return cfg / "voz" / ".env"


# --- guardar ---------------------------------------------------------------

def test_guardar_ia_va_al_llavero_y_no_al_archivo():
    ll = LlaveroFalso()
    with entorno(ll) as cfg:
        from flow_lexa import claves
        _env(cfg).write_text("LEXA_BOT_BUDGET_USD=20\n", encoding="utf-8")
        info = claves.guardar_ia("anthropic", IA)
        texto = _env(cfg).read_text(encoding="utf-8")
        assert ll.d["LEXA_IA_KEY"] == IA and ll.d["LEXA_ANTHROPIC_KEY"] == IA
        assert IA not in texto, "la clave no puede quedar en texto plano"
        assert "LEXA_IA_PROVEEDOR=anthropic" in texto and "LEXA_BOT_BUDGET_USD=20" in texto
        assert stat.S_IMODE(_env(cfg).stat().st_mode) == 0o600
        assert IA not in str(info)


def test_guardar_groq_y_xai_cifradas():
    ll = LlaveroFalso()
    with entorno(ll) as cfg:
        from flow_lexa import claves
        cred = cfg / "hyprwhspr-credentials"
        claves.guardar_groq(GROQ, cred_path=cred, env_path=_env(cfg), config_path=cfg / "hw" / "config.json")
        claves.guardar_xai(XAI)
        assert ll.d["GROQ_API_KEY"] == GROQ and ll.d["XAI_API_KEY"] == XAI
        assert GROQ not in _env(cfg).read_text(encoding="utf-8")
        assert XAI not in (cfg / "xai.env").read_text(encoding="utf-8")
        # hyprwhspr (programa aparte) solo sabe leer su archivo: ahí sigue, decisión documentada
        assert GROQ in cred.read_text(encoding="utf-8")
        assert claves.tiene_xai()


# --- leer ------------------------------------------------------------------

def test_leer_desde_el_llavero_app_y_voz_llm():
    ll = LlaveroFalso()
    with entorno(ll) as cfg:
        from flow_lexa import claves
        claves.guardar_ia("gemini", "AIza" + "q" * 30)
        assert claves.leer_ia()["key"] == "AIza" + "q" * 30
        assert claves.tiene_ia()
        import voz_llm
        c = voz_llm.config_ia()
        assert c["proveedor"] == "gemini" and c["key"] == "AIza" + "q" * 30
        import voz_xai
        ll.d["XAI_API_KEY"] = XAI
        from flow_lexa import secreto
        secreto.cargar()._cache.clear()
        assert voz_xai._clave_llavero() == XAI


# --- migrar ----------------------------------------------------------------

def test_migrar_desde_texto_plano():
    ll = LlaveroFalso()
    with entorno(ll) as cfg:
        from flow_lexa import claves
        _env(cfg).write_text(
            "# mis claves\nLEXA_IA_PROVEEDOR=anthropic\nLEXA_IA_KEY=%s\nLEXA_ANTHROPIC_KEY=%s\n"
            "GROQ_API_KEY=%s\nLEXA_BOT_BUDGET_USD=30\n" % (IA, IA, GROQ), encoding="utf-8")
        (cfg / "xai.env").write_text("XAI_API_KEY=%s\n" % XAI, encoding="utf-8")
        r = claves.migrar_a_llavero()
        assert sorted(r["movidas"]) == sorted(["LEXA_IA_KEY", "LEXA_ANTHROPIC_KEY", "GROQ_API_KEY", "XAI_API_KEY"])
        assert r["modo"] == "cifrado" and r["texto_plano"] is False
        texto = _env(cfg).read_text(encoding="utf-8")
        for v in (IA, GROQ):
            assert v not in texto
        assert "LEXA_IA_PROVEEDOR=anthropic" in texto and "LEXA_BOT_BUDGET_USD=30" in texto
        assert not (cfg / "xai.env").exists(), "el archivo que solo tenía la clave se borra"
        assert ll.d == {"LEXA_IA_KEY": IA, "LEXA_ANTHROPIC_KEY": IA, "GROQ_API_KEY": GROQ, "XAI_API_KEY": XAI}
        assert claves.leer_ia()["key"] == IA
        # segunda apertura: no hay nada más que mover
        assert claves.migrar_a_llavero()["movidas"] == []


def test_migrar_nunca_pierde_una_clave_si_el_llavero_falla():
    ll = LlaveroFalso(rompe_guardar=True)
    with entorno(ll) as cfg:
        from flow_lexa import claves
        _env(cfg).write_text("LEXA_IA_KEY=%s\n" % IA, encoding="utf-8")
        r = claves.migrar_a_llavero()
        assert r["movidas"] == [] and r["texto_plano"] is True
        assert IA in _env(cfg).read_text(encoding="utf-8")


# --- sin llavero -----------------------------------------------------------

def test_sin_llavero_sigue_como_hoy_y_avisa():
    with entorno(None) as cfg:
        from flow_lexa import claves
        claves.guardar_ia("openai", "sk-" + "o" * 40)
        assert "sk-" + "o" * 40 in _env(cfg).read_text(encoding="utf-8")
        assert stat.S_IMODE(_env(cfg).stat().st_mode) == 0o600
        assert claves.leer_ia()["key"] == "sk-" + "o" * 40
        r = claves.migrar_a_llavero()
        assert r == {"modo": "sin_llavero", "movidas": [], "texto_plano": True}
        assert claves.estado_cifrado() == "sin_llavero"


def test_llavero_que_no_responde_cuenta_como_sin_llavero():
    ll = LlaveroFalso(ok=False)
    with entorno(ll) as cfg:
        from flow_lexa import claves
        claves.guardar_ia("anthropic", IA)
        assert IA in _env(cfg).read_text(encoding="utf-8")
        assert ll.d == {}


def test_sin_dbus_no_cuelga():
    """Sin servicio de llavero en el bus: el sondeo real contesta 'no hay' rápido, sin colgar la app.
    En un proceso aparte: GTK/Gio ya abrió el bus de sesión real en este proceso y lo reusaría."""
    import subprocess
    with tempfile.TemporaryDirectory(prefix="lexa-sin-bus.") as tmp:
        env = {k: v for k, v in os.environ.items() if k != "LEXA_SIN_LLAVERO"}
        env.update({"DBUS_SESSION_BUS_ADDRESS": "unix:path=%s/no-hay-bus" % tmp,
                    "XDG_CONFIG_HOME": tmp, "XDG_RUNTIME_DIR": tmp})
        codigo = ("import time, voz_secreto as v; t=time.monotonic(); d=v.disponible(); "
                  "print(d, time.monotonic()-t < v.TIMEOUT_SONDEO_S + 1)")
        r = subprocess.run([sys.executable, "-c", codigo], cwd=str(ROOT.parent / "voice" / "bin"),
                           env=env, capture_output=True, text=True, timeout=30)
        assert r.stdout.split() == ["False", "True"], r.stdout + r.stderr


def test_compu_excluida_no_se_toca():
    ll = LlaveroFalso()
    with entorno(ll) as cfg:
        from flow_lexa import claves
        (cfg / "voz" / "claves-sin-cifrar").write_text("", encoding="utf-8")
        _env(cfg).write_text("LEXA_IA_KEY=%s\n" % IA, encoding="utf-8")
        r = claves.migrar_a_llavero()
        assert r["modo"] == "excluido" and r["movidas"] == []
        assert IA in _env(cfg).read_text(encoding="utf-8") and ll.d == {}


# --- borrar ----------------------------------------------------------------

def test_borrar_datos_con_claves_vacia_el_llavero():
    ll = LlaveroFalso()
    with entorno(ll) as cfg:
        from flow_lexa import borrar_datos, claves
        tmp = str(cfg.parent)
        fuera = [str(r) for r, _ in borrar_datos._objetivos(claves=True) if not str(r).startswith(tmp)]
        assert not fuera, "rutas fuera de la carpeta de prueba: %s" % fuera
        claves.guardar_ia("anthropic", IA)
        claves.guardar_xai(XAI)
        assert any("lavero" in r or "keyring" in r for r in borrar_datos.rutas(claves=True))
        assert not any("lavero" in r or "keyring" in r for r in borrar_datos.rutas(claves=False))
        borrar_datos.borrar_todo(claves=False)
        assert ll.d, "sin tildar claves no se tocan"
        borrar_datos.borrar_todo(claves=True)
        assert ll.d == {}


# --- llavero real (opcional) -----------------------------------------------

def test_llavero_real():
    if os.environ.get("LEXA_TEST_LLAVERO_REAL") != "1":
        return
    from flow_lexa import secreto
    vs = secreto.cargar()
    with entorno(None) as cfg:
        os.environ.pop("LEXA_SIN_LLAVERO", None)
        vs.set_backend(None)
        assert vs.disponible(), "no hay llavero en este D-Bus"
        from flow_lexa import claves
        _env(cfg).write_text("LEXA_IA_PROVEEDOR=anthropic\nLEXA_IA_KEY=%s\n" % IA, encoding="utf-8")
        assert claves.migrar_a_llavero()["movidas"] == ["LEXA_IA_KEY"]
        vs._cache.clear()
        assert vs.leer("LEXA_IA_KEY") == IA and IA not in _env(cfg).read_text()
        claves.borrar_del_llavero()
        vs._cache.clear()
        assert vs.leer("LEXA_IA_KEY") is None
        vs.set_backend(None)
