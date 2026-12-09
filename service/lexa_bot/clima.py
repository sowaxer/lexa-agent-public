"""Clima nivel 0: Open-Meteo (sin API key, sin LLM).

Geocoding por nombre de ciudad + forecast current/daily.
Ciudad default: LEXA_CIUDAD (entorno, .env o config.txt); si no hay, se pide (sin inventar una) (la ubicación por IP es opcional con LEXA_UBICACION_AUTO=1 y falla con VPN).
Unidades: LEXA_CLIMA_UNIDAD = C|F (default: C salvo locale en_US).
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Hook para tests (reemplazar sin red).
_http_get_json = None  # type: ignore[assignment]


def _strip(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.lower()).strip()


UBICACION_CACHE = os.path.expanduser("~/.cache/lexa/ubicacion.json")
UBICACION_URL = "https://ipapi.co/json/"


def ubicacion_auto(ahora: float | None = None) -> str | None:
    """Ciudad según la IP de la conexión (ipapi.co, sin clave). Caché de 6 h; None si no se pudo."""
    import time
    t = time.time() if ahora is None else ahora
    try:
        with open(UBICACION_CACHE, encoding="utf-8") as f:
            d = json.load(f)
        if t - float(d.get("ts", 0)) < 6 * 3600 and d.get("ciudad"):
            return str(d["ciudad"])
    except (OSError, ValueError):
        pass
    try:
        req = urllib.request.Request(UBICACION_URL, headers={"User-Agent": "lexa-agent/clima"})
        with urllib.request.urlopen(req, timeout=3) as r:
            ciudad = str((json.loads(r.read().decode("utf-8")) or {}).get("city") or "").strip()
    except Exception:
        return None
    if not ciudad:
        return None
    try:
        os.makedirs(os.path.dirname(UBICACION_CACHE), exist_ok=True)
        with open(UBICACION_CACHE, "w", encoding="utf-8") as f:
            json.dump({"ts": t, "ciudad": ciudad}, f)
    except OSError:
        pass
    return ciudad


GEOCLUE_BIN = "/usr/lib/geoclue-2.0/demos/where-am-i"
GEOCLUE_CACHE = os.path.expanduser("~/.cache/lexa/geoclue.json")


def ubicacion_geoclue(ahora: float | None = None) -> dict[str, Any] | None:
    """Ubicación real vía geoclue (where-am-i), sin IP. Caché 1 h; None si geoclue no responde."""
    import subprocess
    import time
    t = time.time() if ahora is None else ahora
    try:
        with open(GEOCLUE_CACHE, encoding="utf-8") as f:
            d = json.load(f)
        if t - float(d.get("ts", 0)) < 3600:
            return {"name": "tu ubicación", "latitude": float(d["lat"]), "longitude": float(d["lon"]),
                    "country": "", "admin1": ""}
    except (OSError, ValueError, KeyError):
        pass
    try:
        out = subprocess.run([GEOCLUE_BIN, "-t", "8"], capture_output=True, text=True, timeout=12).stdout
        # Último bloque "New location": con VPN geoclue cae a GeoIP (25 km, ciudad equivocada): se descarta.
        bloque = out.split("New location:")[-1]
        if float(re.search(r"Accuracy:\s*([\d.]+)", bloque).group(1)) > 5000:
            return None
        lat = float(re.search(r"Latitude:\s*(-?[\d.]+)", bloque).group(1))
        lon = float(re.search(r"Longitude:\s*(-?[\d.]+)", bloque).group(1))
    except Exception:
        return None
    try:
        os.makedirs(os.path.dirname(GEOCLUE_CACHE), exist_ok=True)
        with open(GEOCLUE_CACHE, "w", encoding="utf-8") as f:
            json.dump({"ts": t, "lat": lat, "lon": lon}, f)
    except OSError:
        pass
    return {"name": "tu ubicación", "latitude": lat, "longitude": lon, "country": "", "admin1": ""}


def _env_archivo(clave: str) -> str:
    """Lee una variable no secreta de ~/.config/voz/.env (LEXA_ENV / VOZ_ENV pisan la ruta)."""
    ruta = os.environ.get("LEXA_ENV") or os.environ.get("VOZ_ENV") or os.path.expanduser("~/.config/voz/.env")
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                k, sep, v = linea.strip().partition("=")
                if sep and k.strip().removeprefix("export ").strip() == clave:
                    return v.strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _config_archivo(clave: str) -> str:
    """Lee una variable de ~/.config/voz/config.txt (LEXA_CONFIG / VOZ_CONFIG / XDG_CONFIG_HOME pisan la ruta)."""
    ruta = os.environ.get("FLOW_LEXA_CONFIG") or os.environ.get("VOZ_CONFIG")
    if not ruta:
        xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        ruta = os.path.join(xdg, "voz", "config.txt")
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea.startswith("#"):
                    continue
                k, sep, v = linea.partition("=")
                if sep and k.strip() == clave:
                    return v.strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _valor(clave: str) -> str:
    """Entorno > .env > config.txt."""
    return (os.environ.get(clave) or _env_archivo(clave) or _config_archivo(clave)).strip()


MSG_FALTA_CIUDAD = "Decime tu ciudad: en Ajustes o diciendo «mi ciudad es X»."


def guardar_ciudad(ciudad: str, ruta: str | None = None) -> str:
    """Guarda LEXA_CIUDAD en config.txt (vacía la borra). Lista para «mi ciudad es X»."""
    ciudad = " ".join((ciudad or "").replace("\n", " ").split())
    if not ruta:
        ruta = os.environ.get("FLOW_LEXA_CONFIG") or os.environ.get("VOZ_CONFIG") or os.path.join(
            os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "voz", "config.txt")
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = f.read().splitlines()
    except OSError:
        lineas = []
    out = [l for l in lineas if l.partition("=")[0].strip() != "LEXA_CIUDAD"]
    if ciudad:
        out.append(f"LEXA_CIUDAD={ciudad}")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + ("\n" if out else ""))
    return ciudad


def extraer_mi_ciudad(texto: str) -> str:
    """'mi ciudad es Córdoba' / 'vivo en Lima' → 'Córdoba' / 'Lima' ('' si no es esa frase)."""
    m = re.match(r"(?i)^\s*(?:mi ciudad es|mi ciudad:|vivo en|estoy en|my city is|i live in)\s+([^\W\d_][\w .'\-,áéíóúüñÁÉÍÓÚÜÑ]{1,60}?)\s*[.!]?\s*$", texto or "")
    return m.group(1).strip() if m else ""


def ciudad_default() -> str:
    """Ciudad configurada (LEXA_CIUDAD) o ubicación automática si está activada; '' si no hay ninguna."""
    env = _valor("LEXA_CIUDAD")
    if env:
        return env
    # La IP miente con VPN (da otra ciudad): la ubicación automática es opcional (LEXA_UBICACION_AUTO=1).
    if os.environ.get("LEXA_UBICACION_AUTO") == "1" and _http_get_json is None:
        return ubicacion_auto() or ""
    return ""


def _es_locale_us() -> bool:
    for k in ("LC_MEASUREMENT", "LC_ALL", "LANG"):
        v = os.environ.get(k, "")
        if v and v not in ("C", "POSIX"):
            return v.split(".")[0].split("@")[0].upper() in ("EN_US", "US")
    return False


def unidad_temp() -> str:
    """'celsius' o 'fahrenheit'. Configurable (LEXA_CLIMA_UNIDAD C|F); por defecto °C salvo locale en_US."""
    u = (_valor("LEXA_CLIMA_UNIDAD") or _valor("LEXA_TEMP_UNIT") or ("F" if _es_locale_us() else "C")).upper()
    if u in ("F", "FAHRENHEIT", "°F"):
        return "fahrenheit"
    return "celsius"


def simbolo_temp() -> str:
    return "°F" if unidad_temp() == "fahrenheit" else "°C"


def _get_json(url: str, timeout: float = 8.0) -> dict[str, Any]:
    if _http_get_json is not None:
        return _http_get_json(url)
    req = urllib.request.Request(url, headers={"User-Agent": "lexa-agent/clima"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Open-Meteo HTTP {e.code}") from e
    except (TimeoutError, urllib.error.URLError) as e:
        raise RuntimeError("Sin conexión a Open-Meteo.") from e


def geocode(nombre: str) -> dict[str, Any] | None:
    """Devuelve {name, latitude, longitude, country, admin1} o None."""
    q = (nombre or "").strip()
    if not q:
        return None
    url = GEO_URL + "?" + urllib.parse.urlencode({
        "name": q, "count": 1, "language": "es", "format": "json",
    })
    data = _get_json(url)
    results = data.get("results") if isinstance(data, dict) else None
    if not results:
        return None
    r = results[0]
    return {
        "name": r.get("name") or q,
        "latitude": float(r["latitude"]),
        "longitude": float(r["longitude"]),
        "country": r.get("country") or "",
        "admin1": r.get("admin1") or "",
    }


def forecast(lat: float, lon: float) -> dict[str, Any]:
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "current": "temperature_2m,apparent_temperature,precipitation,weather_code",
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_sum,precipitation_probability_max"
        ),
        "forecast_days": 2,
        "timezone": "auto",
        "temperature_unit": unidad_temp(),
    }
    url = FORECAST_URL + "?" + urllib.parse.urlencode(params)
    return _get_json(url)


def _num(v: Any, nd: int = 0) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "?"
    if nd <= 0:
        return str(int(round(x)))
    return f"{x:.{nd}f}".rstrip("0").rstrip(".")


def frase_clima(lugar: dict[str, Any], data: dict[str, Any], *, manana: bool = False) -> str:
    """Texto corto para decir en voz alta."""
    sym = simbolo_temp()
    nombre = lugar.get("name") or "ahí"
    admin = lugar.get("admin1") or ""
    pais = lugar.get("country") or ""
    donde = nombre
    if admin and admin.lower() not in nombre.lower():
        donde = f"{nombre}, {admin}"
    elif pais and pais.lower() not in donde.lower():
        donde = f"{nombre} ({pais})"

    cur = data.get("current") if isinstance(data.get("current"), dict) else {}
    daily = data.get("daily") if isinstance(data.get("daily"), dict) else {}

    temp = _num(cur.get("temperature_2m"))
    sens = _num(cur.get("apparent_temperature"))
    lluvia_ahora = cur.get("precipitation")
    try:
        lluvia_mm = float(lluvia_ahora or 0)
    except (TypeError, ValueError):
        lluvia_mm = 0.0

    tmax = (daily.get("temperature_2m_max") or [None, None])
    tmin = (daily.get("temperature_2m_min") or [None, None])
    pprob = (daily.get("precipitation_probability_max") or [None, None])
    psum = (daily.get("precipitation_sum") or [None, None])

    if manana:
        idx = 1 if len(tmax) > 1 else 0
        partes = [
            f"Mañana en {donde}: entre {_num(tmin[idx])} y {_num(tmax[idx])}{sym}",
        ]
        try:
            prob = int(pprob[idx] or 0)
        except (TypeError, ValueError):
            prob = 0
        try:
            mm = float(psum[idx] or 0)
        except (TypeError, ValueError):
            mm = 0.0
        if prob >= 40 or mm >= 1:
            partes.append(f"probabilidad de lluvia ~{prob}%")
        else:
            partes.append("poca chance de lluvia")
        return ". ".join(partes) + "."

    partes = [
        f"En {donde} hay {temp}{sym} (sensación {sens}{sym})",
    ]
    if lluvia_mm >= 0.2:
        partes.append(f"está lloviendo un poco ({_num(lluvia_mm, 1)} mm)")
    else:
        partes.append("sin lluvia ahora")
    if tmax and tmax[0] is not None:
        partes.append(
            f"hoy entre {_num(tmin[0])} y {_num(tmax[0])}{sym}"
        )
        try:
            prob = int(pprob[0] or 0)
        except (TypeError, ValueError):
            prob = 0
        if prob >= 40:
            partes.append(f"lluvia hoy ~{prob}%")
    if len(tmax) > 1 and tmax[1] is not None:
        try:
            prob_m = int(pprob[1] or 0)
        except (TypeError, ValueError):
            prob_m = 0
        extra = f"mañana {_num(tmin[1])}–{_num(tmax[1])}{sym}"
        if prob_m >= 40:
            extra += f", lluvia ~{prob_m}%"
        partes.append(extra)
    return ". ".join(partes) + "."


def extraer_ciudad(texto: str) -> str:
    """Saca ciudad de frases tipo 'clima en Denver' / 'va a llover mañana en Boulder'."""
    n = (texto or "").strip()
    if not n:
        return ciudad_default()
    m = re.search(
        r"(?i)\b(?:en|de|para)\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'\-]{2,40})\s*$",
        n,
    )
    if m:
        cand = m.group(1).strip(" .")
        # quitar muletillas finales
        cand = re.sub(
            r"(?i)\b(hoy|manana|mañana|ahora|por\s+favor)\b",
            "",
            cand,
        ).strip(" .")
        if cand and cand.lower() not in ("el", "la", "mi", "el clima", "el tiempo"):
            return cand
    return ciudad_default()


def quiere_manana(texto: str) -> bool:
    n = _strip(texto)
    return bool(re.search(r"\bmanana\b|\bmañana\b", n))


def consultar_frase(texto: str = "", ciudad: str | None = None) -> str:
    """Geocode + forecast → frase. Ciudad explícita o extraída del texto o default."""
    manana = quiere_manana(texto or "")
    nom = (ciudad or "").strip() or extraer_ciudad(texto or "")
    lugar = None
    if (not (ciudad or "").strip() and nom == ciudad_default() and not _valor("LEXA_CIUDAD")
            and _http_get_json is None):
        lugar = ubicacion_geoclue()
    if not nom and not lugar:
        return MSG_FALTA_CIUDAD
    lugar = lugar or geocode(nom)
    if not lugar:
        return f"No encontré la ciudad «{nom}»."
    data = forecast(lugar["latitude"], lugar["longitude"])
    return frase_clima(lugar, data, manana=manana)


def parece_pedido_clima(texto: str) -> bool:
    n = _strip(texto)
    if not n:
        return False
    return bool(re.search(
        r"\b(clima|temperatura|pronostico|pronóstico|llueve|llover|lluvia)\b"
        r"|\bque\s+tiempo\s+hace\b|\bcomo\s+esta\s+el\s+tiempo\b"
        r"|\bva\s+a\s+llover\b",
        n,
    ))
