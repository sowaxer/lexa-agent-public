"""Claves API desde la app: proveedor de IA a elección (Gemini, Claude, OpenAI...), Groq, Google Calendar.

Nunca muestra ni loguea el valor completo (solo últimos 4).
Claves secretas (LEXA_IA_KEY, LEXA_ANTHROPIC_KEY, GROQ_API_KEY, XAI_API_KEY) → cifradas en el llavero del sistema
(flow_lexa.secreto → voz_secreto). Sin llavero (o compu excluida): texto plano en el .env (600), como antes.
IA → LEXA_IA_PROVEEDOR / LEXA_IA_KEY (~/.config/voz/.env + llavero); LEXA_ANTHROPIC_KEY solo se lee por compat.
Groq → credentials de hyprwhspr (JSON, preserva el resto; hyprwhspr solo sabe leer texto plano) + llavero/.env.
GCal client id/secret → client.json vía gcal.guardar_client.
Probar: llamada mínima real (timeout 8 s), mockeable en tests.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from flow_lexa.paths import (
    es_test,
    exigir_escritura_ok,
    hyprwhspr_config,
    hyprwhspr_credentials,
    voz_config,
    voz_env_path,
)
from flow_lexa import io_atomico
from flow_lexa import secreto
from flow_lexa import textos as tx

TIMEOUT_PROBAR_S = 8.0

OK = "funciona"
INVALIDA = "invalida"
SIN_RED = "sin_conexion"

MSG = {
    OK: tx.CLAVES_OK,
    INVALIDA: tx.CLAVES_MALA,
    SIN_RED: tx.CLAVES_SIN_RED,
}

_http = None  # inyectable: callable(Request, timeout) → file-like / response


def set_http(fn):
    """Inyectar urllib para tests. None restaura la red real."""
    global _http
    _http = fn


def enmascarar(valor, n=4):
    """Solo últimos n caracteres. Nunca el valor completo."""
    s = str(valor or "").strip()
    if not s:
        return ""
    if len(s) <= n:
        return "…" + ("*" * len(s))
    return "…" + s[-n:]


def _chmod600(path):
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _chmod700(path):
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


def _leer_env_lineas(path):
    path = Path(path)
    if not path.is_file():
        return []
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines(True)
    except OSError:
        return []


def _upsert_env(path, claves_valores):
    """Escribe KEY=VAL en .env preservando el resto. chmod 600. No loguea valores.

    Las claves secretas van cifradas al llavero (y su línea sale del archivo); si el llavero
    no está o falla, quedan en el archivo en texto plano, como siempre.
    """
    path = Path(path)
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _chmod700(path.parent)
    mapa = {str(k): ("" if v is None else str(v)) for k, v in claves_valores.items()}
    al_llavero = {k for k in mapa if k in secreto.SECRETOS and secreto.guardar(k, mapa[k])}
    with io_atomico.bloqueo(path):
        lineas = _leer_env_lineas(path)
        vistos = set()
        out = []
        for line in lineas:
            raw = line.rstrip("\n")
            if not raw.strip() or raw.lstrip().startswith("#") or "=" not in raw:
                out.append(line if line.endswith("\n") else line + "\n")
                continue
            k, _, _rest = raw.partition("=")
            k = k.strip()
            if k in al_llavero:
                continue                      # ya está cifrada: fuera del texto plano
            if k in mapa:
                out.append(f"{k}={mapa[k]}\n")
                vistos.add(k)
            else:
                out.append(line if line.endswith("\n") else line + "\n")
        for k, v in mapa.items():
            if k not in vistos and k not in al_llavero:
                out.append(f"{k}={v}\n")
        io_atomico.escribir_unico(path, "".join(out), 0o600)
    return path


def _urlopen(req, timeout):
    fn = _http
    if fn is not None:
        return fn(req, timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _clasificar_http_error(err):
    if isinstance(err, urllib.error.HTTPError):
        code = int(getattr(err, "code", 0) or 0)
        if code in (401, 403):
            return INVALIDA
        if code == 400:
            # Anthropic/Groq suelen devolver 400 con key mala o body vacío
            body = ""
            try:
                body = err.read().decode("utf-8", "replace")[:200].lower()
            except Exception:
                body = ""
            if any(x in body for x in ("api key", "api_key", "invalid", "permission", "unauth")):
                return INVALIDA
            return INVALIDA
        if code >= 500:
            return SIN_RED
        return INVALIDA
    if isinstance(err, (urllib.error.URLError, TimeoutError, OSError)):
        return SIN_RED
    return SIN_RED


# --- Anthropic --------------------------------------------------------------

def guardar_anthropic(clave, env_path=None):
    clave = str(clave or "").strip()
    if len(clave) < 8:
        raise ValueError(tx.CLAVE_ANTHROPIC_CORTA)
    env_path = Path(env_path or voz_env_path())
    _upsert_env(env_path, {"LEXA_ANTHROPIC_KEY": clave})
    return {"env": str(env_path), "mascara": enmascarar(clave)}


def tiene_anthropic():
    return tiene_ia() and leer_ia()["proveedor"] == "anthropic"


def probar_anthropic(clave, timeout=TIMEOUT_PROBAR_S):
    """GET mínimo a /v1/models (no gasta tokens)."""
    clave = str(clave or "").strip()
    if len(clave) < 8:
        return INVALIDA
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/models",
        headers={
            "x-api-key": clave,
            "anthropic-version": "2023-06-01",
            "User-Agent": "flow-lexa",
        },
        method="GET",
    )
    try:
        with _urlopen(req, timeout=float(timeout)) as resp:
            code = int(getattr(resp, "status", None) or getattr(resp, "code", 200) or 200)
            try:
                resp.read(256)
            except Exception:
                pass
            return OK if 200 <= code < 300 else INVALIDA
    except Exception as err:
        return _clasificar_http_error(err)


# --- Proveedor de IA (un solo bloque) -----------------------------------------

# Ids = los de voice/bin/voz_llm.py (LEXA_IA_PROVEEDOR). Orden = el del desplegable.
PROVEEDORES_IA = ("gemini", "anthropic", "openai", "openrouter", "ollama", "compatible")
PROVEEDOR_SUGERIDO = "gemini"   # solo una sugerencia en la pantalla: nunca se preselecciona ni se usa de defecto
URL_BASE_IA = {
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://localhost:11434/v1",
}
# Dónde conseguir la clave (solo enlaces de ayuda; ninguno se usa de defecto).
URL_CLAVE_IA = {
    "gemini": "https://aistudio.google.com/apikey",
    "anthropic": "https://console.anthropic.com/settings/keys",
    "openai": "https://platform.openai.com/api-keys",
    "openrouter": "https://openrouter.ai/keys",
}
URL_DEFECTO_LOCAL = "http://localhost:11434/v1"
CLAVE_OPCIONAL = ("ollama", "compatible")   # piden URL y la clave es opcional


def detectar_proveedor(clave):
    """Misma regla que voz_llm.detectar_proveedor ('' si vacía o desconocida)."""
    c = str(clave or "").strip()
    if c.startswith("sk-ant-"):
        return "anthropic"
    if c.startswith("sk-or-"):
        return "openrouter"
    if c.startswith("AIza"):
        return "gemini"
    if c.startswith("sk-"):
        return "openai"
    return ""


def _parse_env(path):
    out = {}
    for line in _leer_env_lineas(path):
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        k, _, v = raw.partition("=")
        out[k.strip()] = v.strip().strip('"').strip("'")
    return secreto.completar(out)


def leer_ia(env_path=None):
    """Config guardada: {proveedor, key, modelo, url}. proveedor '' si no hay nada.

    Sin LEXA_IA_* pero con LEXA_ANTHROPIC_KEY → Claude configurado.
    """
    env = _parse_env(env_path or voz_env_path())
    prov = (env.get("LEXA_IA_PROVEEDOR") or "").strip().lower()
    key = (env.get("LEXA_IA_KEY") or "").strip()
    if prov not in PROVEEDORES_IA:
        prov = detectar_proveedor(key) if key else ""
    if not prov:
        ak = (env.get("LEXA_ANTHROPIC_KEY") or "").strip()
        if len(ak) >= 8:
            prov, key = "anthropic", ak
    if prov == "anthropic" and not key:
        key = (env.get("LEXA_ANTHROPIC_KEY") or "").strip()
    return {
        "proveedor": prov,
        "key": key,
        "modelo": (env.get("LEXA_IA_MODELO") or "").strip(),
        "url": (env.get("LEXA_IA_URL") or "").strip(),
    }


def tiene_ia(env_path=None):
    c = leer_ia(env_path)
    if not c["proveedor"]:
        return False
    return c["proveedor"] in CLAVE_OPCIONAL or len(c["key"]) >= 8


def guardar_ia(proveedor, clave="", modelo="", url="", env_path=None):
    """Escribe LEXA_IA_* (y LEXA_ANTHROPIC_KEY si es anthropic). Devuelve {env, mascara}.

    Clave vacía + mismo proveedor ya guardado → conserva la clave actual.
    """
    prov = str(proveedor or "").strip().lower()
    if prov not in PROVEEDORES_IA:
        raise ValueError(tx.IA_ELEGI_PROVEEDOR)
    env_path = Path(env_path or voz_env_path())
    clave = str(clave or "").strip()
    if not clave:
        previa = leer_ia(env_path)
        if previa["proveedor"] == prov:
            clave = previa["key"]
    if prov not in CLAVE_OPCIONAL and len(clave) < 8:
        raise ValueError(tx.CLAVE_IA_CORTA)
    url = str(url or "").strip()
    if prov in CLAVE_OPCIONAL:
        url = url or (URL_DEFECTO_LOCAL if prov == "ollama" else "")
        if prov == "compatible" and not url:
            raise ValueError(tx.IA_FALTA_URL)
    else:
        url = ""
    vals = {
        "LEXA_IA_PROVEEDOR": prov,
        "LEXA_IA_KEY": clave,
        "LEXA_IA_MODELO": str(modelo or "").strip(),
        "LEXA_IA_URL": url,
    }
    if prov == "anthropic":
        vals["LEXA_ANTHROPIC_KEY"] = clave
    _upsert_env(env_path, vals)
    return {"env": str(env_path), "mascara": enmascarar(clave)}


def probar_ia(proveedor, clave="", url="", timeout=TIMEOUT_PROBAR_S):
    """GET /models con los headers del proveedor (no gasta tokens). BLOQUEA: usar en hilo."""
    prov = str(proveedor or "").strip().lower()
    clave = str(clave or "").strip()
    if prov == "anthropic":
        return probar_anthropic(clave, timeout)
    if prov not in PROVEEDORES_IA:
        return INVALIDA
    if prov in CLAVE_OPCIONAL:
        base = str(url or "").strip() or (URL_DEFECTO_LOCAL if prov == "ollama" else "")
        if not base:
            return INVALIDA
    else:
        base = URL_BASE_IA[prov]
        if len(clave) < 8:
            return INVALIDA
    headers = {"User-Agent": "flow-lexa"}
    if clave:
        headers["Authorization"] = f"Bearer {clave}"   # también Gemini en su base openai
    req = urllib.request.Request(base.rstrip("/") + "/models", headers=headers, method="GET")
    try:
        with _urlopen(req, timeout=float(timeout)) as resp:
            code = int(getattr(resp, "status", None) or getattr(resp, "code", 200) or 200)
            try:
                resp.read(256)
            except Exception:
                pass
            return OK if 200 <= code < 300 else INVALIDA
    except Exception as err:
        return _clasificar_http_error(err)


# --- Groq -------------------------------------------------------------------

def _leer_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError, TypeError):
        return None


def guardar_groq(clave, cred_path=None, env_path=None, config_path=None):
    """Guarda en credentials de hyprwhspr (provider groq) + GROQ_API_KEY en .env.

    Si config.json tiene rest_api_key (legacy), lo actualiza preservando el resto.
    """
    clave = str(clave or "").strip()
    if len(clave) < 8:
        raise ValueError(tx.CLAVE_GROQ_CORTA)
    cred_path = Path(cred_path or hyprwhspr_credentials())
    env_path = Path(env_path or voz_env_path())
    config_path = Path(config_path or hyprwhspr_config())

    exigir_escritura_ok(cred_path)
    cred_path.parent.mkdir(parents=True, exist_ok=True)
    _chmod700(cred_path.parent)
    with io_atomico.bloqueo(cred_path):
        data = _leer_json(cred_path)
        if not isinstance(data, dict):
            data = {}
        data["groq"] = clave
        io_atomico.escribir_unico(cred_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n", 0o600)

    # Legacy: rest_api_key en config.json si el archivo existe (mismo lock que diccionario.py)
    if config_path.parent.is_dir():
        with io_atomico.bloqueo(config_path):
            cfg = _leer_json(config_path)
            if isinstance(cfg, dict) and (
                "rest_api_key" in cfg or os.environ.get("FLOW_LEXA_GROQ_EN_CONFIG") == "1"
            ):
                exigir_escritura_ok(config_path)
                cfg["rest_api_key"] = clave
                io_atomico.escribir_unico(config_path, json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", 0o600)

    _upsert_env(env_path, {"GROQ_API_KEY": clave})
    return {
        "credentials": str(cred_path),
        "env": str(env_path),
        "mascara": enmascarar(clave),
    }


def tiene_groq(cred_path=None, config_path=None):
    cred = _leer_json(cred_path or hyprwhspr_credentials())
    if isinstance(cred, dict):
        v = cred.get("groq") or cred.get("GROQ_API_KEY")
        if isinstance(v, str) and len(v.strip()) >= 8:
            return True
    cfg = _leer_json(config_path or hyprwhspr_config())
    if isinstance(cfg, dict):
        for k in ("groq_api_key", "api_key", "rest_api_key", "GROQ_API_KEY"):
            v = cfg.get(k)
            if isinstance(v, str) and len(v.strip()) >= 8 and not v.strip().startswith("${"):
                return True
    if len((secreto.leer("GROQ_API_KEY") or "").strip()) >= 8:
        return True
    env = (os.environ.get("GROQ_API_KEY") or "").strip()
    return (not es_test()) and len(env) >= 8


def probar_groq(clave, timeout=TIMEOUT_PROBAR_S):
    """GET mínimo a /openai/v1/models con Bearer. No transcribe audio."""
    clave = str(clave or "").strip()
    if len(clave) < 8:
        return INVALIDA
    url = "https://api.groq.com/openai/v1/models"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {clave}", "User-Agent": "flow-lexa"},
        method="GET",
    )
    try:
        with _urlopen(req, timeout=float(timeout)) as resp:
            code = int(getattr(resp, "status", None) or getattr(resp, "code", 200) or 200)
            try:
                resp.read(256)
            except Exception:
                pass
            if 200 <= code < 300:
                return OK
            if code in (401, 403):
                return INVALIDA
            return INVALIDA
    except Exception as err:
        return _clasificar_http_error(err)


# --- Google Calendar client -------------------------------------------------

def guardar_gcal(client_id, client_secret):
    from flow_lexa import gcal
    return gcal.guardar_client(client_id, client_secret)


def probar_gcal_client(client_id, client_secret, timeout=TIMEOUT_PROBAR_S):
    """Comprueba que id/secret no estén vacíos; ping opcional a accounts.google.com."""
    cid = str(client_id or "").strip()
    sec = str(client_secret or "").strip()
    if len(cid) < 8 or len(sec) < 8:
        return INVALIDA
    if not re.search(r"\.apps\.googleusercontent\.com$", cid) and "local" not in cid:
        # aceptar en tests / fakes
        if not es_test() and _http is None:
            pass  # no fallar solo por formato
    url = "https://accounts.google.com/.well-known/openid-configuration"
    req = urllib.request.Request(url, headers={"User-Agent": "flow-lexa"}, method="GET")
    try:
        with _urlopen(req, timeout=float(timeout)) as resp:
            code = int(getattr(resp, "status", None) or getattr(resp, "code", 200) or 200)
            try:
                resp.read(128)
            except Exception:
                pass
            if 200 <= code < 300:
                return OK
            return SIN_RED
    except Exception as err:
        return _clasificar_http_error(err)


# --- Voz premium (xAI «Eve») ------------------------------------------------
# La voz por defecto es la local (Piper). Con clave de xAI y VOZ_TTS=xai, Lexa habla con Eve;
# el texto que se lee viaja a xAI. voz_xai.py (voice) lee ~/.config/xai.env y VOZ_TTS.

def xai_env_path():
    if os.environ.get("LEXA_XAI_ENV"):
        return Path(os.environ["LEXA_XAI_ENV"])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return (Path(xdg) if xdg else Path.home() / ".config") / "xai.env"


def _valor_env(path, nombre):
    if nombre in secreto.SECRETOS:
        v = secreto.leer(nombre)
        if v:
            return v
    for linea in _leer_env_lineas(path):
        k, _, v = linea.strip().removeprefix("export ").partition("=")
        if k.strip() == nombre:
            return v.strip().strip("\"'")
    return ""


def tiene_xai(env_path=None):
    v = _valor_env(env_path or xai_env_path(), "XAI_API_KEY")
    if len(v) >= 8:
        return True
    return (not es_test()) and len((os.environ.get("XAI_API_KEY") or "").strip()) >= 8


def guardar_xai(clave, env_path=None):
    clave = str(clave or "").strip()
    if len(clave) < 8:
        raise ValueError(tx.CLAVE_XAI_CORTA)
    path = _upsert_env(env_path or xai_env_path(), {"XAI_API_KEY": clave})
    return {"env": str(path), "mascara": enmascarar(clave)}


def probar_xai(clave, timeout=TIMEOUT_PROBAR_S):
    """GET mínimo a /v1/models con Bearer. No genera audio ni gasta crédito."""
    clave = str(clave or "").strip()
    if len(clave) < 8:
        return INVALIDA
    req = urllib.request.Request(
        "https://api.x.ai/v1/models",
        headers={"Authorization": f"Bearer {clave}", "User-Agent": "flow-lexa"},
        method="GET",
    )
    try:
        with _urlopen(req, timeout=float(timeout)) as resp:
            code = int(getattr(resp, "status", None) or getattr(resp, "code", 200) or 200)
            return OK if 200 <= code < 300 else INVALIDA
    except Exception as err:
        return _clasificar_http_error(err)


def voz_premium_activa(config_path=None):
    return _valor_env(config_path or voz_config(), "VOZ_TTS") == "xai"


def poner_voz_premium(activa, config_path=None):
    """VOZ_TTS=xai (premium) o la quita (voz local Piper, por defecto). Preserva el resto."""
    path = Path(config_path or voz_config())
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with io_atomico.bloqueo(path):
        out = [l for l in _leer_env_lineas(path) if l.partition("=")[0].strip() != "VOZ_TTS"]
        out = [l if l.endswith("\n") else l + "\n" for l in out]
        if activa:
            out.append("VOZ_TTS=xai\n")
        io_atomico.escribir_unico(path, "".join(out), 0o600)
    return bool(activa)


def mensaje_prueba(codigo):
    return MSG.get(codigo, MSG[SIN_RED])


def leer_ciudad(config_path=None):
    """LEXA_CIUDAD de config.txt ('' si no hay). La misma que lee el clima."""
    try:
        for linea in Path(config_path or voz_config()).read_text(encoding="utf-8", errors="replace").splitlines():
            k, sep, v = linea.strip().partition("=")
            if sep and k.strip() == "LEXA_CIUDAD":
                return v.strip().strip("\"'")
    except OSError:
        pass
    return ""


def guardar_ciudad(ciudad, config_path=None):
    """Guarda LEXA_CIUDAD en config.txt preservando el resto; vacía la quita."""
    ciudad = " ".join(str(ciudad or "").split())
    path = Path(config_path or voz_config())
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with io_atomico.bloqueo(path):
        try:
            lineas = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            lineas = []
        out = [l for l in lineas if l.partition("=")[0].strip() != "LEXA_CIUDAD"]
        if ciudad:
            out.append(f"LEXA_CIUDAD={ciudad}")
        io_atomico.escribir_unico(path, "\n".join(out) + ("\n" if out else ""), 0o600)
    return ciudad


# --- Cifrado: migración y estado ---------------------------------------------

def estado_cifrado():
    """'cifrado' | 'sin_llavero' | 'excluido'. BLOQUEA hasta 4 s la primera vez (sondeo del llavero)."""
    return secreto.modo()


def hay_claves_en_texto_plano(env_path=None, xai_path=None):
    """¿Queda alguna clave secreta escrita en un archivo (.env de voz o xai.env)?"""
    for path in (env_path or voz_env_path(), xai_path or xai_env_path()):
        for linea in _leer_env_lineas(path):
            k, _, v = linea.strip().removeprefix("export ").partition("=")
            if k.strip() in secreto.SECRETOS and v.strip().strip("\"'"):
                return True
    return False


def migrar_a_llavero(env_path=None, xai_path=None):
    """Pasa al llavero las claves en texto plano y las saca de los archivos (el que queda vacío se borra).

    Corre al abrir la app. Sin llavero o en una compu excluida no toca nada.
    Devuelve {"modo", "movidas": [nombres], "texto_plano": bool}. Nunca devuelve valores.
    """
    modo = secreto.modo()
    movidas = []
    if modo == "cifrado":
        for path in (env_path or voz_env_path(), xai_path or xai_env_path()):
            path = Path(path)
            if not path.is_file():
                continue
            with io_atomico.bloqueo(path):
                movidas += secreto.migrar_archivo(path)["movidas"]
    return {"modo": modo, "movidas": movidas,
            "texto_plano": hay_claves_en_texto_plano(env_path, xai_path)}


def borrar_del_llavero():
    """Saca del llavero todas las claves de Lexa (Borrar datos › claves, desinstalar)."""
    return secreto.borrar_todo()
