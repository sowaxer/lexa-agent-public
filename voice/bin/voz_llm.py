#!/usr/bin/env python3
# Cliente de IA único para voice. Sin proveedor por defecto: lo elige quien la usa
# (LEXA_IA_PROVEEDOR / LEXA_IA_KEY en ~/.config/voz/.env; sugeridos: Gemini y Claude).
# LEXA_ANTHROPIC_KEY sigue aceptada solo por compatibilidad (= Claude). Nunca ANTHROPIC_API_KEY.
# Modelos de Claude (si se elige): claude-haiku-5-5 (frases/redacción) y claude-sonnet-5-5 (visión / difícil),
# configurables por LEXA_BOT_MODELO_HAIKU / LEXA_BOT_MODELO_SONNET / VOZ_LLM_MODELO_*.
# Prompt caching en el system fijo. Cada llamada registra tokens/USD vía lexa_bot.gasto
# en ~/.local/share/lexa-bot/uso.jsonl (precios.json del bot; no duplicar precios).
# Búsqueda web: tool server-side oficial type=web_search_20250305 name=web_search
# (docs Anthropic; max_uses vía LEXA_WEB_MAX_USES, default 3). Costo: precios.json.
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

_AQUI = os.path.dirname(os.path.realpath(__file__))
if _AQUI not in sys.path:
    sys.path.append(_AQUI)
import voz_path  # noqa: F401,E402  (voz_aviso vive en ~/.local/bin)
from voz_tachar import tachar

ENV_DEFAULT = Path.home() / ".config" / "voz" / ".env"
API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
MODELO_HAIKU_DEFAULT = "claude-haiku-5-5"
MODELO_SONNET_DEFAULT = "claude-sonnet-5-5"

# ── Proveedores de IA (tabla editable) ────────────────────────────────────────
# rapido = frases/redacción; charla = charla y visión (lo difícil). Anthropic usa las
# constantes de arriba (y sus variables VOZ_LLM_*); LEXA_IA_MODELO pisa ambos en los demás.
# Orden = el del selector: Gemini (sugerido), Claude, OpenAI, OpenRouter, Ollama, compatible.
PROVEEDORES = ("gemini", "anthropic", "openai", "openrouter", "ollama", "compatible")
MODELOS_PROVEEDOR = {
    "openai":     {"rapido": "gpt-5-mini",              "charla": "gpt-5"},
    "gemini":     {"rapido": "gemini-flash-latest",     "charla": "gemini-pro-latest"},  # alias que Google actualiza solo
    "openrouter": {"rapido": "openai/gpt-5-mini",       "charla": "openai/gpt-5"},
    "ollama":     {"rapido": "llama3.2",                "charla": "llama3.2"},
    "compatible": {"rapido": "gpt-5-mini",              "charla": "gpt-5"},
}
URL_BASE_PROVEEDOR = {
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://localhost:11434/v1",
}
SIN_CLAVE = "sin-clave"  # marcador para proveedores locales que no piden key

# Tool oficial Messages API (https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool)
WEB_SEARCH_TYPE = "web_search_20250305"
WEB_SEARCH_NAME = "web_search"
WEB_MAX_USES_DEFAULT = 3
PAUSE_TURN_MAX = 3
RONDAS_HERRAMIENTAS = 4

MSG_FALTA_KEY = (
    "No hay proveedor de IA configurado. Elegí uno en Ajustes → Claves "
    "(sugerido: Google Gemini, tiene nivel gratis; también Claude, OpenAI, OpenRouter u Ollama). "
    "Los comandos locales siguen funcionando."
)
MSG_TOPE = "Llegué al presupuesto mensual de la API."
MSG_PRIVACIDAD = (
    "Eso parece tener datos personales (mail, clave o número largo). "
    "No lo mando a la búsqueda web; reformulá sin esos datos."
)

PROMPT_PRIVACIDAD_WEB = (
    "PRIVACIDAD WEB (obligatorio): NUNCA uses la búsqueda web con datos de "
    "calendario, mails, tareas, gastos, notas ni contactos. Nunca pegues emails, "
    "claves, tokens ni números largos en la query. Las herramientas locales de "
    "agenda/tareas/gasto NO se usan para armar búsquedas. Si el usuario pide "
    "buscar algo personal, negáte y pedí que reformule sin datos sensibles."
)

# Patrones de datos personales en la query del usuario (bloqueo previo a la API)
_RE_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_RE_CLAVE = re.compile(
    r"(?i)\b(?:sk-ant-|sk-|AIza|ghp_|xox[baprs]-|Bearer\s+[A-Za-z0-9\-._~+/]+=*)\S*"
)
_RE_NUM_LARGO = re.compile(r"\b\d{10,}\b")


class FaltaKey(Exception):
    """No hay proveedor de IA o clave usable."""


class ErrorRed(Exception):
    """Sin conexión o timeout."""


class ErrorAPI(Exception):
    """La API respondió con error HTTP u otro fallo."""


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        texto = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in texto.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        k = k.strip()
        v = v.strip().strip("'").strip('"')
        if k:
            out[k] = v
    return out


