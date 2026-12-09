"""Exporta snippets y estilos para que hypr-dicta (voz-ia) los lea.

Destino: ~/.local/share/flow-lexa/export/{snippets,estilos}.json
Contrato J8: UTF-8, array JSON, escritura atómica, permisos 600.
El dictado solo lee; si el archivo falta o está roto, ignora en silencio.
"""
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

from flow_lexa.paths import data_dir, es_test
from flow_lexa.store import ESTILOS_VALIDOS, listar_estilos, listar_snippets

MAX_SNIPPETS = 50
MAX_SNIPPET_CHARS = 4000
MAX_ESTILOS = 100
REGEX_MAX_LEN = 256
PREFIJOS_SNIPPET = ("pega", "inserta")
_RE_PELIGROSA = re.compile(r"\([^)]*[+*][^)]*\)[+*]|([+.*])\1|[+*]\{")


def export_dir():
    return data_dir() / "export"


def _atomic_write(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def exportar_snippets(path=None):
    out = []
    for s in listar_snippets(path):
        if len(out) >= MAX_SNIPPETS:
            break
        texto = s.get("expansion") if isinstance(s.get("expansion"), str) else ""
        trig = (s.get("trigger") or "").strip()
        if not trig or len(texto) > MAX_SNIPPET_CHARS:
            continue
        out.append({"disparador": trig, "texto": texto, "activo": True})
    _atomic_write(export_dir() / "snippets.json", out)
    return out


def exportar_estilos(path=None):
    out = []
    for r in listar_estilos(path):
        if len(out) >= MAX_ESTILOS:
            break
        patron = (r.get("patron") or "").strip()
        estilo = (r.get("estilo") or "").strip().lower()
        if not patron or estilo not in ESTILOS_VALIDOS:
            continue
        out.append({"patron": patron, "estilo": estilo})
    _atomic_write(export_dir() / "estilos.json", out)
    return out


def exportar_todo(path=None):
    exportar_snippets(path)
    exportar_estilos(path)


def exportar_si_puede(path=None):
    """Tras crear/editar/borrar. Nunca impide guardar el snippet."""
    try:
        exportar_todo(path)
    except Exception:
        pass


def normalizar(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]", "", s)
    return " ".join(s.split())


def _pares_snippets(path=None):
    pares, vistos = [], set()
    for s in listar_snippets(path):
        if len(pares) >= MAX_SNIPPETS:
            break
        texto = s.get("expansion") if isinstance(s.get("expansion"), str) else ""
        trig = (s.get("trigger") or "").strip()
        if not trig or len(texto) > MAX_SNIPPET_CHARS:
            continue
        n = normalizar(trig)
        if not n or n in vistos:
            continue
        vistos.add(n)
        pares.append((n, texto, trig))
    extra = []
    for n, expansion, trig in pares:
        for pref in PREFIJOS_SNIPPET:
            if n.split()[:1] == [pref]:
                continue
            nn = f"{pref} {n}"
            if nn in vistos:
                continue
            vistos.add(nn)
            extra.append((nn, expansion, f"{pref} {trig}"))
    pares = pares + extra
    pares.sort(key=lambda p: (len(p[0].split()), len(p[0])), reverse=True)
    return pares


def snippet_exacto(frase, pares):
    n = normalizar(frase)
    if not n:
        return None
    for trig, expansion, _ in pares:
        if n == trig:
            return expansion
    return None


def _spans(texto):
    out = []
    for m in re.finditer(r"\S+", texto):
        out.append((normalizar(m.group()), m.start(), m.end()))
    return out


def aplicar_snippets(texto, pares):
    if snippet_exacto(texto, pares) is not None:
        return texto
    spans = _spans(texto)
    if not spans:
        return texto
    usados = [False] * len(spans)
    cambios = []
    for trig, expansion, _ in pares:
        tpal = trig.split()
        if not tpal:
            continue
        i = 0
        while i + len(tpal) <= len(spans):
            if any(usados[i:i + len(tpal)]):
                i += 1
                continue
            if [spans[j][0] for j in range(i, i + len(tpal))] == tpal:
                cambios.append((spans[i][1], spans[i + len(tpal) - 1][2], expansion))
                for j in range(i, i + len(tpal)):
                    usados[j] = True
                i += len(tpal)
            else:
                i += 1
    if not cambios:
        return texto
    cambios.sort(key=lambda c: c[0])
    out, pos = [], 0
    for a, b, exp in cambios:
        out.append(texto[pos:a])
        out.append(exp)
        pos = b
    out.append(texto[pos:])
    return "".join(out)


def _compilar_regex(patron):
    if not isinstance(patron, str) or not patron or len(patron) > REGEX_MAX_LEN:
        return None
    if _RE_PELIGROSA.search(patron):
        return None
    try:
        return re.compile(patron, re.I)
    except re.error:
        return None


def elegir_estilo(clase="", titulo="", path=None):
    """Primera regla que calza. Sin ventana → la de * o normal."""
    clase, titulo = clase or "", titulo or ""
    n = 0
    for r in listar_estilos(path):
        if n >= MAX_ESTILOS:
            break
        n += 1
        patron = (r.get("patron") or "").strip()
        estilo = (r.get("estilo") or "").strip().lower()
        if not patron or estilo not in ESTILOS_VALIDOS:
            continue
        campo, izq = "ambos", patron
        low = izq.lower()
        if low.startswith("class:"):
            campo, izq = "class", izq.split(":", 1)[1].strip()
        elif low.startswith("title:"):
            campo, izq = "title", izq.split(":", 1)[1].strip()
        if izq == "*":
            return estilo
        rx = _compilar_regex(izq)
        if rx is None:
            continue
        try:
            if campo == "class" and clase and rx.search(clase):
                return estilo
            if campo == "title" and titulo and rx.search(titulo):
                return estilo
            if campo == "ambos" and (
                (clase and rx.search(clase)) or (titulo and rx.search(titulo))
            ):
                return estilo
        except re.error:
            continue
    return "normal"


def ventana_activa():
    """class/title de Hyprland. Vacío en tests o si hyprctl no está."""
    bruto = os.environ.get("FLOW_LEXA_HYPR_WINDOW")
    if bruto:
        try:
            data = json.loads(bruto)
        except (TypeError, ValueError):
            data = {}
        if isinstance(data, dict):
            return str(data.get("class") or ""), str(data.get("title") or "")
        return "", ""
    if es_test():
        return "", ""
    try:
        r = subprocess.run(
            ["hyprctl", "activewindow", "-j"],
            capture_output=True, text=True, timeout=0.5,
        )
        if r.returncode != 0 or not (r.stdout or "").strip():
            return "", ""
        data = json.loads(r.stdout)
        if not isinstance(data, dict):
            return "", ""
        return str(data.get("class") or ""), str(data.get("title") or "")
    except Exception:
        return "", ""


def simular_frase(frase, clase="", titulo="", path=None):
    """Cómo quedaría un dictado (snippets locales, 0 tokens, sin grabar)."""
    frase = "" if frase is None else str(frase)
    pares = _pares_snippets(path)
    exacto = snippet_exacto(frase, pares)
    if exacto is not None:
        texto, fue_exacto = exacto, True
    else:
        texto, fue_exacto = aplicar_snippets(frase, pares), False
    estilo = elegir_estilo(clase, titulo, path)
    return {
        "frase": frase,
        "texto": texto,
        "exacto": fue_exacto,
        "estilo": estilo,
        "cambio": texto != frase,
    }
