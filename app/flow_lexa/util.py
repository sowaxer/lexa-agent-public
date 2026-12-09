"""Formato y texto compartido. Sin GTK."""
import datetime
import re
import unicodedata
from flow_lexa import textos as tx

_DIAS = tx.DIAS_LARGO
_MESES = tx.MESES_LARGO


def con_zona(naive, tz=None):
    """`naive` (hora de pared) con zona. Sin tz: la local DE ESA FECHA (el offset de enero no es el de julio).
    Con tz de offset fijo que coincide con el local a esa fecha: se recalcula igual (es el offset "congelado" de otra
    fecha). Zona con nombre u otro offset: se respeta tal cual."""
    if tz is None:
        return naive.astimezone()
    if isinstance(tz, datetime.timezone):
        try:
            loc = naive.astimezone()
            ahora_off = datetime.datetime.now(tz).utcoffset()
            if datetime.datetime.now().astimezone().utcoffset() == ahora_off:
                return loc
        except (OverflowError, OSError, ValueError):
            pass
    return naive.replace(tzinfo=tz)


def miles(n):
    n = int(n or 0)
    if tx.IDIOMA_ACTUAL == "en":
        return f"{n:,}"
    return f"{n:,}".replace(",", ".")


def truncar(s, n=80):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def preview_plano(texto, n=72):
    """Quita markdown crudo y deja la primera frase útil truncada."""
    candidatas = []
    for cruda in str(texto or "").splitlines():
        s = cruda.strip()
        if not s:
            continue
        es_tit = bool(re.match(r"^#{1,6}\s+", s))
        s = re.sub(r"^#{1,6}\s*", "", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        s = re.sub(r"__([^_]+)__", r"\1", s)
        s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", s)
        s = re.sub(r"`([^`]+)`", r"\1", s)
        s = re.sub(r"^[-*+]\s+", "", s)
        s = re.sub(r"^\d+\.\s+", "", s)
        s = re.sub(r"\s+", " ", s).strip(" \t-•")
        if len(s) < 6:
            continue
        candidatas.append((0 if es_tit else 1, s))
    candidatas.sort(key=lambda x: -x[0])
    for _prio, s in candidatas:
        for parte in re.split(r"(?<=[.!?…])\s+", s):
            p = parte.strip(" \t-•")
            if len(p) >= 6:
                return truncar(p, n)
    return ""


def envolver_palabras(texto, ancho, max_lineas=None):
    """Salto de línea por palabras. Si max_lineas, recorta con '…' (Inicio)."""
    texto = " ".join((texto or "").split())
    if not texto:
        return ""
    try:
        ancho = int(ancho)
    except (TypeError, ValueError):
        ancho = 0
    if ancho <= 0:
        return texto
    lineas = []
    actual = ""
    for pal in texto.split(" "):
        cand = pal if not actual else actual + " " + pal
        if len(cand) <= ancho:
            actual = cand
            continue
        if actual:
            lineas.append(actual)
            actual = pal
        else:
            lineas.append(pal[:ancho])
            actual = pal[ancho:]
    if actual:
        lineas.append(actual)
    try:
        tope = int(max_lineas) if max_lineas is not None else None
    except (TypeError, ValueError):
        tope = None
    if tope is None or tope <= 0 or len(lineas) <= tope:
        return "\n".join(lineas)
    keep = lineas[:tope]
    last = keep[-1].rstrip()
    if not last.endswith("…"):
        if len(last) >= ancho:
            last = last[: max(0, ancho - 1)].rstrip() + "…"
        else:
            last = last + "…"
    keep[-1] = last
    return "\n".join(keep)


def normalizar(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]", "", s)
    return " ".join(s.split())


def formatear_fecha(iso):
    """'2026-10-24T14:32:01-04:00' → '24/10 14:32'."""
    s = str(iso or "")
    if len(s) >= 16 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]} {s[11:16]}"
    return s[:19].replace("T", " ") if s else "—"


def formatear_hora(iso):
    """'2026-10-24T14:32:01-04:00' → '14:32'."""
    s = str(iso or "")
    if len(s) >= 16 and s[10] in "T ":
        return s[11:16]
    return "—"


def fecha_larga(d):
    """date → 'Sábado 24 de octubre'."""
    return tx.FECHA_LARGA.format(dia=_DIAS[d.weekday()].capitalize(), d=d.day, mes=_MESES[d.month - 1])


def saludo(ahora=None):
    h = (ahora or datetime.datetime.now()).hour
    if 5 <= h < 12:
        return tx.SALUDO_MANANA
    if 12 <= h < 20:
        return tx.SALUDO_TARDE
    return tx.SALUDO_NOCHE


def tiempo_ahorrado(minutos):
    """('5,2', 'horas') o ('12', 'min') según el tamaño."""
    minutos = int(minutos or 0)
    if minutos >= 60:
        from flow_lexa import textos as tx
        en = tx.IDIOMA_ACTUAL == "en"
        unidad = "hours" if en else "horas"
        h = minutos / 60.0
        if abs(h - round(h)) < 0.05:
            return str(int(round(h))), unidad
        txt = f"{h:.1f}"
        return (txt if en else txt.replace(".", ",")), unidad
    return str(minutos), "min"