def _env_fusionado() -> dict[str, str]:
    """~/.config/voz/.env + variables LEXA_* / VOZ_LLM_* del entorno (sin leer secretos a stdout)."""
    merged = _parse_env_file(Path(os.environ.get("LEXA_ENV") or os.environ.get("VOZ_ENV") or ENV_DEFAULT))
    try:  # claves cifradas en el llavero del sistema (sin llavero: lo del .env, como siempre)
        import voz_secreto
        merged = voz_secreto.completar(merged)
    except Exception:
        pass
    for k, v in os.environ.items():
        if k.startswith("LEXA_") or k.startswith("VOZ_LLM_"):
            merged[k] = v
    return merged


def detectar_proveedor(clave: str) -> str:
    """Adivina el proveedor por el formato de la clave ("" si vacía o desconocida)."""
    c = (clave or "").strip()
    if c.startswith("sk-ant-"):
        return "anthropic"
    if c.startswith("sk-or-"):
        return "openrouter"
    if c.startswith("AIza"):
        return "gemini"
    if c.startswith("sk-"):
        return "openai"
    return ""


def config_ia() -> dict[str, str]:
    """Proveedor activo: {proveedor, key, modelo, url}. Sin nada configurado: proveedor "" (ninguno).
    Solo LEXA_ANTHROPIC_KEY (config vieja) = Claude."""
    env = _env_fusionado()
    prov = (env.get("LEXA_IA_PROVEEDOR") or "").strip().lower()
    key = (env.get("LEXA_IA_KEY") or "").strip()
    if prov not in PROVEEDORES:
        prov = detectar_proveedor(key) if key else ""
    legado = (env.get("LEXA_ANTHROPIC_KEY") or "").strip()
    if not prov and key:
        prov = "anthropic"  # compat: clave sin formato reconocible y sin proveedor = como siempre
    if not prov and legado:
        prov = "anthropic"  # compat: solo LEXA_ANTHROPIC_KEY (config vieja) = Claude
    if prov == "anthropic" and not key:
        key = legado
    return {
        "proveedor": prov,
        "key": key,
        "modelo": (env.get("LEXA_IA_MODELO") or "").strip(),
        "url": (env.get("LEXA_IA_URL") or "").strip(),
    }


def proveedor_activo() -> str:
    return config_ia()["proveedor"]


def leer_key(*, avisar_falta: bool = False) -> str:
    """Key del proveedor activo (LEXA_IA_KEY o LEXA_ANTHROPIC_KEY). Nunca ANTHROPIC_API_KEY."""
    cfg = config_ia()
    key = cfg["key"]
    if not key and cfg["proveedor"] in ("ollama", "compatible"):
        return SIN_CLAVE
    if not key and avisar_falta:
        try:
            import voz_aviso
            voz_aviso.aviso("Lexa", MSG_FALTA_KEY)
        except Exception:
            pass
    return key


def _modelo_otro(clase: str) -> str | None:
    """Modelo para proveedores no-Anthropic (None si el activo es Anthropic)."""
    cfg = config_ia()
    if cfg["proveedor"] in ("anthropic", ""):
        return None  # sin proveedor no se llama a nada: los nombres de Claude son solo relleno
    return cfg["modelo"] or MODELOS_PROVEEDOR[cfg["proveedor"]][clase]


def modelo_rapido() -> str:
    otro = _modelo_otro("rapido")
    if otro:
        return otro
    env = _env_fusionado()
    return (
        env.get("VOZ_LLM_MODELO")
        or env.get("VOZ_LLM_MODELO_HAIKU")
        or env.get("LEXA_BOT_MODELO_HAIKU")
        or MODELO_HAIKU_DEFAULT
    ).strip() or MODELO_HAIKU_DEFAULT


def modelo_charla() -> str:
    """Modelo de la charla con Lexa: Sonnet por defecto (VOZ_LLM_MODELO_CHARLA lo cambia)."""
    otro = _modelo_otro("charla")
    if otro:
        return otro
    env = _env_fusionado()
    return (env.get("VOZ_LLM_MODELO_CHARLA") or MODELO_SONNET_DEFAULT).strip() or MODELO_SONNET_DEFAULT


def modelo_vision() -> str:
    otro = _modelo_otro("charla")
    if otro:
        return otro
    env = _env_fusionado()
    return (
        env.get("VOZ_LLM_MODELO_VISION")
        or env.get("VOZ_LLM_MODELO_SONNET")
        or env.get("LEXA_BOT_MODELO_SONNET")
        or MODELO_SONNET_DEFAULT
    ).strip() or MODELO_SONNET_DEFAULT


def web_max_uses() -> int:
    """Tope de búsquedas por petición (LEXA_WEB_MAX_USES, default 3)."""
    env = _env_fusionado()
    raw = (env.get("LEXA_WEB_MAX_USES") or str(WEB_MAX_USES_DEFAULT)).strip()
    try:
        n = int(raw)
        return n if n > 0 else WEB_MAX_USES_DEFAULT
    except ValueError:
        return WEB_MAX_USES_DEFAULT


def tool_web_search(max_uses: int | None = None) -> dict[str, Any]:
    """Definición server-side oficial para el array `tools` de Messages API."""
    return {
        "type": WEB_SEARCH_TYPE,
        "name": WEB_SEARCH_NAME,
        "max_uses": int(max_uses if max_uses is not None else web_max_uses()),
    }


