"""Números del dashboard. Misma fórmula que voz-estadisticas (40 ppm tipeo / 150 hablando)."""
import collections
import datetime
import json
from pathlib import Path

from flow_lexa import historial as hist
from flow_lexa.paths import estadisticas_path, hoy as fecha_hoy

ESCRIBIR_PPM = 40
HABLAR_PPM = 150


def _de_historial(path_hist=None):
    out = []
    for e in reversed(hist.leer(path_hist, n=hist.MAX_HISTORIAL)):
        out.append({
            "dia": str(e.get("fecha", ""))[:10],
            "app": e.get("app", ""),
            "palabras": len(str(e.get("texto", "")).split()),
            "fuente": "historial",
        })
    return out


def leer_dictados(path=None, path_hist=None):
    """Una entrada por dictado. Si no hay estadisticas.jsonl, usa el historial."""
    ruta = Path(path or estadisticas_path())
    if not ruta.exists():
        return _de_historial(path_hist)
    out = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                try:
                    e = json.loads(linea)
                except (ValueError, TypeError):
                    continue
                if not isinstance(e, dict):
                    continue
                try:
                    e["palabras"] = int(e.get("palabras") or 0)
                except (TypeError, ValueError):
                    continue
                e["dia"] = str(e.get("fecha", ""))[:10]
                out.append(e)
    except OSError:
        return _de_historial(path_hist)
    return out


def racha(dias, hoy):
    """Días seguidos con al menos un dictado, hasta hoy (o ayer si hoy todavía no)."""
    dias = set(dias)
    d = hoy if hoy.isoformat() in dias else hoy - datetime.timedelta(days=1)
    n = 0
    while d.isoformat() in dias:
        n += 1
        d -= datetime.timedelta(days=1)
    return n


def calcular(dictados=None, hoy=None, path=None, path_hist=None):
    hoy = hoy or fecha_hoy()
    dictados = leer_dictados(path, path_hist) if dictados is None else dictados
    dictados = [e for e in dictados if e.get("fuente") != "edicion"]
    semana = (hoy - datetime.timedelta(days=6)).isoformat()
    total = sum(int(e.get("palabras") or 0) for e in dictados)
    apps = collections.Counter()
    por_dia = collections.Counter()
    for e in dictados:
        apps[(e.get("app") or "?").lower()] += int(e.get("palabras") or 0)
        por_dia[e.get("dia") or ""] += int(e.get("palabras") or 0)
    ultimos7 = [(hoy - datetime.timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    return {
        "hoy": hoy.isoformat(),
        "palabras_hoy": por_dia[hoy.isoformat()],
        "palabras_semana": sum(int(e.get("palabras") or 0) for e in dictados
                               if (e.get("dia") or "") >= semana),
        "palabras_total": total,
        "dictados_total": len(dictados),
        "minutos_ahorrados": round(total / ESCRIBIR_PPM - total / HABLAR_PPM) if total else 0,
        "wpm": HABLAR_PPM,
        "racha_dias": racha(por_dia, hoy),
        "apps": apps.most_common(5),
        "por_dia": [[d, por_dia[d]] for d in ultimos7],
    }


def minutos_de(palabras):
    """Minutos que ahorra dictar N palabras en vez de escribirlas."""
    return round(palabras / ESCRIBIR_PPM - palabras / HABLAR_PPM) if palabras else 0