def formatear_duracion(seg):
    """Segundos → '5 s' / '34 min' / '1 h 5 min'."""
    try:
        seg = int(seg or 0)
    except (TypeError, ValueError):
        seg = 0
    if seg < 0:
        seg = 0
    if seg < 60:
        return f"{seg} s"
    m, s = divmod(seg, 60)
    if m < 120:
        return f"{m} min" if s < 30 else f"{m} min"
    h, m = divmod(m, 60)
    if m == 0:
        return f"{h} h"
    return f"{h} h {m} min"


def formatear_usd(n, dec=4):
    """0.012 → '0,0120'."""
    try:
        n = float(n or 0)
    except (TypeError, ValueError):
        n = 0.0
    if not n and n != 0:
        n = 0.0
    txt = f"{n:.{int(dec)}f}"
    return txt if tx.IDIOMA_ACTUAL == "en" else txt.replace(".", ",")


def _dec(txt):
    """Separador decimal según idioma."""
    return txt if tx.IDIOMA_ACTUAL == "en" else txt.replace(".", ",")


def formatear_bytes(n):
    """Bytes → '48 MB' / '1,2 GB'."""
    try:
        n = int(n or 0)
    except (TypeError, ValueError):
        n = 0
    if n < 0:
        n = 0
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        k = n / 1024.0
        if k < 10:
            return _dec(f"{k:.1f}") + " KB"
        return f"{int(round(k))} KB"
    if n < 1024 * 1024 * 1024:
        m = n / (1024.0 * 1024.0)
        if m < 10:
            return _dec(f"{m:.1f}") + " MB"
        return f"{int(round(m))} MB"
    g = n / (1024.0 * 1024.0 * 1024.0)
    return _dec(f"{g:.1f}") + " GB"


def marca_tiempo(seg):
    """12.4 → '00:12'."""
    try:
        t = max(0, int(float(seg)))
    except (TypeError, ValueError):
        t = 0
    return f"{t // 60:02d}:{t % 60:02d}"


def error_humano(err):
    """Mensaje corto y accionable. Nunca un traceback."""
    if type(err).__name__ == "ModeloLocalFaltante":
        return str(err)
    s = " ".join(str(err or "").split())
    low = s.lower()
    if not s:
        return tx.NO_PUDE
    if "no space" in low or "enospc" in low or "espacio" in low:
        return tx.SIN_DISCO
    if "permission" in low or "eacces" in low or "erofs" in low:
        return tx.ERR_PERMISOS
    if "network" in low or "timed out" in low or "timeout" in low or "temporarily" in low:
        return tx.ERR_SIN_RESPUESTA
    if "key" in low and ("anthropic" in low or "lexa_anthropic" in low or "api" in low or "empty" in low):
        return tx.ERR_FALTA_KEY
    if "unique" in low or "exists" in low or "duplicate" in low:
        return tx.ERR_YA_CARGADO
    if len(s) > 140 or "traceback" in low or "file \"" in low:
        return tx.ERR_ACCION
    return s[:140]


def cuando_relativo(iso, hoy=None):
    """'2026-10-24T17:30:00' + hoy → 'Hoy · 17:30'."""
    from flow_lexa.paths import hoy as _hoy
    hoy = hoy or _hoy()
    s = str(iso or "")
    if len(s) < 16 or s[4] != "-" or s[7] != "-":
        return s[:19] if s else "—"
    try:
        d = datetime.date.fromisoformat(s[:10])
    except ValueError:
        return s[:16].replace("T", " ")
    hora = s[11:16]
    delta = (hoy - d).days
    if delta == 0:
        pref = tx.FILTRO_HOY
    elif delta == 1:
        pref = tx.AYER
    elif 0 < delta < 7:
        pref = tx.DIAS_CORTO[d.weekday()]
    else:
        pref = f"{d.day}/{d.month}"
    return f"{pref} · {hora}"


def grupo_dia(iso, hoy=None):
    """'Hoy' / 'Ayer' / 'Sábado 24 oct' para agrupar listas."""
    from flow_lexa.paths import hoy as _hoy
    hoy = hoy or _hoy()
    s = str(iso or "")
    if len(s) < 10 or s[4] != "-" or s[7] != "-":
        return tx.TAREAS_SIN_FECHA
    try:
        d = datetime.date.fromisoformat(s[:10])
    except ValueError:
        return tx.TAREAS_SIN_FECHA
    delta = (hoy - d).days
    if delta == 0:
        return tx.FILTRO_HOY
    if delta == 1:
        return tx.AYER
    return tx.FECHA_GRUPO.format(dia=_DIAS[d.weekday()].capitalize(), d=d.day, mes=tx.MESES_CORTO[d.month - 1])


def markdown_a_pango(linea):
    """Convierte **negrita** a markup Pango escapando el resto."""
    import html
    s = str(linea or "")
    partes = []
    i = 0
    while i < len(s):
        if s.startswith("**", i):
            j = s.find("**", i + 2)
            if j != -1:
                partes.append("<b>" + html.escape(s[i + 2:j]) + "</b>")
                i = j + 2
                continue
        partes.append(html.escape(s[i]))
        i += 1
    return "".join(partes)
