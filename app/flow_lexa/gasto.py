"""Gasto Claude/Anthropic (uso.jsonl, solo lectura) + Groq estimado de dictado."""
import calendar
import json
import math
import os
from datetime import date, timedelta
from pathlib import Path

from flow_lexa.paths import (
    busquedas_uso_path,
    gasto_legacy_path,
    gasto_log,
    gasto_path,
    hoy,
    hypr_estadisticas_path,
    lexa_bot_uso_path,
    voz_config,
)
from flow_lexa.store import conectar
from flow_lexa import textos as tx

GROQ_USD_HORA = 0.04
GROQ_TOPE_USD = 2.0
USD_BUSQUEDA = 0.014
PPM_HABLA = 150
AVISO_FRAC = 0.80


def presupuesto_mes():
    try:
        return float(os.environ.get("LEXA_BOT_BUDGET_USD") or 60)
    except (TypeError, ValueError):
        return 60.0


def _iso_dia(dia):
    if dia is None:
        return hoy().isoformat()
    if hasattr(dia, "isoformat"):
        return dia.isoformat()
    return str(dia)[:10]


def _fecha_registro(d):
    ts = str((d or {}).get("ts") or "")
    if len(ts) >= 10:
        return ts[:10]
    return str((d or {}).get("fecha") or "")[:10]


def _es_jsonl(path):
    p = Path(path)
    return p.suffix == ".jsonl" or p.name == "uso.jsonl"


def _leer_json_archivo(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError, TypeError):
        return None
    return d if isinstance(d, dict) else None


def _lineas_jsonl(path):
    """Filas de un .jsonl. Las lee el lector del dueño (lexa_bot.gasto.iter_uso) si está."""
    try:
        from flow_lexa.presupuesto import _lexa_bot
        _cfg, g = _lexa_bot()
        lector = g.iter_uso
    except ImportError:
        lector = None
    if lector is not None:
        yield from lector(Path(path))
        return
    try:
        texto = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for line in texto.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(d, dict):
            yield d


def _fuentes_gasto(path=None, log_path=None):
    """Rutas a leer: uso.jsonl primero, legacy y log si existen."""
    vistos = set()
    out = []
    prim = Path(path) if path else gasto_path()
    for p in (lexa_bot_uso_path(), prim):
        rp = p.resolve()
        if rp in vistos:
            continue
        vistos.add(rp)
        out.append(p)
    leg = gasto_legacy_path()
    if leg.resolve() not in vistos:
        vistos.add(leg.resolve())
        out.append(leg)
    logp = Path(log_path) if log_path else gasto_log()
    if logp.resolve() not in vistos:
        out.append(logp)
    return out, leg


def _registros_gasto(path=None, log_path=None):
    """Todos los registros de gasto (uso.jsonl + legacy + log + archivos diarios)."""
    fuentes, leg = _fuentes_gasto(path=path, log_path=log_path)
    vistos_arch = set()
    for src in fuentes:
        src = Path(src)
        if not src.is_file():
            continue
        if _es_jsonl(src) or src == lexa_bot_uso_path():
            yield from _lineas_jsonl(src)
            continue
        if src == leg or src == gasto_legacy_path():
            d = _leer_json_archivo(src)
            if d:
                yield d
            try:
                for f in leg.parent.glob(leg.name + "-????-??-??"):
                    fk = str(f.resolve())
                    if fk in vistos_arch:
                        continue
                    vistos_arch.add(fk)
                    dd = _leer_json_archivo(f)
                    if dd:
                        yield dd
            except OSError:
                pass
            continue
        # log JSONL legacy o archivo diario suelto
        if src.suffix == ".log" or "log" in src.name:
            yield from _lineas_jsonl(src)
            continue
        d = _leer_json_archivo(src)
        if d:
            yield d


