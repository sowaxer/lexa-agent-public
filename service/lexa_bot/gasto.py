"""Registro de tokens/USD del bot + presupuesto mensual.

Escribe JSONL en ~/.local/share/lexa-bot/uso.jsonl.
Precios desde precios.json (editable).
"""
from __future__ import annotations

import calendar
import json
import math
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import config

# Umbrales de aviso (fracción del presupuesto)
UMBRAL_50 = config.AVISO_50
UMBRAL_80 = config.AVISO_80

# uso.jsonl rota solo (a uso.jsonl.1, filas de meses anteriores) al pasar este tamaño.
USO_MAX_BYTES = int(float(os.environ.get("LEXA_BOT_USO_MAX_MB") or 5) * 1024 * 1024)


def _hoy() -> date:
    env = os.environ.get("LEXA_BOT_HOY") or os.environ.get("FLOW_LEXA_HOY")
    if env:
        try:
            return date.fromisoformat(env[:10])
        except ValueError:
            pass
    return date.today()


def _mes_clave(dia: date | None = None) -> str:
    d = dia or _hoy()
    return f"{d.year:04d}-{d.month:02d}"


def cargar_precios(path: Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else config.PRECIOS_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"modelos": {}}
    if not isinstance(data, dict):
        return {"modelos": {}}
    modelos = data.get("modelos")
    if not isinstance(modelos, dict):
        data["modelos"] = {}
    return data


def precio_modelo(modelo: str, precios: dict | None = None) -> dict[str, float]:
    precios = precios if precios is not None else cargar_precios()
    m = (precios.get("modelos") or {}).get(modelo) or {}
    def _f(k, default=None):
        try:
            v = m.get(k, default)
            if v is None:
                return None
            return float(v)
        except (TypeError, ValueError):
            return None
    return {
        "input_per_mtok": _f("input_per_mtok"),
        "output_per_mtok": _f("output_per_mtok"),
        "cache_write_5m_per_mtok": _f("cache_write_5m_per_mtok"),
        "cache_read_per_mtok": _f("cache_read_per_mtok"),
    }


def modelo_mas_caro(precios: dict | None = None) -> dict[str, float] | None:
    """Precio del modelo más caro (input+output) de precios.json; None si no hay ninguno válido."""
    precios = precios if precios is not None else cargar_precios()
    mejor = None
    mejor_k = -1.0
    for nombre in (precios.get("modelos") or {}):
        p = precio_modelo(nombre, precios)
        if p["input_per_mtok"] is None or p["output_per_mtok"] is None:
            continue
        k = p["input_per_mtok"] + p["output_per_mtok"]
        if k > mejor_k:
            mejor, mejor_k = p, k
    return mejor


def precio_web_search(precios: dict | None = None) -> float:
    """USD por cada búsqueda web (server tool). Default 0.01 (= 10 USD / 1000)."""
    precios = precios if precios is not None else cargar_precios()
    try:
        if precios.get("web_search_usd_cada") is not None:
            return float(precios["web_search_usd_cada"])
    except (TypeError, ValueError):
        pass
    try:
        if precios.get("web_search_usd_per_1000") is not None:
            return float(precios["web_search_usd_per_1000"]) / 1000.0
    except (TypeError, ValueError):
        pass
    return 0.01


def calcular_usd(
    modelo: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    web_search_requests: int = 0,
    precios: dict | None = None,
    estimar_si_falta: bool = False,
) -> float | None:
    """USD estimado (tokens + búsquedas web). None si faltan precios de modelo.

    estimar_si_falta=True: con modelo sin precio usa el del modelo más caro de precios.json
    (así el gasto cuenta contra el tope en vez de sumar 0). None solo si no hay ningún precio.
    """
    p = precio_modelo(modelo, precios)
    if p["input_per_mtok"] is None or p["output_per_mtok"] is None:
        p = modelo_mas_caro(precios) if estimar_si_falta else None
        if p is None:
            return None
    usd = 0.0
    usd += (max(0, int(input_tokens)) / 1_000_000.0) * float(p["input_per_mtok"])
    usd += (max(0, int(output_tokens)) / 1_000_000.0) * float(p["output_per_mtok"])
    cw = p["cache_write_5m_per_mtok"]
    cr = p["cache_read_per_mtok"]
    if cw is not None:
        usd += (max(0, int(cache_write_tokens)) / 1_000_000.0) * float(cw)
    elif cache_write_tokens:
        # Sin precio de cache write: tratar como input
        usd += (max(0, int(cache_write_tokens)) / 1_000_000.0) * float(p["input_per_mtok"])
    if cr is not None:
        usd += (max(0, int(cache_read_tokens)) / 1_000_000.0) * float(cr)
    elif cache_read_tokens:
        usd += (max(0, int(cache_read_tokens)) / 1_000_000.0) * float(p["input_per_mtok"]) * 0.1
    n_web = max(0, int(web_search_requests or 0))
    if n_web:
        usd += n_web * precio_web_search(precios)
    return round(usd, 8)


