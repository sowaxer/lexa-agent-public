"""Datos reales de las escenas de la barra (Pensando, Respuesta de búsqueda, Charlando) publicados en pildora.json.
Solo arma los dicts y llama a voz_estado.publicar (que no se toca). Cada publicar_* nunca lanza excepción:
la barra es un adorno, nunca debe tumbar a la charla ni a la búsqueda."""
from __future__ import annotations

import json
import os
import re
from urllib.parse import urlparse

import voz_estado

PASOS_CHARLA = ["Entendiendo lo que dijiste", "Repasando la charla", "Calculando…"]
MAX_FUENTES = 5
SUP = "¹²³⁴⁵⁶⁷⁸⁹⁰"


def silencio():
    """En las pruebas (tarjeta/habla de mentira) no se toca el pildora.json real."""
    return os.environ.get("VOZ_TARJETA_PRUEBA") == "1" or os.environ.get("VOZ_HABLA_PRUEBA") == "1" \
        or os.environ.get("VOZ_PILDORA") == "0"


def modelo_corto(modelo):
    """'claude-sonnet-4-5-…' -> 'Sonnet' (Haiku, Opus); si no se reconoce, el nombre tal cual (o 'Sonnet')."""
    m = str(modelo or "").lower()
    for k in ("sonnet", "haiku", "opus"):
        if k in m:
            return k.capitalize()
    return str(modelo or "").strip() or "Sonnet"


def _seguro(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception:
        return None


def modelo_charla():
    """Modelo real de la charla (voz_llm.modelo_charla: Sonnet por defecto)."""
    try:
        import voz_llm
        return voz_llm.modelo_charla()
    except Exception:
        return "Sonnet"


def pensando(paso, modelo=None, pasos=None):
    """estado=pensando con la lista de pasos y el paso actual (0 = primero). Modelo para el 'Sonnet' de la meta."""
    modelo = modelo or modelo_charla()
    pasos = list(pasos or PASOS_CHARLA)
    paso = max(0, min(int(paso), len(pasos) - 1))
    return _seguro(voz_estado.publicar, modo="charla", estado="pensando", pasos=pasos, paso=paso,
                   modelo=modelo_corto(modelo), parcial=None, palabras=None, nivel_mic=None,
                   escena=None, datos=None, subtitulo=None)


def latir():
    """Renueva el ts de lo publicado (pildora.json vale 5 s): para esperas largas (la API, la voz)."""
    return _seguro(voz_estado.publicar)


def historial_charla(ruta=None):
    """[(quien, texto)] de los últimos turnos de la charla (charla-historial.json de voz-charla)."""
    ruta = ruta or os.environ.get("VOZ_CHARLA_HISTORIAL") or os.path.expanduser("~/.cache/voz/charla-historial.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            ts = json.load(f)["turnos"]
        return [("vos" if t["rol"] == "user" else "lexa", t["texto"]) for t in ts
                if isinstance(t, dict) and isinstance(t.get("texto"), str) and t["texto"].strip()][-4:]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def hablando(texto, palabra=None):
    """estado=hablando con el subtítulo (la escena Hablando lo pinta con karaoke)."""
    sub = {"texto": str(texto or "")}
    if palabra is not None:
        sub["palabra"] = int(palabra)
    return _seguro(voz_estado.publicar, modo="charla", estado="hablando", subtitulo=sub, pasos=None, paso=None)


def charla(dijo, vos, estado="hablando", modelo=None, historial=None):
    """escena=charla: lo último que dijo el usuario (vos) y la respuesta de Lexa (dijo). Botones Historial/Pausar."""
    datos = {"dijo": str(dijo or "").strip(), "vos": str(vos or "").strip(),
             "estado": modelo_corto(modelo or modelo_charla())}
    historial = historial if historial is not None else historial_charla()
    if historial:
        datos["historial"] = [{"quien": q, "texto": str(t)} for q, t in historial][-4:]
    return _seguro(voz_estado.publicar, modo="charla", estado=estado, escena="charla", datos=datos,
                   pasos=None, paso=None)


def fin_charla():
    """Saca la escena charla (si no, quedaría pegada a cualquier otro estado fresco)."""
    return _seguro(voz_estado.publicar, escena=None, datos=None, subtitulo=None, pasos=None, paso=None)


def dominio(src):
    s = str(src or "").strip()
    if not s:
        return ""
    host = urlparse(s if "://" in s else "https://" + s).netloc.lower().rsplit("@", 1)[-1].split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    return host if "." in host and " " not in host else ""


def fuentes_datos(urls, titulos=None):
    """[{titulo, dominio, url}] sin repetir dominio, hasta MAX_FUENTES. El título cae al dominio si no hay."""
    titulos = titulos or {}
    out, vistos = [], set()
    for u in urls or []:
        d = dominio(u)
        if not d or d in vistos:
            continue
        vistos.add(d)
        out.append({"titulo": str(titulos.get(u) or d)[:90], "dominio": d, "url": str(u)})
        if len(out) >= MAX_FUENTES:
            break
    return out


def datos_busqueda(consulta, texto, urls, titulos=None):
    """datos de la escena 'Busqué en internet'. El texto va sin la línea 'Fuente: x' (la lista de fuentes ya la muestra);
    las citas ¹²³ solo se pintan si el texto las trae: no se inventa qué frase salió de qué fuente."""
    t = re.sub(r"\n+\s*Fuentes?\s*:[^\n]*$", "", str(texto or "").strip(), flags=re.I).strip()
    preg = re.sub(r"^[¿?\s]+|[?\s]+$", "", str(consulta or ""))
    return {"pregunta": ("Preguntaste " + preg) if preg else "", "texto": t,
            "fuentes": fuentes_datos(urls, titulos)}


def respuesta_busqueda(consulta, texto, urls, titulos=None):
    """escena=respuesta con fuentes (la barra la dibuja como 'Busqué en internet')."""
    return _seguro(voz_estado.publicar, modo="charla", estado="listo", escena="respuesta",
                   datos=datos_busqueda(consulta, texto, urls, titulos), pasos=None, paso=None)