def leer_gasto(path=None, dia=None):
    """Estado de hoy desde uso.jsonl (+ legacy). Otro día o sin datos → 0."""
    dia = _iso_dia(dia)
    e = {"fecha": dia, "usd": 0.0, "llamadas": 0}
    usd = 0.0
    llamadas = 0
    for d in _registros_gasto(path=path):
        fecha = _fecha_registro(d)
        if fecha != dia:
            continue
        u = _usd_de(d)
        if u is None:
            continue
        usd += u
        try:
            n = int(d.get("llamadas") or 0)
        except (TypeError, ValueError):
            n = 0
        llamadas += n if n > 0 else 1
    e["usd"] = round(usd, 6)
    e["llamadas"] = llamadas
    return e


def _usd_de(d):
    try:
        usd = float(d.get("usd", 0))
        if math.isfinite(usd) and usd >= 0:
            return usd
    except (TypeError, ValueError, AttributeError):
        pass
    return None


def leer_gasto_mes(path=None, log_path=None, dia=None):
    """Hoy + mes. Combina uso.jsonl y legacy."""
    dia = _iso_dia(dia)
    mes = dia[:7]
    hoy_e = leer_gasto(path, dia)
    dias = {}
    origen = "solo_hoy"
    presu = presupuesto_mes()

    n_ok = 0
    for d in _registros_gasto(path=path, log_path=log_path):
        fecha = _fecha_registro(d)
        if len(fecha) < 7 or not fecha.startswith(mes):
            continue
        usd = _usd_de(d)
        if usd is None:
            continue
        dias[fecha] = round(dias.get(fecha, 0.0) + usd, 6)
        n_ok += 1
    if n_ok:
        origen = "log_diario"

    dias[dia] = hoy_e["usd"]
    usd_mes = round(sum(dias.values()), 6)
    solo = origen == "solo_hoy"
    return {
        "fecha": dia,
        "mes": mes,
        "usd": hoy_e["usd"],
        "llamadas": hoy_e["llamadas"],
        "usd_mes": hoy_e["usd"] if solo else usd_mes,
        "dias": len(dias),
        "tope_mes": presu,
        "origen_mes": origen,
        "nota_mes": (
            tx.GASTO_SOLO_HOY
            if solo else ""
        ),
    }


def snapshot_diario(path=None, db_path=None, dia=None):
    """Guarda el gasto de hoy en SQLite propio (al abrir la app)."""
    e = leer_gasto(path=path, dia=dia)
    fecha = e["fecha"]
    usd = float(e["usd"] or 0)
    with conectar(db_path) as conn:
        conn.execute(
            "INSERT INTO gasto_snapshot (fecha, usd) VALUES (?, ?) "
            "ON CONFLICT(fecha) DO UPDATE SET usd = excluded.usd",
            (fecha, usd),
        )
        conn.commit()
    return {"fecha": fecha, "usd": usd}


def _snapshots(db_path=None, mes=None):
    out = {}
    try:
        with conectar(db_path) as conn:
            if mes:
                rows = conn.execute(
                    "SELECT fecha, usd FROM gasto_snapshot WHERE fecha LIKE ?",
                    (str(mes) + "%",),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT fecha, usd FROM gasto_snapshot"
                ).fetchall()
    except Exception:
        return out
    for r in rows:
        fecha = str(r["fecha"] or "")[:10]
        usd = _usd_de({"usd": r["usd"]})
        if fecha and usd is not None:
            out[fecha] = usd
    return out


