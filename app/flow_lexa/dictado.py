"""Ajustes de dictado en config.txt: solo 3 claves, backup .bak, atómico."""
from pathlib import Path

from flow_lexa.io_atomico import bloqueo, escribir_atomico
from flow_lexa.paths import exigir_escritura_ok, voz_config

CLAVES = ("DICTADO_ESC", "DICTADO_MANOS_LIBRES", "DICTADO_MAX_SEGUNDOS")
DEFAULTS = {
    "DICTADO_ESC": "1",
    "DICTADO_MANOS_LIBRES": "1",
    "DICTADO_MAX_SEGUNDOS": "300",
}


def _parsear(texto):
    cfg = {}
    for line in (texto or "").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        cfg[k.strip()] = v.strip()
    return cfg


def leer(path=None):
    """Solo las 3 claves de dictado. Faltantes → default (Esc y manos on, 300 s)."""
    ruta = Path(path or voz_config())
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError:
        texto = ""
    crudo = _parsear(texto)
    out = dict(DEFAULTS)
    if crudo.get("DICTADO_ESC") == "0":
        out["DICTADO_ESC"] = "0"
    elif crudo.get("DICTADO_ESC"):
        out["DICTADO_ESC"] = "1"
    if crudo.get("DICTADO_MANOS_LIBRES") == "0":
        out["DICTADO_MANOS_LIBRES"] = "0"
    elif crudo.get("DICTADO_MANOS_LIBRES"):
        out["DICTADO_MANOS_LIBRES"] = "1"
    if "DICTADO_MAX_SEGUNDOS" in crudo:
        try:
            n = int(str(crudo["DICTADO_MAX_SEGUNDOS"]).strip())
            if n >= 0:
                out["DICTADO_MAX_SEGUNDOS"] = str(n)
        except (TypeError, ValueError):
            pass
    return out


def _valor(clave, bruto):
    clave = str(clave or "").strip()
    if clave not in CLAVES:
        raise ValueError(f"clave no permitida: {clave}")
    s = "" if bruto is None else str(bruto).strip()
    if clave == "DICTADO_MAX_SEGUNDOS":
        try:
            n = int(s)
        except (TypeError, ValueError):
            raise ValueError("DICTADO_MAX_SEGUNDOS: un número (0 = sin tope)") from None
        if n < 0:
            raise ValueError("DICTADO_MAX_SEGUNDOS: 0 o más")
        return str(n)
    if s.lower() in ("0", "off", "no", "false"):
        return "0"
    return "1"


def guardar(valores, path=None):
    """Escribe SOLO CLAVES. El resto de config.txt no se toca. Backup .bak."""
    if not isinstance(valores, dict):
        raise ValueError("valores no es un dict")
    extras = [k for k in valores if k not in CLAVES]
    if extras:
        raise ValueError("no escribo otras claves: " + ", ".join(extras))
    nuevos = {}
    for k in CLAVES:
        if k in valores:
            nuevos[k] = _valor(k, valores[k])
    if not nuevos:
        return leer(path)
    ruta = Path(path or voz_config())
    exigir_escritura_ok(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with bloqueo(ruta):
        return _guardar_locked(ruta, nuevos)


def _guardar_locked(ruta, nuevos):
    try:
        texto = ruta.read_text(encoding="utf-8")
        existia = True
    except OSError:
        texto = ""
        existia = False
    lineas = texto.splitlines()
    if texto.endswith("\n"):
        nl_final = True
    else:
        nl_final = bool(lineas)
    vistos = set()
    # De abajo hacia arriba: actualizar la última aparición no comentada.
    for i in range(len(lineas) - 1, -1, -1):
        s = lineas[i].strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k = s.split("=", 1)[0].strip()
        if k in nuevos and k not in vistos:
            lineas[i] = f"{k}={nuevos[k]}"
            vistos.add(k)
    for k in CLAVES:
        if k in nuevos and k not in vistos:
            lineas.append(f"{k}={nuevos[k]}")
    cuerpo = "\n".join(lineas)
    if cuerpo:
        cuerpo += "\n"
    elif nl_final or existia:
        cuerpo = ""
    escribir_atomico(ruta, cuerpo, backup=existia)
    return leer(ruta)