def query_parece_personal(texto: str) -> bool:
    """True si la frase parece llevar email, clave/token o número largo."""
    t = texto or ""
    if _RE_EMAIL.search(t):
        return True
    if _RE_CLAVE.search(t):
        return True
    if _RE_NUM_LARGO.search(t):
        return True
    return False


def bloquear_si_personal(texto: str) -> str | None:
    """Si hay datos personales, mensaje de aviso; si no, None."""
    return MSG_PRIVACIDAD if query_parece_personal(texto) else None


def pregunta_compleja(texto: str) -> bool:
    """Heurística: Sonnet si la pregunta es larga o pide comparar/recomendar/analizar."""
    t = (texto or "").strip().lower()
    if len(t.split()) >= 18:
        return True
    marcas = (
        "compar", "versus", " vs ", "recomend", "diferencia", "pros y",
        "análisis", "analisis", "explicame en detalle", "explícame en detalle",
        "por qué conviene", "porque conviene", "ventajas y",
    )
    return any(m in t for m in marcas)

def _encontrar_servicio() -> Path | None:
    import voz_repo
    return voz_repo.dir_servicio("lexa_bot/gasto.py")


def _gasto_mod():
    servicio = _encontrar_servicio()
    if servicio is None:
        raise RuntimeError(
            "No encuentro service/lexa_bot (definí LEXA_AGENT_ROOT al clone de lexa-agent)."
        )
    s = str(servicio)
    if s not in sys.path:
        sys.path.insert(0, s)
    from lexa_bot import gasto  # type: ignore
    return gasto


MSG_SIN_MEDIR = ("No puedo medir el gasto de IA; corto la IA paga hasta arreglarlo "
                 "(lexa doctor).")
# True si el último permitir() cortó porque no pudo medir (no porque se llegó al tope).
medicion_fallo = False


def _marca_aviso_dir() -> Path:
    """Dir de cache del usuario (XDG_CACHE_HOME o ~/.cache); nunca /tmp."""
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "voz"


def avisar_sin_medir_una_vez_por_dia() -> bool:
    """Avisa MSG_SIN_MEDIR como mucho una vez por día (marca en el cache). True si avisó."""
    from datetime import date
    hoy = date.today().isoformat()
    marca = _marca_aviso_dir() / "gasto-sin-medir"
    try:
        if marca.read_text(encoding="utf-8").strip() == hoy:
            return False
    except OSError:
        pass
    try:
        marca.parent.mkdir(parents=True, exist_ok=True)
        marca.write_text(hoy + "\n", encoding="utf-8")
    except OSError:
        pass  # sin marca: peor caso avisa de más, nunca calla un corte
    try:
        import voz_aviso
        voz_aviso.aviso("Lexa", MSG_SIN_MEDIR)
    except Exception:
        pass
    print(MSG_SIN_MEDIR, file=sys.stderr)
    return True