def serie_dias(n=14, path=None, log_path=None, db_path=None, dia=None):
    """[[iso, usd], ...] últimos n días. Combina uso, legacy y snapshots."""
    dia = _iso_dia(dia)
    try:
        d0 = date.fromisoformat(dia)
    except ValueError:
        d0 = hoy()
        dia = d0.isoformat()
    fechas = [(d0 - timedelta(days=i)).isoformat() for i in range(int(n) - 1, -1, -1)]
    dias = {}
    origen = "vacio"

    snaps = _snapshots(db_path=db_path)
    if snaps:
        origen = "snapshot"
        for f in fechas:
            if f in snaps:
                dias[f] = snaps[f]

    n_ok = 0
    log_dias = {}
    for d in _registros_gasto(path=path, log_path=log_path):
        fecha = _fecha_registro(d)
        if fecha not in fechas:
            continue
        usd = _usd_de(d)
        if usd is None:
            continue
        log_dias[fecha] = round(log_dias.get(fecha, 0.0) + usd, 6)
        n_ok += 1
    dias.update(log_dias)  # el log pisa al snapshot del mismo día (no se suman)
    if n_ok:
        origen = "log_diario"

    hoy_e = leer_gasto(path, d0)
    dias[dia] = hoy_e["usd"]
    serie = [[f, float(dias.get(f, 0.0))] for f in fechas]
    n_con = sum(1 for _f, u in serie if u > 0)
    if origen == "vacio" or (origen == "snapshot" and n_con <= 1):
        nota = (
            tx.GASTO_SIN_HIST
        )
        origen_out = "solo_hoy"
    elif origen == "snapshot" and n_con > 1:
        nota = tx.GASTO_DIAS_ABIERTA
        origen_out = "snapshot"
    else:
        nota = ""
        origen_out = origen
    return {
        "serie": serie,
        "origen": origen_out,
        "nota": nota,
        "n_con_gasto": n_con,
        "usd": hoy_e["usd"],
        "tope_mes": presupuesto_mes(),
    }


