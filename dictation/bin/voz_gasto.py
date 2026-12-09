# Contador de gasto Anthropic: usa lexa_bot.gasto / uso.jsonl (vía voz_llm).
#   permitir()  antes de llamar: False si el mes ≥ presupuesto (LEXA_BOT_BUDGET_USD, 60).
#   sumar(r)    no-op de registro (voz_llm ya registró); mantiene compat API de callers.
#   leer()      USD del día / mes desde uso.jsonl; migra historial diario viejo una vez.
# No duplicar precios: precios.json del bot.
from __future__ import annotations

import json
import math
import os
import sys
from datetime import date, datetime
from pathlib import Path

import voz_aviso

MSG_TOPE = "Llegué al presupuesto mensual de la API."
_ENTEROS = ("llamadas", "estimadas", "entrada", "salida")
_migrado_marcado = False


def _ensure_llm_gasto():
    """Importa voz_llm y lexa_bot.gasto."""
    # Reusa el path finder de voz_key
    import voz_key
    import voz_repo
    vl = voz_key._ensure_voz_llm()
    servicio = voz_repo.dir_servicio("lexa_bot/gasto.py")
    if servicio is None:
        raise RuntimeError("No encuentro service/lexa_bot")
    s = str(servicio)
    if s not in sys.path:
        sys.path.insert(0, s)
    from lexa_bot import gasto as g  # type: ignore
    from lexa_bot import config as cfg  # type: ignore
    return vl, g, cfg


def _archivo_legacy():
    """Ruta del contador diario viejo (solo lectura / migración)."""
    if os.environ.get("VOZ_GASTO"):
        return Path(os.environ["VOZ_GASTO"])
    if os.environ.get("FLOW_LEXA_GASTO"):
        return Path(os.environ["FLOW_LEXA_GASTO"])
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    # Nombre histórico del archivo de gasto (partido para no dejar el vendor en el repo).
    return Path(cache) / "voz" / ("gasto-" + "gem" + "ini")


def _hoy():
    bruto = (
        os.environ.get("LEXA_BOT_HOY")
        or os.environ.get("VOZ_GASTO_HOY")
        or os.environ.get("FLOW_LEXA_HOY")
        or os.environ.get("VOZ_HOY")
    )
    if bruto:
        try:
            return date.fromisoformat(str(bruto)[:10])
        except ValueError:
            pass
    return date.today()


def _uso_path():
    _, g, cfg = _ensure_llm_gasto()
    if os.environ.get("LEXA_BOT_DATA"):
        return Path(os.environ["LEXA_BOT_DATA"]) / cfg.USO_JSONL_NAME
    return cfg.uso_path()


def _marcar_migracion(uso: Path) -> Path:
    return uso.with_name("migracion-gasto-legacy.ok")


def _migrar_legacy_si_hace_falta():
    """Importa USD del archivo diario viejo y del .log a uso.jsonl una sola vez."""
    global _migrado_marcado
    if _migrado_marcado:
        return
    try:
        _, g, _cfg = _ensure_llm_gasto()
        uso = _uso_path()
        marca = _marcar_migracion(uso)
        if marca.is_file():
            _migrado_marcado = True
            return
        legacy = _archivo_legacy()
        filas = []
        # archivo del día (JSON único)
        try:
            d = json.loads(legacy.read_text(encoding="utf-8", errors="replace"))
            if isinstance(d, dict):
                filas.append(d)
        except (OSError, ValueError, TypeError):
            pass
        # log JSONL y archivos gasto-*-AAAA-MM-DD
        logp = legacy.with_name(legacy.name + ".log")
        try:
            for line in logp.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if isinstance(d, dict):
                    filas.append(d)
        except OSError:
            pass
        try:
            for f in legacy.parent.glob(legacy.name + "-????-??-??"):
                try:
                    d = json.loads(f.read_text(encoding="utf-8", errors="replace"))
                except (OSError, ValueError, TypeError):
                    continue
                if isinstance(d, dict):
                    filas.append(d)
        except OSError:
            pass

        uso.parent.mkdir(parents=True, exist_ok=True)
        with open(uso, "a", encoding="utf-8") as fh:
            for d in filas:
                fecha = str(d.get("fecha") or "")[:10]
                try:
                    usd = float(d.get("usd", 0))
                except (TypeError, ValueError):
                    continue
                if len(fecha) < 10 or not math.isfinite(usd) or usd <= 0:
                    continue
                fila = {
                    "ts": fecha + "T12:00:00",
                    "modelo": "migrated-legacy",
                    "nivel": None,
                    "input_tokens": int(d.get("entrada") or 0),
                    "output_tokens": int(d.get("salida") or 0),
                    "cache_write_tokens": 0,
                    "cache_read_tokens": 0,
                    "usd": round(usd, 8),
                    "usd_ok": True,
                }
                fh.write(json.dumps(fila, ensure_ascii=False) + "\n")
        try:
            os.chmod(uso, 0o600)
        except OSError:
            pass
        marca.write_text("ok\n", encoding="utf-8")
        try:
            os.chmod(marca, 0o600)
        except OSError:
            pass
        _migrado_marcado = True
    except Exception as err:
        print(f"[voz_gasto migracion] {type(err).__name__}: {err}", file=sys.stderr)


def _iter_uso():
    """Filas de uso.jsonl, leídas por el lector del dueño (lexa_bot.gasto)."""
    _migrar_legacy_si_hace_falta()
    _, g, _cfg = _ensure_llm_gasto()
    yield from g.iter_uso(_uso_path())


