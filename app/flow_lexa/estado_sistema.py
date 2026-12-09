"""Estado del sistema: mic, hyprwhspr, claves, IA, ydotool, Piper, Calendar, atajos.

Nunca ejecuta sudo. Nunca lee ni muestra el valor de una clave.
Los chequeos reales se pueden mockear inyectando callables.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

from flow_lexa.paths import (
    data_dir,
    es_test,
    gcal_dir,
    home_login,
    hyprwhspr_config,
    voz_env_path,
)
from flow_lexa import arreglar, claves
from flow_lexa import textos as tx

# verde = ok, amarillo = incompleto / avisable, rojo = falta
OK = "verde"
AVISO = "amarillo"
MAL = "rojo"

IDS = (
    "microfono",
    "hyprwhspr",
    "groq",
    "anthropic",   # id histórico: es la fila «IA» (cualquier proveedor)
    "ydotool",
    "piper",
    "gcal",
    "atajos",
)


# fila -> id del arreglo en arreglar.py (None = la fila no tiene arreglo propio)
ARREGLO_DE_FILA = {
    "microfono": "microfono",
    "hyprwhspr": "hyprwhspr",
    "ydotool": "ydotool",
    "piper": "piper",
}


def _which(nombre, which_fn=None):
    """Busca en el PATH y, sin which_fn, también en ~/.local/bin: recién instalado, muchas distros
    (Ubuntu, Debian) no lo suman al PATH hasta volver a entrar a la sesión."""
    fn = which_fn or shutil.which
    try:
        r = fn(nombre)
    except Exception:
        r = None
    if r or which_fn is not None:
        return r
    local = os.path.join(os.path.expanduser("~/.local/bin"), nombre)
    return local if os.access(local, os.X_OK) else None


def chequear_microfono(fn=None):
    """Placa de sonido presente. No abre el micrófono."""
    if fn is not None:
        ok = bool(fn())
        return {
            "id": "microfono",
            "nombre": tx.ARRANQUE_PASO1,
            "estado": OK if ok else MAL,
            "detalle": tx.BTN_OK if ok else tx.SIST_SIN_PLACA,
            "comando": (
                None if ok else
                "pactl list short sources | head"
            ),
        }
    env = os.environ.get("FLOW_LEXA_MIC_OK")
    if env is not None and str(env).strip() != "":
        ok = str(env).strip().lower() in ("1", "true", "yes", "on")
    elif es_test():
        ok = False
    else:
        try:
            t = Path("/proc/asound/cards").read_text(encoding="utf-8", errors="replace")
            ok = bool(t.strip()) and "no such" not in t.lower()
        except OSError:
            ok = Path("/dev/snd").exists()
    return {
        "id": "microfono",
        "nombre": tx.ARRANQUE_PASO1,
        "estado": OK if ok else MAL,
        "detalle": tx.BTN_OK if ok else tx.SIST_SIN_PLACA,
        "comando": None if ok else "pactl list short sources | head",
    }


def chequear_hyprwhspr(fn=None):
    """Servicio de usuario hyprwhspr activo."""
    if fn is not None:
        activo = bool(fn())
    else:
        env = os.environ.get("FLOW_LEXA_HYPRWHSPR_ACTIVO")
        if env is not None and str(env).strip() != "":
            activo = str(env).strip().lower() in ("1", "true", "yes", "on", "active")
        elif es_test():
            activo = False
        else:
            try:
                r = subprocess.run(
                    ["systemctl", "--user", "is-active", "hyprwhspr"],
                    capture_output=True, text=True, timeout=1, check=False,
                )
                activo = (r.stdout or "").strip() == "active"
            except (OSError, subprocess.SubprocessError):
                activo = False
    return {
        "id": "hyprwhspr",
        "nombre": tx.SIST_HYPRWHSPR,
        "estado": OK if activo else MAL,
        "detalle": tx.SIST_ACTIVO if activo else tx.SIST_APAGADO,
        "comando": None if activo else "systemctl --user enable --now hyprwhspr",
    }


def _leer_json_seguro(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError, TypeError):
        return None


def chequear_groq(config_fn=None):
    """Clave Groq en credentials de hyprwhspr (solo presencia, nunca el valor)."""
    from flow_lexa.paths import hyprwhspr_credentials

    tiene = False
    if config_fn is not None:
        cfg = config_fn()
        if isinstance(cfg, dict):
            # mock puede devolver credentials o config
            for k in ("groq", "groq_api_key", "api_key", "GROQ_API_KEY", "rest_api_key"):
                v = cfg.get(k)
                if isinstance(v, str) and len(v.strip()) >= 8 and not v.strip().startswith("${"):
                    tiene = True
                    break
    else:
        cred = _leer_json_seguro(hyprwhspr_credentials())
        if isinstance(cred, dict):
            v = cred.get("groq") or cred.get("GROQ_API_KEY")
            if isinstance(v, str) and len(v.strip()) >= 8:
                tiene = True
        if not tiene:
            cfg = _leer_json_seguro(hyprwhspr_config())
            if isinstance(cfg, dict):
                for k in ("groq_api_key", "api_key", "GROQ_API_KEY", "rest_api_key", "openai_api_key"):
                    v = cfg.get(k)
                    if isinstance(v, str) and v.strip() and not v.strip().startswith("${"):
                        tiene = len(v.strip()) >= 8
                        break
                if not tiene:
                    for clave in ("rest_api", "transcription", "backend"):
                        sub = cfg.get(clave)
                        if isinstance(sub, dict):
                            for k in ("api_key", "groq_api_key", "key"):
                                v = sub.get(k)
                                if isinstance(v, str) and len(v.strip()) >= 8:
                                    tiene = True
                                    break
                        if tiene:
                            break
        if not tiene:
            env_k = (os.environ.get("GROQ_API_KEY") or "").strip()
            if env_k and not es_test():
                tiene = len(env_k) >= 8
    estado = OK if tiene else MAL
    return {
        "id": "groq",
        "nombre": tx.SIST_CLAVE_GROQ,
        "estado": estado,
        "detalle": tx.SIST_GROQ_OK if tiene else tx.SIST_GROQ_FALTA,
        "comando": None if tiene else None,
        "accion": None if tiene else "cargar_clave",
        "accion_label": None if tiene else tx.CARGAR_CLAVE,
        "clave_tipo": "groq",
    }


def _ia_desde_entorno():
    """Config de IA ya cargada en el entorno (nunca abre el .env)."""
    e = os.environ
    prov = (e.get("LEXA_IA_PROVEEDOR") or "").strip().lower()
    key = (e.get("LEXA_IA_KEY") or e.get("LEXA_ANTHROPIC_KEY") or "").strip()
    if prov not in claves.PROVEEDORES_IA:
        prov = claves.detectar_proveedor(key) if key else ""
        if not prov and len(key) >= 8:
            prov = "anthropic"
    return {"proveedor": prov, "key": key}


def chequear_anthropic(env_path_fn=None, env_fn=None):
    """Fila «IA»: ¿el proveedor elegido tiene clave (u Ollama, que no la necesita)?

    Solo mira presencia y nombre del proveedor; nunca devuelve el valor de la clave.
    """
    path = Path(env_path_fn()) if env_path_fn is not None else voz_env_path()
    try:
        cfg = claves.leer_ia(path)
    except Exception:
        cfg = {"proveedor": "", "key": ""}
    ok = claves.tiene_ia(path)
    if not ok:
        ent = env_fn() if env_fn is not None else _ia_desde_entorno()
        if isinstance(ent, str):
            ent = {"proveedor": "anthropic" if len(ent.strip()) >= 8 else "", "key": ent.strip()}
        prov = ent.get("proveedor") or ""
        if prov and (prov in claves.CLAVE_OPCIONAL or len(ent.get("key", "")) >= 8):
            cfg, ok = ent, True
    prov = cfg.get("proveedor") or ""
    if ok:
        nombre = _nombre_proveedor(prov)
        det = (tx.SIST_IA_OK_LOCAL if prov == "ollama" else tx.SIST_IA_OK).format(proveedor=nombre)
    else:
        det = tx.SIST_IA_FALTA
    return {
        "id": "anthropic",
        "nombre": tx.SIST_CLAVE_IA,
        "estado": OK if ok else MAL,
        "detalle": det,
        "comando": None,
        "accion": None if ok else "cargar_clave",
        "accion_label": None if ok else tx.CARGAR_CLAVE,
        "clave_tipo": "ia",
    }


def _nombre_proveedor(pid):
    try:
        return list(tx.IA_PROVEEDORES)[list(claves.PROVEEDORES_IA).index(pid)].split(" (")[0]
    except (ValueError, IndexError):
        return pid


def chequear_atajos(archivos_fn=None):
    """¿flow-lexa-binds está incluido en la config de Hyprland? Solo lectura."""
    from flow_lexa import atajos_hypr
    try:
        archivos = (archivos_fn or atajos_hypr.archivos_config)()
    except Exception:
        archivos = []
    if not archivos:
        from flow_lexa import atajos_escritorio  # sin Hyprland: Lexa los pone sola donde sabe; el resto, a mano
        esc = atajos_escritorio.actual()
        textos = {"gnome": (tx.SIST_ATAJOS_GNOME_OK, tx.SIST_ATAJOS_GNOME_FALTA),
                  "cinnamon": (tx.SIST_ATAJOS_CINNAMON_OK, tx.SIST_ATAJOS_CINNAMON_FALTA),
                  "kde": (tx.SIST_ATAJOS_KDE_OK, tx.SIST_ATAJOS_KDE_FALTA)}
        if esc is None:
            estado, det, arreglo = AVISO, tx.SIST_ATAJOS_MANUAL, None
        else:
            ok_t, falta_t = textos.get(esc.id, (tx.SIST_ATAJOS_ESC_OK, tx.SIST_ATAJOS_ESC_FALTA))
            if esc.tiene():
                estado, det, arreglo = OK, ok_t.format(escritorio=esc.nombre), None
            else:
                estado, det, arreglo = AVISO, falta_t.format(escritorio=esc.nombre), "atajos"
    elif atajos_hypr.tiene_include(archivos):
        estado, det, arreglo = OK, tx.SIST_ATAJOS_OK, None
    elif atajos_hypr.ya_tiene_binds(archivos):
        estado, det, arreglo = OK, tx.SIST_ATAJOS_TUYOS, None
    else:
        estado, det, arreglo = AVISO, tx.SIST_ATAJOS_FALTA, "atajos"
    return {
        "id": "atajos",
        "nombre": tx.SIST_ATAJOS,
        "estado": estado,
        "detalle": det,
        "comando": None if estado == OK else "flow-lexa atajos instalar",
        "arreglo": arreglo,
    }


def chequear_ydotool(which_fn=None):
    path = _which("ydotool", which_fn)
    ok = bool(path)
    return {
        "id": "ydotool",
        "nombre": tx.SIST_YDOTOOL,
        "estado": OK if ok else AVISO,
        "detalle": tx.SIST_EN_PATH if ok else tx.SIST_NO_PATH,
        "comando": (
            None if ok else
            tx.SIST_CMD_YDOTOOL
        ),
    }


def _venv_piper():
    """El venv que arma voice/install.sh (o LEXA_PIPER_PYTHON / VOZ_PIPER_PYTHON)."""
    for var in ("LEXA_PIPER_PYTHON", "VOZ_PIPER_PYTHON"):
        if os.environ.get(var):
            return os.environ[var]
    return os.path.expanduser("~/.local/share/voz/piper/venv/bin/python")


def chequear_piper(which_fn=None, venv_fn=None):
    """Piper de verdad (su venv o el comando piper); voz-hablar solo no alcanza: sin Piper no habla."""
    venv = (venv_fn or _venv_piper)()
    path = (venv if venv and os.access(venv, os.X_OK) else None) or _which("piper", which_fn)
    ok = bool(path)
    return {
        "id": "piper",
        "nombre": tx.SIST_PIPER,
        "estado": OK if ok else AVISO,
        "detalle": tx.BTN_OK if ok else tx.SIST_PIPER_FALTA,
        "comando": (
            None if ok else
            tx.SIST_CMD_PIPER
        ),
    }


def chequear_gcal(token_fn=None):
    """Token de Google Calendar presente (archivo), sin leer secretos."""
    if token_fn is not None:
        tiene = bool(token_fn())
    else:
        d = gcal_dir()
        tiene = False
        for nombre in ("token.json", "tokens.json", "credentials.json"):
            p = d / nombre
            try:
                if p.is_file() and p.stat().st_size > 0:
                    tiene = True
                    break
            except OSError:
                pass
        if not tiene:
            # también client + token en subdirs
            try:
                for p in d.glob("**/*token*"):
                    if p.is_file() and p.stat().st_size > 0:
                        tiene = True
                        break
            except OSError:
                pass
    return {
        "id": "gcal",
        "nombre": "Google Calendar",
        "estado": OK if tiene else AVISO,
        "detalle": tx.SIST_TOKEN_OK if tiene else tx.SIST_TOKEN_FALTA,
        "comando": (
            None if tiene else
            tx.SIST_CMD_GCAL
        ),
    }


def chequear_todo(mocks=None):
    """Lista de filas en orden. mocks: dict id → callable que reemplaza el chequeo, o dict resultado."""
    mocks = mocks or {}
    out = []
    for i in IDS:
        m = mocks.get(i)
        if isinstance(m, dict) and "estado" in m:
            fila = dict(m)
            fila.setdefault("id", i)
            out.append(fila)
            continue
        if i == "microfono":
            out.append(chequear_microfono(fn=m if callable(m) else None))
        elif i == "hyprwhspr":
            out.append(chequear_hyprwhspr(fn=m if callable(m) else None))
        elif i == "groq":
            out.append(chequear_groq(config_fn=m if callable(m) else None))
        elif i == "anthropic":
            out.append(chequear_anthropic(env_path_fn=m if callable(m) else None))
        elif i == "ydotool":
            out.append(chequear_ydotool(which_fn=m if callable(m) else None))
        elif i == "piper":
            out.append(chequear_piper(which_fn=m if callable(m) else None))
        elif i == "gcal":
            out.append(chequear_gcal(token_fn=m if callable(m) else None))
        elif i == "atajos":
            out.append(chequear_atajos(archivos_fn=m if callable(m) else None))
    for f in out:
        f.setdefault("arreglo", ARREGLO_DE_FILA.get(f.get("id")))
        f["auto"] = bool(f.get("arreglo")) and arreglar.es_automatico(f["arreglo"])
    return out