def _leer_estado(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _escribir_estado(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def registrar(
    modelo: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    web_search_requests: int = 0,
    nivel: int | None = None,
    uso_path: Path | None = None,
    precios_path: Path | None = None,
    ahora: datetime | None = None,
    gratis: bool = False,
) -> dict:
    """Append una línea al JSONL. Devuelve el registro (con usd)."""
    precios = cargar_precios(precios_path)
    n_web = max(0, int(web_search_requests or 0))
    usd = calcular_usd(
        modelo,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_write_tokens=cache_write_tokens,
        cache_read_tokens=cache_read_tokens,
        web_search_requests=n_web,
        precios=precios,
        estimar_si_falta=not gratis,
    )
    pm = precio_modelo(modelo, precios)
    estimado = not gratis and (pm["input_per_mtok"] is None or pm["output_per_mtok"] is None)
    ts = (ahora or datetime.now().astimezone()).isoformat()
    fila = {
        "ts": ts,
        "modelo": modelo,
        "nivel": nivel,
        "input_tokens": int(input_tokens or 0),
        "output_tokens": int(output_tokens or 0),
        "cache_write_tokens": int(cache_write_tokens or 0),
        "cache_read_tokens": int(cache_read_tokens or 0),
        "web_search_requests": n_web,
        "usd": usd if usd is not None else 0.0,
        "usd_ok": usd is not None and not estimado,
    }
    if estimado:
        fila["precio_estimado"] = True  # modelo sin precio: se cobró al más caro para no burlar el tope
    path = Path(uso_path) if uso_path else config.uso_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    rotar_uso(path, ts[:7])
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return fila


def rotar_uso(path: Path, mes: str, max_bytes: int | None = None) -> bool:
    """Si uso.jsonl pasa de max_bytes, manda las filas de meses ANTERIORES a `mes` a uso.jsonl.1
    (un solo archivo, se pisa) y deja el mes en curso: gasto_mes() no pierde nada. True si rotó."""
    tope = USO_MAX_BYTES if max_bytes is None else max_bytes
    try:
        if tope <= 0 or path.stat().st_size <= tope:
            return False
        lineas = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    except OSError:
        return False
    viejas, quedan = [], []
    for ln in lineas:
        ts = ""
        try:
            d = json.loads(ln)
            ts = str(d.get("ts") or "") if isinstance(d, dict) else ""
        except ValueError:
            pass
        # Fila sin ts legible: se queda (no se tira un gasto que no sé fechar).
        (viejas if len(ts) >= 7 and ts[:7] < mes else quedan).append(ln if ln.endswith("\n") else ln + "\n")
    if not viejas:
        return False
    try:
        p1 = path.with_name(path.name + ".1")
        t1 = p1.with_name(p1.name + ".tmp")
        t1.write_text("".join(viejas), encoding="utf-8")
        os.chmod(t1, 0o600)
        os.replace(t1, p1)
        t0 = path.with_name(path.name + ".tmp")
        t0.write_text("".join(quedan), encoding="utf-8")
        os.chmod(t0, 0o600)
        os.replace(t0, path)
    except OSError:
        return False
    return True


def _iter_uso(uso_path: Path | None = None):
    path = Path(uso_path) if uso_path else config.uso_path()
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict):
                    yield d
    except OSError:
        return


def gasto_mes(uso_path: Path | None = None, dia: date | None = None) -> float:
    """Suma USD del mes calendario de `dia`."""
    mes = _mes_clave(dia)
    total = 0.0
    for d in _iter_uso(uso_path):
        ts = str(d.get("ts") or "")
        if len(ts) < 7 or ts[:7] != mes:
            continue
        try:
            u = float(d.get("usd") or 0)
            if math.isfinite(u) and u >= 0:
                total += u
        except (TypeError, ValueError):
            pass
    return round(total, 8)


def iter_uso(uso_path: Path | None = None):
    """Lector público de uso.jsonl: lo usan voz_gasto (dictation) y la app, no lo reimplementan."""
    return _iter_uso(uso_path)


def resumen_dia(uso_path: Path | None = None, dia: date | None = None) -> dict:
    """Suma única de uso.jsonl: USD del día y del mes de `dia`, llamadas y tokens del día."""
    d = dia or _hoy()
    iso, mes = d.isoformat(), _mes_clave(d)
    r = {"usd": 0.0, "usd_mes": 0.0, "llamadas": 0, "entrada": 0, "salida": 0}
    for fila in _iter_uso(uso_path):
        ts = str(fila.get("ts") or "")
        if len(ts) < 10:
            continue
        try:
            usd = float(fila.get("usd") or 0)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(usd) or usd < 0:
            continue
        if ts[:7] == mes:
            r["usd_mes"] = round(r["usd_mes"] + usd, 8)
        if ts[:10] == iso:
            r["usd"] = round(r["usd"] + usd, 8)
            r["llamadas"] += 1
            r["entrada"] += int(fila.get("input_tokens") or 0)
            r["salida"] += int(fila.get("output_tokens") or 0)
    return r


def fraccion_presupuesto(
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    dia: date | None = None,
) -> float:
    bud = float(presupuesto if presupuesto is not None else config.presupuesto_usd())
    if bud <= 0:
        return 1.0
    return gasto_mes(uso_path=uso_path, dia=dia) / bud


def llm_permitido(
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    dia: date | None = None,
) -> bool:
    """False si el mes ya gastó ≥ 100 % del presupuesto (niveles 1-2 cortados)."""
    return fraccion_presupuesto(presupuesto, uso_path, dia) < 1.0


def proyeccion_fin_mes(
    uso_path: Path | None = None,
    dia: date | None = None,
) -> float:
    """Proyecta el gasto a fin de mes con el ritmo actual."""
    d = dia or _hoy()
    gastado = gasto_mes(uso_path=uso_path, dia=d)
    dias_mes = calendar.monthrange(d.year, d.month)[1]
    dia_n = max(1, d.day)
    return round(gastado * (dias_mes / dia_n), 8)


def _estado_path(base: Path | None = None) -> Path:
    if base is not None:
        # Si nos pasan el data dir o el path completo del estado
        p = Path(base)
        if p.name == config.GASTO_ESTADO_NAME:
            return p
        return p / config.GASTO_ESTADO_NAME
    return config.gasto_estado_path()


def evaluar_avisos(
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    estado_path: Path | None = None,
    dia: date | None = None,
) -> list[str]:
    """Devuelve mensajes nuevos a mandar (50 %, 80 %, ritmo, 100 %).

    No repite avisos del mismo mes (estado en JSON).
    """
    d = dia or _hoy()
    mes = _mes_clave(d)
    bud = float(presupuesto if presupuesto is not None else config.presupuesto_usd())
    gastado = gasto_mes(uso_path=uso_path, dia=d)
    frac = (gastado / bud) if bud > 0 else 1.0
    path = Path(estado_path) if estado_path else _estado_path()
    st = _leer_estado(path)
    if st.get("mes") != mes:
        st = {"mes": mes, "avisos": []}
    hechos = set(st.get("avisos") or [])
    nuevos: list[str] = []

    def marcar(clave: str, texto: str) -> None:
        if clave not in hechos:
            nuevos.append(texto)
            hechos.add(clave)

    if frac >= UMBRAL_50 and frac < 1.0:
        marcar(
            "aviso_50",
            f"Aviso: llevás {frac * 100:.0f} % del presupuesto API "
            f"({gastado:.2f}/{bud:.2f} USD).",
        )
    if frac >= UMBRAL_80 and frac < 1.0:
        marcar(
            "aviso_80",
            f"Aviso: llevás {frac * 100:.0f} % del presupuesto API "
            f"({gastado:.2f}/{bud:.2f} USD).",
        )
    if frac >= 1.0:
        marcar(
            "corte_100",
            f"Presupuesto API agotado ({gastado:.2f}/{bud:.2f} USD). "
            "Niveles 1-2 cortados hasta el mes que viene; nivel 0 sigue.",
        )

    proy = proyeccion_fin_mes(uso_path=uso_path, dia=d)
    if proy > bud and gastado > 0 and frac < 1.0:
        marcar(
            "ritmo",
            f"Aviso de ritmo: a este paso proyectás ~{proy:.2f} USD a fin de mes "
            f"(presupuesto {bud:.2f} USD).",
        )

    st["avisos"] = sorted(hechos)
    st["mes"] = mes
    st["gastado"] = gastado
    st["presupuesto"] = bud
    _escribir_estado(path, st)
    return nuevos