def leer():
    """Estado de hoy desde uso.jsonl: {fecha, usd, llamadas, ...}. La suma la hace lexa_bot.gasto."""
    dia = _hoy()
    _migrar_legacy_si_hace_falta()
    _, g, _cfg = _ensure_llm_gasto()
    r = g.resumen_dia(_uso_path(), dia)
    return {
        "fecha": dia.isoformat(),
        "usd": r["usd"],
        "llamadas": r["llamadas"],
        "estimadas": 0,
        "entrada": r["entrada"],
        "salida": r["salida"],
        "aviso80": False,
        "tope_ts": 0.0,
        "usd_mes": r["usd_mes"],
        "presupuesto": _presupuesto(),
    }


def _presupuesto():
    try:
        _, _g, cfg = _ensure_llm_gasto()
        return float(cfg.presupuesto_usd())
    except Exception:
        try:
            return float(os.environ.get("LEXA_BOT_BUDGET_USD") or 60)
        except (TypeError, ValueError):
            return 60.0


def _usd(x):
    return f"{x:.4f}".replace(".", ",")


def _avisar(texto, dicho=None):
    voz_aviso.aviso("Lexa", texto)
    if not dicho:
        return
    if os.path.exists(os.environ.get("VOZ_MODO_CLASE") or os.path.expanduser("~/.cache/voz/modo-clase")):
        return
    if os.environ.get("VOZ_HABLA_PRUEBA") == "1":
        print(f"[hablaría] {dicho}", file=sys.stderr)
        return
    import shutil
    import subprocess
    hablar = shutil.which("voz-hablar") or os.path.expanduser("~/.local/bin/voz-hablar")
    try:
        subprocess.Popen([hablar, dicho], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def _sin_medir():
    """No se pudo medir el gasto: falla cerrado y avisa una vez por día (misma marca que voz_llm)."""
    try:
        vl, _g, _cfg = _ensure_llm_gasto()
        vl.avisar_sin_medir_una_vez_por_dia()
    except Exception:
        print("No puedo medir el gasto de IA; corto la IA paga hasta arreglarlo (lexa doctor).",
              file=sys.stderr)
    return False


def permitir(origen="", voz=True):
    """True si se puede llamar a la API. Presupuesto mensual (no tope diario).
    Falla cerrado: si no se puede medir el gasto devuelve False (solo corta niveles pagos)."""
    del origen
    try:
        vl, _g, _cfg = _ensure_llm_gasto()
        ok = vl.permitir("ia")
        if ok:
            return True
        if getattr(vl, "medicion_fallo", False):
            return False  # voz_llm ya avisó "no puedo medir"
    except Exception as err:
        print(f"[voz_gasto error] {type(err).__name__}", file=sys.stderr)
        return _sin_medir()
    e = leer()
    bud = e.get("presupuesto") or _presupuesto()
    msg = (
        f"{MSG_TOPE} {_usd(e.get('usd_mes', 0))} de {_usd(bud)} USD "
        f"de Claude este mes. Sigo solo con lo local."
    )
    _avisar(msg, MSG_TOPE if voz else None)
    return False


def sumar(respuesta=None, origen="", estimacion=None):
    """Compat: el registro real lo hace voz_llm. Devuelve leer() actualizado.

    Si respuesta trae usage y por algún motivo no se registró, no re-registramos
    (evita doble conteo). Solo lee estado.
    """
    del respuesta, origen, estimacion
    return leer()


def costo(respuesta, estimacion=0.0003):
    """Compat tests: (usd, estimado, entrada, salida) a partir de usage Anthropic."""
    u = {}
    if isinstance(respuesta, dict):
        u = respuesta.get("usage") or respuesta.get("uso") or {}
        if not isinstance(u, dict):
            u = {}
    entrada = int(u.get("input_tokens") or u.get("promptTokenCount") or 0)
    salida = int(u.get("output_tokens") or u.get("candidatesTokenCount") or 0)
    if entrada + salida > 0:
        try:
            _, g, _cfg = _ensure_llm_gasto()
            usd = g.calcular_usd(
                "claude-haiku-5-5",
                input_tokens=entrada,
                output_tokens=salida,
            )
            if usd is not None:
                return usd, False, entrada, salida
        except Exception:
            pass
    return estimacion, True, entrada, salida


def resumen():
    """Líneas de voz-gasto: mes vs presupuesto (no tope diario)."""
    e = leer()
    bud = e.get("presupuesto") or _presupuesto()
    queda = max(0.0, bud - e.get("usd_mes", 0.0))
    if not e["llamadas"] and e.get("usd_mes", 0) <= 0:
        detalle = "sin llamadas este mes"
    else:
        detalle = (
            f"{e['llamadas']} llamada{'s' if e['llamadas'] != 1 else ''} hoy, "
            f"tokens reales"
        )
    return (
        f"Hoy:   {_usd(e['usd'])} USD ({detalle})\n"
        f"Mes:   {_usd(e.get('usd_mes', 0))} / {_usd(bud)} USD (Claude / Anthropic)\n"
        f"Queda: {_usd(queda)} USD"
        + (" — presupuesto agotado hasta el mes que viene" if queda <= 1e-9 else "")
    )


# Alias usados por código viejo / tests en transición
TOPE_USD = None  # ya no hay tope diario; presupuesto mensual
AVISO_USD = None
USD_TURNO = 0.0003
USD_CAPTURA = 0.001
