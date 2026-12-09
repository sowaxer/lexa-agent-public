"""Puente a voz_secreto (voice/bin): claves cifradas en el llavero del sistema.

voz_secreto vive en voice/bin porque también lo usan voz_llm y voz_xai (scripts sueltos en ~/.local/bin).
Si no se encuentra (instalación rota), se comporta como «sin llavero»: texto plano como antes, nunca se rompe.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


class _SinModulo:
    SECRETOS = ("LEXA_IA_KEY", "LEXA_ANTHROPIC_KEY", "GROQ_API_KEY", "XAI_API_KEY")

    def disponible(self):
        return False

    def excluido(self):
        return False

    def modo(self):
        return "sin_llavero"

    def leer(self, nombre):
        return None

    def guardar(self, nombre, valor):
        return False

    def borrar(self, nombre):
        return False

    def borrar_todo(self):
        return []

    def completar(self, env):
        return dict(env)

    def migrar_archivo(self, path):
        return {"movidas": [], "archivo": "sin_cambios"}


def _candidatas():
    for env in ("VOZ_BIN", "FLOW_LEXA_VOZ_BIN", "VOZ_LLM_BIN"):
        v = (os.environ.get(env) or "").strip()
        if v:
            yield Path(v)
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if root:
        yield Path(root) / "voice" / "bin"
    yield Path(__file__).resolve().parents[2] / "voice" / "bin"
    yield Path.home() / ".local" / "bin"
    try:
        from flow_lexa.paths import home_login
        yield home_login() / ".local" / "bin"
    except Exception:
        pass


def cargar():
    if "voz_secreto" in sys.modules:
        return sys.modules["voz_secreto"]
    for c in _candidatas():
        if not (c / "voz_secreto.py").is_file():
            continue
        s = str(c)
        if s not in sys.path:
            sys.path.insert(0, s)
        try:
            import voz_secreto
            return voz_secreto
        except ImportError:
            continue
    return _SinModulo()


def __getattr__(nombre):
    return getattr(cargar(), nombre)
