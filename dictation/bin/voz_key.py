#!/usr/bin/env python3
# Key y llamada al proveedor de IA elegido vía voz_llm (voice). No duplicar cliente ni precios.
# LEXA_IA_PROVEEDOR / LEXA_IA_KEY en ~/.config/voz/.env (LEXA_ANTHROPIC_KEY: solo compat; nunca ANTHROPIC_API_KEY).
from __future__ import annotations

import os
import sys
from pathlib import Path

import voz_aviso

_aviso_permisos = False


def _ensure_voz_llm():
    """Importa voz_llm desde voice/bin (monorepo) o ~/.local/bin."""
    if "voz_llm" in sys.modules:
        return sys.modules["voz_llm"]
    candidatos = []
    for envk in ("VOZ_LLM_BIN", "VOZ_BIN", "LEXA_AGENT_ROOT"):
        raw = os.environ.get(envk)
        if not raw:
            continue
        p = Path(raw).expanduser().resolve()
        candidatos.append(p)
        candidatos.append(p / "voice" / "bin")
        candidatos.append(p / "bin")
    import voz_repo
    candidatos += [r / "voice" / "bin" for r in voz_repo.raices()]
    try:
        import pwd
        candidatos.append(Path(pwd.getpwuid(os.getuid()).pw_dir) / ".local" / "bin")
    except Exception:
        candidatos.append(Path.home() / ".local" / "bin")
    for c in candidatos:
        if not c.is_dir():
            continue
        if str(c) not in sys.path:
            sys.path.insert(0, str(c))
        try:
            import voz_llm  # noqa: F401
            return sys.modules["voz_llm"]
        except ImportError:
            continue
    raise ImportError(
        "No encuentro voz_llm.py (poné LEXA_AGENT_ROOT al clone de lexa-agent "
        "o instalá voice en ~/.local/bin)."
    )


def avisar(texto):
    voz_aviso.aviso("Lexa", texto)


def leer_key(avisar_falta=True):
    """Key del proveedor de IA elegido (LEXA_IA_KEY / LEXA_ANTHROPIC_KEY legado) o ''. Nunca ANTHROPIC_API_KEY. Nunca imprime la key."""
    vl = _ensure_voz_llm()
    return vl.leer_key(avisar_falta=avisar_falta)


def llamar_llm(reglas, frase, key=None, timeout=4.3, temperature=0.1, max_tokens=1500):
    """Una llamada de texto (Haiku). Devuelve (texto, uso_dict_estilo_api).

    uso_dict tiene input_tokens/output_tokens para callers legacy; el gasto
    real lo registra voz_llm → lexa_bot.gasto (uso.jsonl).
    """
    vl = _ensure_voz_llm()
    r = vl.consultar_texto(
        reglas,
        frase,
        modelo=vl.modelo_rapido(),
        max_tokens=max_tokens,
        temperature=temperature,
        sin_pensar=True,  # sin razonamiento previo: corregir una frase tarda 1 s en vez de agotar el tope
        timeout=timeout,
        key=key,
        nivel=1,
        registrar=True,
    )
    uso = r.get("uso") or {}
    # Forma legible para tests / sumar() legacy (el registro real ya lo hizo voz_llm)
    meta = {
        "usage": {
            "input_tokens": uso.get("input_tokens", 0),
            "output_tokens": uso.get("output_tokens", 0),
        },
        "modelo": r.get("modelo"),
        "raw": r.get("raw"),
    }
    return (r.get("texto") or "").strip(), meta