def permitir(motivo: str = "ia") -> bool:
    """False si el mes ya gastó ≥ presupuesto (lexa_bot.gasto) o si no se puede medir el gasto
    (falla cerrado: sin medición no hay IA paga). Nivel 0 (comandos locales) no pasa por acá."""
    global medicion_fallo
    del motivo  # reservado para logs futuros
    medicion_fallo = False
    try:
        gasto = _gasto_mod()
        # LEXA_BOT_DATA (si está) lo toma lexa_bot.config.data_dir(); no pasar el dir como uso_path.
        ok = gasto.llm_permitido()
    except Exception:
        medicion_fallo = True
        avisar_sin_medir_una_vez_por_dia()
        return False  # no se puede medir → cortar niveles pagos (los locales no llaman acá)
    if ok:
        return True
    try:
        import voz_aviso
        voz_aviso.aviso("Lexa", MSG_TOPE)
    except Exception:
        pass
    try:
        import subprocess
        subprocess.Popen(
            [os.environ.get("VOZ_CHARLA_HABLAR") or os.environ.get("VOZ_HABLAR")
             or os.path.expanduser("~/.local/bin/voz-hablar"), MSG_TOPE],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
    return False


def _system_blocks(system: str, cache: bool) -> Any:
    if not system:
        return None
    block: dict[str, Any] = {"type": "text", "text": system}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return [block]


def _uso_de_respuesta(data: dict) -> dict[str, int]:
    u = data.get("usage") if isinstance(data, dict) else None
    u = u if isinstance(u, dict) else {}
    stu = u.get("server_tool_use") if isinstance(u.get("server_tool_use"), dict) else {}
    return {
        "input_tokens": int(u.get("input_tokens") or 0),
        "output_tokens": int(u.get("output_tokens") or 0),
        "cache_write_tokens": int(
            u.get("cache_creation_input_tokens") or u.get("cache_write_tokens") or 0
        ),
        "cache_read_tokens": int(
            u.get("cache_read_input_tokens") or u.get("cache_read_tokens") or 0
        ),
        "web_search_requests": int(stu.get("web_search_requests") or 0),
    }


def _sumar_uso(a: dict[str, int], b: dict[str, int]) -> dict[str, int]:
    keys = (
        "input_tokens", "output_tokens", "cache_write_tokens",
        "cache_read_tokens", "web_search_requests",
    )
    return {k: int(a.get(k, 0)) + int(b.get(k, 0)) for k in keys}


def _texto_de_respuesta(data: dict) -> str:
    partes = []
    for b in data.get("content") or []:
        if isinstance(b, dict) and b.get("type") == "text":
            partes.append(b.get("text") or "")
    return "\n".join(p for p in partes if p).strip()


def _fuentes_de_respuesta(data: dict) -> list[dict[str, str]]:
    """Citas/fuentes desde bloques text.citations y web_search_result."""
    vistos: set[str] = set()
    out: list[dict[str, str]] = []

    def _add(url: str, title: str = "") -> None:
        u = (url or "").strip()
        if not u or u in vistos:
            return
        vistos.add(u)
        out.append({"url": u, "title": (title or "").strip()})

    for b in data.get("content") or []:
        if not isinstance(b, dict):
            continue
        if b.get("type") == "text":
            for c in b.get("citations") or []:
                if isinstance(c, dict):
                    _add(c.get("url") or "", c.get("title") or "")
        if b.get("type") == "web_search_tool_result":
            contenido = b.get("content")
            if isinstance(contenido, list):
                for r in contenido:
                    if isinstance(r, dict) and r.get("type") == "web_search_result":
                        _add(r.get("url") or "", r.get("title") or "")
    return out


def _registrar(modelo: str, uso: dict[str, int], nivel: int | None) -> dict | None:
    try:
        gasto = _gasto_mod()
        kwargs: dict[str, Any] = {
            "modelo": modelo,
            "input_tokens": uso.get("input_tokens", 0),
            "output_tokens": uso.get("output_tokens", 0),
            "cache_write_tokens": uso.get("cache_write_tokens", 0),
            "cache_read_tokens": uso.get("cache_read_tokens", 0),
            "web_search_requests": uso.get("web_search_requests", 0),
            "nivel": nivel,
        }
        try:
            if proveedor_activo() == "ollama":
                kwargs["gratis"] = True  # local: no cuesta, no se estima al modelo más caro
        except Exception:
            pass
        if os.environ.get("LEXA_BOT_DATA"):
            kwargs["uso_path"] = Path(os.environ["LEXA_BOT_DATA"]) / "uso.jsonl"
        return gasto.registrar(**kwargs)
    except Exception as e:
        print(f"[voz_llm gasto] {type(e).__name__}: {e}", file=sys.stderr)
        return None


def _http_messages(body: dict, key: str, timeout: float) -> dict:
    raw = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=raw,
        headers={
            "Content-Type": "application/json",
            "x-api-key": key,
            "anthropic-version": ANTHROPIC_VERSION,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        detalle = ""
        try:
            detalle = e.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        raise ErrorAPI(f"Anthropic devolvió un error ({e.code}).{(' ' + detalle) if detalle else ''}") from e
    except TimeoutError as e:
        raise ErrorRed(f"Anthropic tardó más de {int(timeout)} segundos.") from e
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, TimeoutError) or "timed out" in str(e).lower():
            raise ErrorRed(f"Anthropic tardó más de {int(timeout)} segundos.") from e
        raise ErrorRed("No hay conexión.") from e


# ── Adaptador compatible con OpenAI (openai, gemini, openrouter, ollama, compatible) ──
def _base_url(cfg: dict) -> str:
    base = cfg.get("url") or URL_BASE_PROVEEDOR.get(cfg["proveedor"], "")
    if not base:
        raise ErrorAPI("Falta LEXA_IA_URL para el proveedor compatible.")
    return base.rstrip("/")


def _texto_bloques(c: Any) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(
            (b.get("text") or "") if isinstance(b, dict) else str(b)
            for b in c if not isinstance(b, dict) or b.get("type", "text") == "text"
        ).strip()
    return "" if c is None else str(c)


def _a_openai(body: dict, proveedor: str, stream: bool = False) -> dict:
    """Cuerpo estilo Anthropic Messages → cuerpo de chat/completions."""
    msgs: list[dict] = []
    sistema = _texto_bloques(body.get("system"))
    if sistema:
        msgs.append({"role": "system", "content": sistema})
    for m in body.get("messages") or []:
        rol, c = m.get("role"), m.get("content")
        if isinstance(c, str):
            msgs.append({"role": rol, "content": c})
            continue
        partes: list[dict] = []
        llamadas: list[dict] = []
        resultados: list[dict] = []
        for b in c or []:
            if not isinstance(b, dict):
                continue
            t = b.get("type")
            if t == "text":
                partes.append({"type": "text", "text": b.get("text") or ""})
            elif t == "image":
                src = b.get("source") or {}
                if src.get("type") == "base64":
                    url = f"data:{src.get('media_type') or 'image/jpeg'};base64,{src.get('data') or ''}"
                else:
                    url = src.get("url") or ""
                partes.append({"type": "image_url", "image_url": {"url": url}})
            elif t == "tool_use":
                llamadas.append({
                    "id": b.get("id"), "type": "function",
                    "function": {"name": b.get("name"),
                                 "arguments": json.dumps(b.get("input") or {}, ensure_ascii=False)},
                })
            elif t == "tool_result":
                resultados.append({"role": "tool", "tool_call_id": b.get("tool_use_id"),
                                   "content": _texto_bloques(b.get("content"))})
            # thinking / server_tool_use / web_search_tool_result: solo existen en Claude
        msgs.extend(resultados)  # los role=tool van pegados al assistant con tool_calls
        if rol == "assistant":
            if partes or llamadas:
                solo_texto = "".join(p["text"] for p in partes if p["type"] == "text")
                msg: dict = {"role": "assistant", "content": solo_texto or None}
                if llamadas:
                    msg["tool_calls"] = llamadas
                msgs.append(msg)
        elif partes:
            if all(p["type"] == "text" for p in partes):
                msgs.append({"role": rol, "content": "\n".join(p["text"] for p in partes)})
            else:
                msgs.append({"role": rol, "content": partes})
    out: dict[str, Any] = {"model": body.get("model"), "messages": msgs}
    mt = body.get("max_tokens")
    if mt:
        out["max_completion_tokens" if proveedor == "openai" else "max_tokens"] = int(mt)
    fns = [
        {"type": "function", "function": {
            "name": t["name"], "description": t.get("description") or "",
            "parameters": t.get("input_schema") or {"type": "object", "properties": {}}}}
        for t in body.get("tools") or []
        if isinstance(t, dict) and t.get("name") and t.get("name") != WEB_SEARCH_NAME
        and str(t.get("type") or "custom") == "custom"
    ]
    if fns:
        out["tools"] = fns
        tc = (body.get("tool_choice") or {}).get("type")
        if tc == "none":
            out["tool_choice"] = "none"
    if proveedor == "openai" and str(out["model"]).startswith("gpt-5") and body.get("_sin_pensar"):
        out["reasoning_effort"] = "low"
    if stream:
        out["stream"] = True
        out["stream_options"] = {"include_usage": True}
    return out


_STOP_OPENAI = {"stop": "end_turn", "length": "max_tokens", "tool_calls": "tool_use",
                "function_call": "tool_use", "content_filter": "end_turn"}


def _stop_anthropic(finish: Any, hay_tools: bool) -> str:
    if hay_tools:
        return "tool_use"
    return _STOP_OPENAI.get(finish or "stop", "end_turn")


def _uso_openai(u: Any) -> dict:
    u = u if isinstance(u, dict) else {}
    return {"input_tokens": int(u.get("prompt_tokens") or 0),
            "output_tokens": int(u.get("completion_tokens") or 0)}


def _args_json(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        v = json.loads(raw or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def _de_openai(data: dict) -> dict:
    """Respuesta de chat/completions → estilo Anthropic (content/stop_reason/usage)."""
    ch = (data.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    content: list[dict] = []
    if msg.get("content"):
        content.append({"type": "text", "text": msg["content"]})
    for i, tc in enumerate(msg.get("tool_calls") or []):
        f = tc.get("function") or {}
        content.append({"type": "tool_use", "id": tc.get("id") or f"call_{i}",
                        "name": f.get("name"), "input": _args_json(f.get("arguments"))})
    hay = any(b["type"] == "tool_use" for b in content)
    return {"content": content, "stop_reason": _stop_anthropic(ch.get("finish_reason"), hay),
            "usage": _uso_openai(data.get("usage"))}


def _cab_openai(cfg: dict, key: str) -> dict:
    cab = {"Content-Type": "application/json"}
    if key and key != SIN_CLAVE:
        cab["Authorization"] = f"Bearer {key}"
    return cab


def _errores_compat(e: BaseException, cfg: dict, timeout: float):
    """Traduce errores de red/HTTP a ErrorRed/ErrorAPI."""
    nombre = cfg["proveedor"]
    if isinstance(e, urllib.error.HTTPError):
        detalle = ""
        try:
            detalle = e.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        return ErrorAPI(f"{nombre} devolvió un error ({e.code}).{(' ' + detalle) if detalle else ''}")
    if isinstance(e, TimeoutError) or "timed out" in str(e).lower():
        return ErrorRed(f"{nombre} tardó más de {int(timeout)} segundos.")
    return ErrorRed("No hay conexión.")


def _http_compat(body: dict, key: str, timeout: float) -> dict:
    cfg = config_ia()
    raw = json.dumps(_a_openai(body, cfg["proveedor"])).encode("utf-8")
    req = urllib.request.Request(_base_url(cfg) + "/chat/completions", data=raw,
                                 headers=_cab_openai(cfg, key), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _de_openai(json.load(resp))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise _errores_compat(e, cfg, timeout) from e


def _http_flujo_compat(body: dict, key: str, timeout: float, al_texto) -> dict:
    """SSE de chat/completions; llama al_texto por pedazo y devuelve el formato Anthropic."""
    cfg = config_ia()
    raw = json.dumps(_a_openai(body, cfg["proveedor"], stream=True)).encode("utf-8")
    req = urllib.request.Request(_base_url(cfg) + "/chat/completions", data=raw,
                                 headers=_cab_openai(cfg, key), method="POST")
    texto: list[str] = []
    llamadas: dict[int, dict] = {}
    uso: dict = {"input_tokens": 0, "output_tokens": 0}
    finish = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for linea in resp:
                linea = linea.strip()
                if not linea.startswith(b"data:"):
                    continue
                dato = linea[5:].strip()
                if dato == b"[DONE]":
                    break
                ev = json.loads(dato)
                if ev.get("error"):
                    raise ErrorAPI(f"{cfg['proveedor']} devolvió un error en el flujo.")
                if ev.get("usage"):
                    uso = _uso_openai(ev["usage"])
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    if d.get("content"):
                        texto.append(d["content"])
                        al_texto(d["content"])
                    for tc in d.get("tool_calls") or []:
                        c = llamadas.setdefault(tc.get("index", 0), {"id": None, "name": "", "args": ""})
                        c["id"] = tc.get("id") or c["id"]
                        f = tc.get("function") or {}
                        c["name"] += f.get("name") or ""
                        c["args"] += f.get("arguments") or ""
                    finish = ch.get("finish_reason") or finish
    except ErrorAPI:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        err = _errores_compat(e, cfg, timeout)
        err.uso_parcial = dict(uso)
        raise err from e
    content: list[dict] = []
    if texto:
        content.append({"type": "text", "text": "".join(texto)})
    for i in sorted(llamadas):
        c = llamadas[i]
        content.append({"type": "tool_use", "id": c["id"] or f"call_{i}", "name": c["name"],
                        "input": _args_json(c["args"])})
    hay = bool(llamadas)
    return {"content": content, "stop_reason": _stop_anthropic(finish, hay), "usage": uso}


# Conexión que queda abierta: en una charla no se repite el saludo TLS en cada turno.
_CONEXION = None


def cerrar_conexion():
    global _CONEXION
    if _CONEXION is not None:
        try:
            _CONEXION.close()
        except OSError:
            pass
    _CONEXION = None


def calentar_conexion(timeout: float = 5.0):
    """Abre la conexión por adelantado. Si falla, se abrirá con el primer pedido."""
    global _CONEXION
    import http.client
    from urllib.parse import urlsplit
    if proveedor_activo() != "anthropic":
        return
    try:
        if _CONEXION is None:
            _CONEXION = http.client.HTTPSConnection(urlsplit(API_URL).netloc, timeout=timeout)
        if _CONEXION.sock is None:
            _CONEXION.connect()
    except OSError:
        cerrar_conexion()


def _abrir_flujo(raw: bytes, cab: dict, timeout: float):
    from urllib.parse import urlsplit
    import http.client
    for intento in (1, 2):
        calentar_conexion(timeout)
        try:
            _CONEXION.timeout = timeout
            if _CONEXION.sock is not None:
                _CONEXION.sock.settimeout(timeout)
            _CONEXION.request("POST", urlsplit(API_URL).path, body=raw, headers=cab)
            return _CONEXION.getresponse()
        except (http.client.HTTPException, OSError):  # el servidor cerró la que estaba abierta
            cerrar_conexion()
            if intento == 2:
                raise OSError("sin conexión")


def _http_flujo(body: dict, key: str, timeout: float, al_texto) -> dict:
    """Messages en streaming: llama al_texto con cada pedazo. Devuelve lo mismo que _http_messages (solo texto)."""
    raw = json.dumps({**body, "stream": True}).encode("utf-8")
    cab = {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}
    bloques: dict[int, dict] = {}
    uso: dict = {}
    stop = None
    try:
        resp = _abrir_flujo(raw, cab, timeout)
        if resp.status >= 400:
            detalle = resp.read()
            raise ErrorAPI(f"Anthropic devolvió un error ({resp.status}). {detalle[:200]!r}")
        for linea in resp:
            if not linea.startswith(b"data:"):
                continue
            ev = json.loads(linea[5:])
            tipo = ev.get("type")
            if tipo == "message_start":
                uso.update((ev.get("message") or {}).get("usage") or {})
            elif tipo == "content_block_start":
                bloques[ev["index"]] = dict(ev.get("content_block") or {})
            elif tipo == "content_block_delta":
                d = ev.get("delta") or {}
                b = bloques.setdefault(ev.get("index", 0), {"type": "text", "text": ""})
                if d.get("type") == "text_delta":
                    b["text"] = b.get("text", "") + d["text"]
                    al_texto(d["text"])
                elif d.get("type") == "input_json_delta":
                    b["_json"] = b.get("_json", "") + d.get("partial_json", "")
                elif d.get("type") == "thinking_delta":
                    b["thinking"] = b.get("thinking", "") + d.get("thinking", "")
                elif d.get("type") == "signature_delta":
                    b["signature"] = d.get("signature", "")
                elif d.get("type") == "citations_delta":
                    b.setdefault("citations", []).append(d.get("citation"))
            elif tipo == "content_block_stop":
                b = bloques.get(ev.get("index"))
                if b is not None and "_json" in b:
                    b["input"] = json.loads(b.pop("_json") or "{}")
            elif tipo == "message_delta":
                uso.update(ev.get("usage") or {})
                stop = (ev.get("delta") or {}).get("stop_reason") or stop
            elif tipo == "error":
                raise ErrorAPI("Anthropic devolvió un error en el flujo.")
    except BaseException as e:  # cortada a la mitad, la conexión no sirve más; una interrupción sigue su camino
        cerrar_conexion()
        try:
            e.uso_parcial = dict(uso)  # lo que ya se facturó (message_start): el que llama puede registrarlo
        except Exception:
            pass
        if isinstance(e, TimeoutError):
            raise ErrorRed(f"Anthropic tardó más de {int(timeout)} segundos.") from e
        if isinstance(e, OSError):
            raise ErrorRed("No hay conexión.") from e
        raise
    return {"content": [bloques[i] for i in sorted(bloques)], "stop_reason": stop, "usage": uso}


def _tachar_contenido(contenido: Any) -> Any:
    """Tacha claves en texto y en resultados de herramientas; imágenes y demás bloques pasan igual."""
    if isinstance(contenido, str):
        return tachar(contenido)
    if not isinstance(contenido, list):
        return contenido
    salida = []
    for b in contenido:
        if isinstance(b, dict) and b.get("type") == "text":
            b = {**b, "text": tachar(b.get("text"))}
        elif isinstance(b, dict) and b.get("type") == "tool_result":
            b = {**b, "content": _tachar_contenido(b.get("content"))}
        salida.append(b)
    return salida


def _tachar_mensajes(mensajes: list[dict]) -> list[dict]:
    return [{**m, "content": _tachar_contenido(m.get("content"))} for m in mensajes]


def consultar(
    system: str,
    messages: list[dict],
    *,
    modelo: str | None = None,
    max_tokens: int = 1024,
    temperature: float | None = None,
    sin_pensar: bool = False,
    timeout: float = 30.0,
    nivel: int | None = None,
    cache_system: bool = True,
    key: str | None = None,
    registrar: bool = True,
    web_search: bool = False,
    max_uses: int | None = None,
    tools: list[dict] | None = None,
    privacidad_web: bool = True,
    al_texto=None,
    herramientas=None,
) -> dict:
    """Llama a Messages API. Con al_texto, en streaming: lo llama con cada pedazo de texto. Devuelve {texto, uso, modelo, fuentes, raw}.

    `messages` en formato Anthropic: [{"role":"user"|"assistant","content": ...}, ...].
    content puede ser str o lista de bloques (text/image).
    Con web_search=True agrega la tool server-side web_search_20250305 (max_uses).
    Si privacidad_web y el último user parece personal, lanza ErrorAPI con MSG_PRIVACIDAD
    (sin llamar a la red). Registra tokens + web_search_requests en uso.jsonl.
    """
    api_key = (key if key is not None else leer_key()).strip()
    # Sin proveedor configurado no se llama a nadie. (Una key pasada a mano por quien llama sí se usa:
    # solo así llega acá, porque leer_key() devuelve "" cuando no hay nada elegido.)
    if not api_key or (key is None and not proveedor_activo()):
        raise FaltaKey(MSG_FALTA_KEY)
    claude = proveedor_activo() in ("anthropic", "")  # "" = key pasada a mano sin proveedor elegido: formato Claude de siempre

    if web_search and privacidad_web:
        for m in reversed(messages):
            if m.get("role") == "user":
                c = m.get("content")
                texto_user = c if isinstance(c, str) else ""
                if isinstance(c, list):
                    texto_user = " ".join(
                        (b.get("text") or "") for b in c
                        if isinstance(b, dict) and b.get("type") == "text"
                    )
                aviso = bloquear_si_personal(texto_user)
                if aviso:
                    raise ErrorAPI(aviso)
                break

    model = (modelo or modelo_rapido()).strip()
    if not claude and model.startswith("claude"):  # un llamador con modelo Claude fijo, otro proveedor activo
        model = modelo_rapido()
    sys_text = system or ""
    if web_search and PROMPT_PRIVACIDAD_WEB not in sys_text:
        sys_text = (sys_text + "\n\n" + PROMPT_PRIVACIDAD_WEB).strip()

    body: dict[str, Any] = {
        "model": model,
        "max_tokens": int(max_tokens),
        "messages": list(messages),
    }
    sys_blocks = _system_blocks(sys_text, cache_system and claude)
    if sys_blocks is not None:
        body["system"] = sys_blocks
    if sin_pensar and not claude:
        body["_sin_pensar"] = True  # lo consume _a_openai
    elif sin_pensar:  # Charla por voz: sin razonamiento previo responde rápido y los tokens van a la respuesta.
        if "haiku" in model:  # Haiku rechaza between_tools: se apaga el razonamiento del todo.
            body["thinking"] = {"type": "disabled"}
        else:
            body["thinking"] = {"type": "between_tools"}
            body["output_config"] = {"effort": "low"}
    # temperature ya no se manda: la API actual la rechaza con 400 en Haiku y Sonnet 5.5. El parámetro queda por compatibilidad.

    tools_body: list[dict] = list(tools) if tools else []
    if herramientas is not None:  # las de la charla: corren acá y el resultado vuelve al modelo
        tools_body += herramientas.defs()
    if web_search and claude:  # web_search es server-side de Claude: con otro proveedor se omite
        tools_body = [tool_web_search(max_uses)] + [
            t for t in tools_body
            if not (isinstance(t, dict) and t.get("name") == WEB_SEARCH_NAME)
        ]
    if tools_body:
        body["tools"] = tools_body

    uso_total = {
        "input_tokens": 0, "output_tokens": 0,
        "cache_write_tokens": 0, "cache_read_tokens": 0,
        "web_search_requests": 0,
    }
    data: dict = {}
    msgs = _tachar_mensajes(messages)
    textos: list[str] = []
    rondas = PAUSE_TURN_MAX + RONDAS_HERRAMIENTAS
    # Lo facturado por respuestas YA recibidas se anota aunque una ronda posterior falle (red caída a mitad
    # del bucle de herramientas): una sola fila, en el finally, sin doble conteo. El uso parcial de la ronda que
    # falla lo registra quien captura el error (uso_parcial), no esto.
    terminado = False
    try:
        for ronda in range(rondas):
            body["messages"] = msgs
            if herramientas is not None and ronda == rondas - 1:
                body["tool_choice"] = {"type": "none"}  # última vuelta: tiene que contestar con lo que ya sabe
            if not claude:
                data = (_http_flujo_compat(body, api_key, timeout, al_texto) if al_texto is not None
                        else _http_compat(body, api_key, timeout))
            else:
                data = _http_flujo(body, api_key, timeout, al_texto) if al_texto is not None else _pedir(body, api_key, timeout)
            uso_total = _sumar_uso(uso_total, _uso_de_respuesta(data))
            content = data.get("content") or []
            parcial = _texto_de_respuesta(data)
            if parcial:
                textos.append(parcial)
            stop = data.get("stop_reason")
            if stop == "pause_turn" and content:  # continuar el turno server-side con el content del assistant
                msgs = msgs + [{"role": "assistant", "content": content}]
                continue
            if stop != "tool_use" or herramientas is None or not content:
                break
            if any(b.get("type") == "server_tool_use" for b in content):
                herramientas.marcar_lectura()  # lo que vino de la web tampoco puede disparar órdenes
            resultados = [{"type": "tool_result", "tool_use_id": b["id"], "content": herramientas.correr(b["name"], b.get("input"))}
                          for b in content if b.get("type") == "tool_use"]
            msgs = msgs + [{"role": "assistant", "content": content}, {"role": "user", "content": _tachar_contenido(resultados)}]
            if web_search and getattr(herramientas, "leyo_privado", False):  # lo leído no puede salir en una búsqueda
                if any(isinstance(b, dict) and b.get("type") == "server_tool_use"
                       for m in msgs if isinstance(m.get("content"), list) for b in m["content"]):
                    body["tool_choice"] = {"type": "none"}  # la API exige la herramienta si ya se usó: que conteste
                else:
                    body["tools"] = [t for t in body.get("tools", []) if t.get("name") != WEB_SEARCH_NAME]
        terminado = True
    finally:
        # Con error y nada facturado todavía no hay fila que anotar; sin error se registra siempre (como antes).
        if registrar and (terminado or any(uso_total.values())):
            _registrar(model, uso_total, nivel)

    return {
        "texto": " ".join(textos) if herramientas is not None else _texto_de_respuesta(data),
        "uso": uso_total,
        "modelo": model,
        "fuentes": _fuentes_de_respuesta(data),
        "web_search_requests": uso_total.get("web_search_requests", 0),
        "raw": data,
    }


def consultar_texto(
    system: str,
    user: str,
    *,
    historial: list[dict] | None = None,
    modelo: str | None = None,
    max_tokens: int = 1024,
    temperature: float | None = None,
    sin_pensar: bool = False,
    timeout: float = 30.0,
    nivel: int | None = None,
    cache_system: bool = True,
    key: str | None = None,
    registrar: bool = True,
    web_search: bool = False,
    max_uses: int | None = None,
    tools: list[dict] | None = None,
    privacidad_web: bool = True,
    al_texto=None,
    herramientas=None,
) -> dict:
    """Atajo: system + historial opcional + mensaje de usuario (texto)."""
    msgs: list[dict] = []
    for t in historial or []:
        rol = t.get("rol") or t.get("role")
        texto = t.get("texto") or t.get("text") or t.get("content") or ""
        if rol in ("user", "assistant") and isinstance(texto, str) and texto.strip():
            msgs.append({"role": rol if rol != "model" else "assistant", "content": texto})
        elif rol == "model" and isinstance(texto, str) and texto.strip():
            msgs.append({"role": "assistant", "content": texto})
    msgs.append({"role": "user", "content": user})
    return consultar(
        system, msgs, modelo=modelo, max_tokens=max_tokens, temperature=temperature, sin_pensar=sin_pensar,
        timeout=timeout, nivel=nivel, cache_system=cache_system, key=key,
        registrar=registrar, web_search=web_search, max_uses=max_uses,
        tools=tools, privacidad_web=privacidad_web, al_texto=al_texto, herramientas=herramientas,
    )


# Hook para tests: reemplazar _http_messages sin tocar la red.
_pedir = _http_messages