def leer_idioma(path=None):
    """DICTADO_IDIOMA de config.txt: auto | es | en."""
    cfg = {}
    try:
        with open(path or voz_config(), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    except OSError:
        pass
    v = (cfg.get("DICTADO_IDIOMA") or "auto").strip().lower()
    return v if v in ("auto", "es", "en") else "auto"


ATAJOS = (
    ("Copilot (tocar)", tx.AT_COPILOT_TOCAR),
    ("Copilot (mantener)", tx.AT_COPILOT_MANTENER),
    ("F12", tx.AT_LEXA_ORDEN),
    ("Super+Shift+H", tx.AT_HISTORIAL),
    ("Super+Shift+C", tx.AT_COMANDO),
    ("Ctrl+N", tx.ACCION_CAPTURA),
    ("Ctrl+K", tx.AT_BUSCAR),
)


def groq_usd_hora(path=None):
    env = os.environ.get("FLOW_LEXA_GROQ_USD_HORA")
    bruto = env
    if bruto is None or str(bruto).strip() == "":
        try:
            from flow_lexa import ajustes
            bruto = ajustes.leer("groq_usd_hora", path=path)
        except Exception:
            bruto = None
    try:
        n = float(str(bruto if bruto not in (None, "") else GROQ_USD_HORA).replace(",", "."))
    except (TypeError, ValueError):
        n = GROQ_USD_HORA
    if n < 0:
        n = GROQ_USD_HORA
    return n


def groq_tope_usd(path=None):
    env = os.environ.get("FLOW_LEXA_GROQ_TOPE")
    bruto = env
    if bruto is None or str(bruto).strip() == "":
        try:
            from flow_lexa import ajustes
            bruto = ajustes.leer("groq_tope_usd", path=path)
        except Exception:
            bruto = None
    try:
        n = float(str(bruto if bruto not in (None, "") else GROQ_TOPE_USD).replace(",", "."))
    except (TypeError, ValueError):
        n = GROQ_TOPE_USD
    if n < 0:
        n = GROQ_TOPE_USD
    return n


def _float_campo(d, *claves):
    for k in claves:
        if k not in (d or {}):
            continue
        try:
            n = float(d.get(k))
            if math.isfinite(n) and n >= 0:
                return n
        except (TypeError, ValueError):
            continue
    return None


def segundos_dictado(entrada):
    """Duración en segundos. Si no hay, palabras/150 ppm."""
    e = entrada or {}
    seg = _float_campo(
        e, "segundos", "duracion", "duration", "duration_s", "secs", "audio_s",
    )
    if seg is not None:
        return seg
    ms = _float_campo(e, "ms", "duracion_ms", "duration_ms", "audio_ms")
    if ms is not None:
        return ms / 1000.0
    try:
        pal = int(e.get("palabras") or 0)
    except (TypeError, ValueError):
        pal = 0
    if pal < 0:
        pal = 0
    return (pal / float(PPM_HABLA)) * 60.0


def _leer_estadisticas_groq(path=None):
    from flow_lexa import estadisticas
    ruta = Path(path) if path else hypr_estadisticas_path()
    try:
        if ruta.exists():
            return estadisticas.leer_dictados(path=ruta)
    except OSError:
        pass
    try:
        return estadisticas.leer_dictados()
    except Exception:
        return []


def groq_por_dia(path=None, usd_hora=None, dia=None):
    """{iso: usd} estimado. ESTIMACIÓN a verificar en la consola de Groq."""
    usd_hora = groq_usd_hora() if usd_hora is None else float(usd_hora)
    dias = {}
    for e in _leer_estadisticas_groq(path=path):
        if (e.get("fuente") or "") == "edicion":
            continue
        fecha = str(e.get("dia") or e.get("fecha") or "")[:10]
        if len(fecha) < 10:
            continue
        horas = segundos_dictado(e) / 3600.0
        dias[fecha] = dias.get(fecha, 0.0) + horas * usd_hora
    return {k: round(v, 6) for k, v in dias.items()}


def _tipo_claude(d):
    o = str((d or {}).get("origen") or (d or {}).get("source") or "").strip().lower()
    if o in ("buscar", "busqueda", "búsqueda", "captura", "capturas", "grounding", "vision"):
        return "vision"
    mod = str((d or {}).get("modelo") or "").lower()
    if "sonnet" in mod or "vision" in mod or "opus" in mod:
        return "vision"
    return "texto"


def claude_por_dia(path=None, log_path=None, db_path=None, dia=None, n=31):
    """{iso: {texto, vision}} desde uso.jsonl + legacy."""
    dia = _iso_dia(dia)
    try:
        d0 = date.fromisoformat(dia)
    except ValueError:
        d0 = hoy()
        dia = d0.isoformat()
    fechas = {(d0 - timedelta(days=i)).isoformat() for i in range(max(1, int(n)))}
    out = {f: {"texto": 0.0, "vision": 0.0} for f in fechas}

    for d in _registros_gasto(path=path, log_path=log_path):
        fecha = _fecha_registro(d)
        if fecha not in out:
            continue
        usd = _usd_de(d)
        if usd is None:
            continue
        kind = _tipo_claude(d)
        out[fecha][kind] = round(out[fecha][kind] + usd, 6)

    hoy_e = leer_gasto(path, d0)
    if dia in out:
        if out[dia]["texto"] == 0 and out[dia]["vision"] == 0:
            out[dia]["texto"] = hoy_e["usd"]
        elif out[dia]["vision"] > 0:
            resto = max(0.0, hoy_e["usd"] - out[dia]["vision"])
            out[dia]["texto"] = resto
        else:
            out[dia]["texto"] = hoy_e["usd"]
    return out


def _busquedas_por_dia(uso_path=None, dia=None, n=31):
    dia = _iso_dia(dia)
    try:
        d0 = date.fromisoformat(dia)
    except ValueError:
        d0 = hoy()
        dia = d0.isoformat()
    fechas = {(d0 - timedelta(days=i)).isoformat() for i in range(max(1, int(n)))}
    out = {f: 0 for f in fechas}
    ruta = Path(uso_path) if uso_path else busquedas_uso_path()
    try:
        lineas = ruta.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lineas:
        line = line.strip()
        if not line:
            continue
        fecha = ""
        cnt = 1
        if line[:1] in "{[":
            try:
                d = json.loads(line)
            except (ValueError, TypeError):
                d = None
            if isinstance(d, dict):
                fecha = str(d.get("fecha") or d.get("dia") or "")[:10]
                try:
                    cnt = int(d.get("n") or d.get("count") or 1)
                except (TypeError, ValueError):
                    cnt = 1
        else:
            ped = line.replace("\t", " ").split()
            if ped and len(ped[0]) >= 10 and ped[0][4] == "-":
                fecha = ped[0][:10]
                if len(ped) > 1:
                    try:
                        cnt = int(ped[1])
                    except ValueError:
                        cnt = 1
        if fecha in out:
            out[fecha] += max(0, cnt)
    return out


def _sumar_rango(mapa, fechas, clave=None):
    t = 0.0
    for f in fechas:
        v = mapa.get(f)
        if v is None:
            continue
        if clave and isinstance(v, dict):
            t += float(v.get(clave) or 0)
        else:
            try:
                t += float(v)
            except (TypeError, ValueError):
                pass
    return round(t, 6)


def unificado(dia=None, path=None, log_path=None, est_path=None):
    """Hoy, mes y 30 días por servicio. Total vs presupuesto mensual (Claude + Groq).

    Claude: real (uso.jsonl). Groq: ESTIMACIÓN (horas × USD/h).
    """
    dia = _iso_dia(dia)
    try:
        d0 = date.fromisoformat(dia)
    except ValueError:
        d0 = hoy()
        dia = d0.isoformat()
    mes = dia[:7]
    n_mes = calendar.monthrange(d0.year, d0.month)[1]
    fechas_mes = [
        date(d0.year, d0.month, i).isoformat() for i in range(1, d0.day + 1)
    ]
    fechas_30 = [(d0 - timedelta(days=i)).isoformat() for i in range(29, -1, -1)]

    claude = claude_por_dia(path=path, log_path=log_path, dia=d0, n=40)
    groq = groq_por_dia(path=est_path, dia=d0)
    busq = _busquedas_por_dia(dia=d0, n=40)
    presu = presupuesto_mes()

    def _pack(fechas):
        texto = _sumar_rango(claude, fechas, "texto")
        bus = _sumar_rango(claude, fechas, "vision")
        n_b = sum(int(busq.get(f, 0) or 0) for f in fechas)
        if bus <= 0 and n_b:
            bus = round(n_b * USD_BUSQUEDA, 6)
            if texto >= bus:
                texto = round(texto - bus, 6)
        gq = _sumar_rango(groq, fechas)
        total = round(texto + bus + gq, 6)
        return {
            "claude_texto": texto,
            "claude_vision": bus,
            "groq": gq,
            "total": total,
            "n_busquedas": n_b,
        }

    hoy_p = _pack([dia])
    mes_p = _pack(fechas_mes)
    d30_p = _pack(fechas_30)
    total_mes = mes_p["total"]
    frac = (total_mes / presu) if presu else 0.0
    promedio = total_mes / max(1, d0.day)
    proyeccion = round(promedio * n_mes, 6)
    tope_g = groq_tope_usd()
    avisos = []
    if frac >= 1.0:
        avisos.append(tx.PRESU_LLEGASTE.format(presu=f"{presu:g}"))
    elif frac >= AVISO_FRAC:
        avisos.append(tx.PRESU_80.format(presu=f"{presu:g}"))
    if mes_p["groq"] >= tope_g - 1e-12:
        avisos.append(
            tx.GROQ_TOPE_AVISO.format(gasto=f"{mes_p['groq']:.2f}", tope=f"{tope_g:.2f}")
        )
    return {
        "fecha": dia,
        "mes": mes,
        "hoy": hoy_p,
        "mes_p": mes_p,
        "d30": d30_p,
        "presupuesto": presu,
        "fraccion": frac,
        "proyeccion": proyeccion,
        "dias_mes": n_mes,
        "groq_usd_hora": groq_usd_hora(),
        "groq_tope": tope_g,
        "avisos": avisos,
        "nota_groq": (
            tx.GROQ_ES_ESTIM
        ),
    }
