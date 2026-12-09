"""Parser local de eventos en español rioplatense. Sin IA. Sin red.

parse_evento(texto, ahora) → dict. Si falta la hora: falta_hora=True.
Ambigüedades o fechas pasadas: no adivina.
"""
import datetime
import json
import re
import unicodedata
from flow_lexa import textos as tx

MESES = {
    "enero": 1, "ene": 1, "febrero": 2, "feb": 2, "marzo": 3, "mar": 3,
    "abril": 4, "abr": 4, "mayo": 5, "may": 5, "junio": 6, "jun": 6,
    "julio": 7, "jul": 7, "agosto": 8, "ago": 8, "septiembre": 9,
    "setiembre": 9, "sep": 9, "sept": 9, "octubre": 10, "oct": 10,
    "noviembre": 11, "nov": 11, "diciembre": 12, "dic": 12,
}
DIAS = {
    "lunes": 0, "martes": 1, "miercoles": 2, "miércoles": 2,
    "jueves": 3, "viernes": 4, "sabado": 5, "sábado": 5, "domingo": 6,
}
HORAS_PAL = {
    "una": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11,
    "doce": 12, "medianoche": 0, "mediodia": 12, "mediodía": 12,
}
NUM_PAL = {
    "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "quince": 15,
    "veinte": 20, "treinta": 30, "cuarenta": 40, "cuarenta y cinco": 45,
    "media": 30, "un cuarto": 15, "cuarto": 15,
}
MULETILLAS = (
    "che", "mira", "mirá", "bueno", "este", "eh", "ah", "a ver",
    "lexa", "por favor", "gracias", "dale", "listo",
)
VERBOS = (
    "agendá", "agenda", "agendame", "agendar", "anotá", "anota", "anotame",
    "poneme", "pone", "ponele", "anotar", "recordame", "recordá", "recuerda",
    "quiero que", "necesito que", "podes", "podés", "me agendes", "me anotes",
    "me pongas", "agendes", "anotes",
)

_RE_ESP = re.compile(r"\s+")


def _strip_acentos(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _norm(s):
    return _RE_ESP.sub(" ", str(s or "").replace("\n", " ").strip())


def _tz(ahora):
    if ahora is None:
        ahora = datetime.datetime.now().astimezone()
    if ahora.tzinfo is None:
        ahora = ahora.astimezone()
    return ahora


def _vacio(texto, aviso, **extra):
    d = {
        "ok": False,
        "titulo": "",
        "inicio": None,
        "fin": None,
        "lugar": "",
        "descripcion": "",
        "recordar_min": None,
        "todo_el_dia": False,
        "falta_hora": False,
        "ambiguo": False,
        "aviso": aviso,
        "ia": False,
        "texto": texto,
    }
    d.update(extra)
    return d


def _ok(**kw):
    d = {
        "ok": True,
        "titulo": "",
        "inicio": None,
        "fin": None,
        "lugar": "",
        "descripcion": "",
        "recordar_min": None,
        "todo_el_dia": False,
        "falta_hora": False,
        "ambiguo": False,
        "aviso": "",
        "ia": False,
        "texto": "",
    }
    d.update(kw)
    return d


def _entero(s):
    s = str(s or "").strip().lower()
    if s.isdigit():
        return int(s)
    if s in NUM_PAL:
        return NUM_PAL[s]
    if s in HORAS_PAL:
        return HORAS_PAL[s]
    return None


def _hora_pal(s):
    s = str(s or "").strip().lower()
    if s.isdigit():
        return int(s)
    return HORAS_PAL.get(s)


def _capitalizar(titulo):
    t = _norm(titulo)
    if not t:
        return "Evento"
    return t[0].upper() + t[1:] if len(t) > 1 else t.upper()


def _limpiar_titulo(resto):
    t = _norm(resto)
    t = t.strip(" .,;:¡!¿?-–—")
    cambio = True
    while cambio and t:
        cambio = False
        low = t.lower()
        for m in MULETILLAS + VERBOS:
            if low == m or low.startswith(m + " ") or low.startswith(m + ",") or low.startswith(m + "."):
                t = t[len(m):].lstrip(" .,;:")
                cambio = True
                break
        low = t.lower()
        if low.startswith("que "):
            t = t[4:]
            cambio = True
            continue
        if low.startswith("me "):
            t = t[3:]
            cambio = True
    t = re.sub(r"^(un|una|el|la|los|las)\s+", "", t, flags=re.I)
    t = t.strip(" .,;:¡!¿?-")
    t = re.sub(r"\s+", " ", t)
    return _capitalizar(t) if t else "Evento"


def _sacar(texto, spans):
    if not spans:
        return texto
    chars = list(texto)
    for a, z in spans:
        a = max(0, min(a, len(chars)))
        z = max(a, min(z, len(chars)))
        for i in range(a, z):
            chars[i] = " "
    return _norm("".join(chars))


def _buscar(pat, texto, flags=re.I):
    return list(re.finditer(pat, texto, flags))


def _periodo_hora(h, periodo):
    p = _strip_acentos((periodo or "").lower())
    if p in ("madrugada",):
        return h % 12
    if p in ("manana", "mañana"):
        if h == 12:
            return 0
        return h if h < 12 else h - 12
    if p in ("tarde",):
        if h < 12:
            return h + 12
        return h
    if p in ("noche",):
        if h == 12:
            return 0
        if h < 12:
            return h + 12
        return h
    return None


def _ajustar_12h(h, periodo, ahora):
    if periodo:
        n = _periodo_hora(h, periodo)
        if n is not None:
            return n
    if 0 <= h <= 23 and (h >= 8 or h == 0):
        return h
    if 1 <= h <= 7:
        return h + 12
    return h


def _minutos_frac(frac):
    f = _strip_acentos((frac or "").lower().strip())
    if not f:
        return 0
    if "media" in f:
        return 30
    if "menos cuarto" in f or "menos un cuarto" in f:
        return -15
    if "cuarto" in f:
        return 15
    m = re.search(r"(\d{1,2})", f)
    if m:
        return int(m.group(1))
    return 0


def _aplicar_hm(dia, h, mi, tz):
    if mi < 0:
        h -= 1
        mi += 60
    if h < 0:
        dia = dia - datetime.timedelta(days=1)
        h += 24
    if h >= 24:
        dia = dia + datetime.timedelta(days=1)
        h -= 24
    return datetime.datetime(dia.year, dia.month, dia.day, h, mi, tzinfo=tz)


def _proximo_dow(ahora, dow, proximo=False, hora=None):
    d0 = ahora.date()
    delta = (dow - d0.weekday()) % 7
    if proximo:
        if delta == 0:
            delta = 7
    elif delta == 0 and hora is not None:
        cand = _aplicar_hm(d0, hora[0], hora[1], ahora.tzinfo)
        if cand <= ahora:
            delta = 7
    elif delta == 0:
        pass
    return d0 + datetime.timedelta(days=delta)


def _dia_mes(ahora, dia, mes=None):
    y = ahora.year
    if mes is None:
        mes = ahora.month
        try:
            cand = datetime.date(y, mes, dia)
        except ValueError:
            return None
        if cand < ahora.date():
            mes += 1
            if mes > 12:
                mes = 1
                y += 1
            try:
                return datetime.date(y, mes, dia)
            except ValueError:
                return None
        return cand
    try:
        cand = datetime.date(y, mes, dia)
    except ValueError:
        return None
    if cand < ahora.date():
        try:
            return datetime.date(y + 1, mes, dia)
        except ValueError:
            return None
    return cand


def _parse_duracion_bruto(s):
    s = _strip_acentos(_norm(s).lower())
    if not s:
        return None
    m = re.match(
        r"^(?:por|durante)?\s*(?:una|un|(\d+))\s*(hora|horas|h|minuto|minutos|min|m)$",
        s,
    )
    if m:
        n = int(m.group(1) or 1)
        u = m.group(2)
        if u.startswith("h"):
            return datetime.timedelta(hours=n)
        return datetime.timedelta(minutes=n)
    m = re.match(r"^(\d+)\s*(h|m|min)$", s.replace(" ", ""))
    if m:
        n = int(m.group(1))
        return datetime.timedelta(hours=n) if m.group(2).startswith("h") else datetime.timedelta(minutes=n)
    if s in ("una hora", "un hora", "1h", "1 h"):
        return datetime.timedelta(hours=1)
    if s in ("media hora", "media hs"):
        return datetime.timedelta(minutes=30)
    return None


def parsear_duracion_cli(s, default_min=60):
    td = _parse_duracion_bruto(s)
    if td is not None:
        return td
    s = str(s or "").strip().lower().replace(" ", "")
    m = re.match(r"^(\d+)(s|m|h|d|min|hora|horas)?$", s)
    if not m:
        return datetime.timedelta(minutes=int(default_min))
    n = int(m.group(1))
    u = (m.group(2) or "m").lower()
    if u in ("h", "hora", "horas"):
        return datetime.timedelta(hours=n)
    if u in ("d",):
        return datetime.timedelta(days=n)
    if u in ("s",):
        return datetime.timedelta(seconds=n)
    return datetime.timedelta(minutes=n)


def _extraer(texto):
    """Saca fecha, hora, duración, recordatorio, lugar. Devuelve dict + resto."""
    original = texto
    spans = []
    rec = None
    dur = None
    todo = False
    lugar = ""
    dia = None
    hora = None
    hora2 = None
    rel_dt = None
    ambiguo = False
    aviso_amb = ""
    periodo_suelto = None

    def mark(m):
        spans.append((m.start(), m.end()))
        return m

    low = texto

    if re.search(r"\b(lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo)\s+o\s+(el\s+)?(lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo)\b", low, re.I):
        ambiguo = True
        aviso_amb = "¿Qué día? Decime uno solo."

    for m in _buscar(
        r"\b(?:avisame|avisá|avisa|recordame|recordá|recorda)\s+"
        r"(?:(?:unos?|unas?)\s+)?"
        r"((?:media\s+hora)|(?:un\s+cuarto)|(?:\d+)|(?:una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|quince|veinte|treinta))\s*"
        r"(minutos?|mins?|horas?|hs?)?\s*"
        r"antes\b",
        low,
    ):
        mark(m)
        bruto = m.group(1).strip().lower()
        unidad = (m.group(2) or "minutos").lower()
        if "media" in bruto:
            rec = 30
        elif "cuarto" in bruto:
            rec = 15
        else:
            n = _entero(bruto.split()[0]) or 0
            rec = n * 60 if unidad.startswith("h") else n

    for m in _buscar(
        r"\b(?:por|durante)\s+(una|un|dos|tres|cuatro|cinco|seis|media|\d+)\s+"
        r"(horas?|h|minutos?|mins?|m)\b",
        low,
    ):
        mark(m)
        g = m.group(0).lower()
        if "media" in g:
            dur = datetime.timedelta(minutes=30)
        else:
            n = _entero(m.group(1)) or 1
            u = m.group(2).lower()
            if u.startswith("h"):
                dur = datetime.timedelta(hours=n)
            else:
                dur = datetime.timedelta(minutes=n)

    for m in _buscar(r"\btodo\s+el\s+d[ií]a\b", low):
        mark(m)
        todo = True

    for m in _buscar(r"\bayer\b", low):
        mark(m)
        return {
            "pasado": True, "aviso": "Esa fecha ya pasó. Decime un día de ahora en adelante.",
            "spans": spans, "texto": original,
        }

    for m in _buscar(r"\bhoy\b", low):
        mark(m)
        if dia is None:
            dia = "hoy"

    for m in _buscar(r"\bpasado\s+ma[ñn]ana\b", low):
        mark(m)
        dia = "pasado"

    for m in _buscar(r"\bma[ñn]ana\b", low):
        if any(a <= m.start() < z for a, z in spans):
            continue
        pref = low[max(0, m.start() - 8):m.start()].lower()
        if pref.rstrip().endswith("de la"):
            continue
        mark(m)
        if dia is None:
            dia = "manana"

    for m in _buscar(
        r"\b(?:el\s+)?pr[oó]ximo\s+(lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo)\b",
        low,
    ):
        mark(m)
        dia = ("dow_prox", DIAS[_strip_acentos(m.group(1).lower())] if _strip_acentos(m.group(1).lower()) in DIAS else DIAS[m.group(1).lower()])

    for m in _buscar(
        r"\bel\s+(lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo)\b",
        low,
    ):
        if any(a <= m.start() < z for a, z in spans):
            continue
        mark(m)
        key = m.group(1).lower()
        key_n = _strip_acentos(key)
        dia = ("dow", DIAS.get(key) or DIAS.get(key_n))

    for m in _buscar(
        r"\bel\s+(\d{1,2})\s+de\s+(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre|ene|feb|mar|abr|may|jun|jul|ago|sep|sept|oct|nov|dic)\b",
        low,
    ):
        mark(m)
        dia = ("fecha", int(m.group(1)), MESES[m.group(2).lower()])

    for m in _buscar(r"\bel\s+(\d{1,2})(?!\s+de|\d)\b", low):
        if any(a <= m.start() < z for a, z in spans):
            continue
        n = int(m.group(1))
        if 1 <= n <= 31:
            mark(m)
            dia = ("dia", n)

    for m in _buscar(
        r"\bdentro\s+de\s+(?:una|un|(\d+))\s+(horas?|h|minutos?|mins?|d[ií]as?)\b",
        low,
    ):
        mark(m)
        n = int(m.group(1) or 1)
        u = _strip_acentos(m.group(2).lower())
        if u.startswith("h"):
            rel_dt = ("horas", n)
        elif u.startswith("d"):
            rel_dt = ("dias", n)
        else:
            rel_dt = ("min", n)

    for m in _buscar(
        r"\ben\s+(?:una|un|(\d+))\s+(horas?|h|minutos?|mins?|d[ií]as?)\b",
        low,
    ):
        if any(a <= m.start() < z for a, z in spans):
            continue
        mark(m)
        n = int(m.group(1) or 1)
        u = _strip_acentos(m.group(2).lower())
        if u.startswith("h"):
            rel_dt = ("horas", n)
        elif u.startswith("d"):
            rel_dt = ("dias", n)
        else:
            rel_dt = ("min", n)

    for m in _buscar(
        r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b",
        low,
    ):
        if any(a <= m.start() < z for a, z in spans):
            continue
        h = int(m.group(1))
        mi = int(m.group(2) or 0)
        if not (0 <= h <= 12 and 0 <= mi <= 59):
            continue
        ap = _strip_acentos(m.group(3).lower()).replace(".", "")
        if ap.startswith("p") and h < 12:
            h += 12
        elif ap.startswith("a") and h == 12:
            h = 0
        mark(m)
        hora = (h, mi, None)

    if hora is None:
        for m in _buscar(r"\b(\d{1,2})\s*hs\b", low):
            if any(a <= m.start() < z for a, z in spans):
                continue
            h = int(m.group(1))
            if 0 <= h <= 23:
                mark(m)
                hora = (h, 0, None)
                break

    rango = None
    for m in _buscar(
        r"\bde\s+(\d{1,2}|una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
        r"(?::(\d{2})|\.(\d{2}))?"
        r"(?:\s*(?:y\s+media|y\s+cuarto))?"
        r"\s+a\s+"
        r"(\d{1,2}|una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
        r"(?::(\d{2})|\.(\d{2}))?"
        r"(?:\s*(?:y\s+media|y\s+cuarto))?"
        r"(?:\s+de\s+la\s+(ma[ñn]ana|tarde|noche))?",
        low,
    ):
        mark(m)
        h1 = _hora_pal(m.group(1))
        mi1 = int(m.group(2) or m.group(3) or 0)
        if "y media" in m.group(0).lower().split(" a ")[0]:
            mi1 = 30
        elif "y cuarto" in m.group(0).lower().split(" a ")[0]:
            mi1 = 15
        h2 = _hora_pal(m.group(4))
        mi2 = int(m.group(5) or m.group(6) or 0)
        cola = m.group(0).lower().split(" a ", 1)[-1]
        if "y media" in cola:
            mi2 = 30
        elif "y cuarto" in cola:
            mi2 = 15
        per = m.group(7)
        if not (h1 is not None and h2 is not None and 0 <= h1 <= 23 and 0 <= h2 <= 23
                and 0 <= mi1 <= 59 and 0 <= mi2 <= 59):
            continue  # rango imposible: no se interpreta
        rango = (h1, mi1, h2, mi2, per)

    for m in _buscar(
        r"\ba\s+las?\s+(\d{1,2}|una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|medianoche|mediod[ií]a)"
        r"(?::(\d{2})|\.(\d{2}))?"
        r"(?:\s+(y\s+media|y\s+cuarto|menos\s+cuarto|menos\s+un\s+cuarto))?"
        r"(?:\s+de\s+la\s+(ma[ñn]ana|tarde|noche|madrugada))?"
        r"(?:\s*(a\.?m\.?|p\.?m\.?)(?![a-z]))?",
        low,
    ):
        if any(a <= m.start() < z for a, z in spans):
            continue
        h = _hora_pal(m.group(1))
        if h is None:
            continue
        mi = int(m.group(2) or m.group(3) or 0)
        mi += _minutos_frac(m.group(4))
        if not (0 <= h <= 23 and -15 <= mi <= 59):
            continue  # hora imposible ("a las 25", "11:60"): no se interpreta
        mark(m)
        per = m.group(5)
        ap = _strip_acentos((m.group(6) or "").lower()).replace(".", "")
        if ap and 1 <= h <= 12:
            if ap.startswith("p") and h < 12:
                h += 12
            elif ap.startswith("a") and h == 12:
                h = 0
            per = None
        hora = (h, mi, per)

    if hora is None:
        for m in _buscar(r"(?<![-\d])(\d{1,2})[:.](\d{2})(?!\d)", low):
            if any(a <= m.start() < z for a, z in spans):
                continue
            h = int(m.group(1))
            mi = int(m.group(2))
            if 0 <= h <= 23 and 0 <= mi <= 59:
                mark(m)
                hora = (h, mi, None)
                break

    for m in _buscar(r"\ba\s+la\s+(ma[ñn]ana|tarde|noche)\b", low):
        if any(a <= m.start() < z for a, z in spans):
            continue
        mark(m)
        periodo_suelto = m.group(1)

    for m in _buscar(
        r"\ben\s+(el|la|los|las)\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 .'-]{1,40})",
        low,
    ):
        if any(a <= m.start() < z for a, z in spans):
            continue
        ped = m.group(2).strip(" .,")
        if _strip_acentos(ped.lower()) in ("manana", "tarde", "noche", "dia", "consultorio de"):
            pass
        mark(m)
        lugar = (m.group(1) + " " + ped).strip()
        lugar = lugar[0].upper() + lugar[1:] if lugar else lugar

    if not lugar:
        for m in _buscar(r"\ben\s+(casa|meet|zoom|oficina|consultorio)\b", low):
            if any(a <= m.start() < z for a, z in spans):
                continue
            mark(m)
            lugar = m.group(1)
            lugar = lugar[0].upper() + lugar[1:]

    resto = _sacar(original, spans)
    return {
        "rec": rec, "dur": dur, "todo": todo, "lugar": lugar, "dia": dia,
        "hora": hora, "hora2": hora2, "rango": rango, "rel": rel_dt,
        "periodo": periodo_suelto, "ambiguo": ambiguo, "aviso_amb": aviso_amb,
        "resto": resto, "pasado": False, "texto": original, "spans": spans,
    }


def _armar_inicio(info, ahora):
    ahora = _tz(ahora)
    tz = ahora.tzinfo
    if info.get("rel"):
        kind, n = info["rel"]
        if kind == "horas":
            return ahora + datetime.timedelta(hours=n), False
        if kind == "min":
            return ahora + datetime.timedelta(minutes=n), False
        if kind == "dias":
            d = (ahora + datetime.timedelta(days=n)).date()
            hora = info.get("hora")
            if hora:
                h = _ajustar_12h(hora[0], hora[2], ahora)
                return _aplicar_hm(d, h, hora[1], tz), False
            return datetime.datetime(d.year, d.month, d.day, tzinfo=tz), True
    dia = info.get("dia")
    base = ahora.date()
    if dia == "hoy":
        base = ahora.date()
    elif dia == "manana":
        base = ahora.date() + datetime.timedelta(days=1)
    elif dia == "pasado":
        base = ahora.date() + datetime.timedelta(days=2)
    elif isinstance(dia, tuple) and dia and dia[0] == "dow":
        hinfo = info.get("hora")
        hm = None
        if hinfo:
            h = _ajustar_12h(hinfo[0], hinfo[2], ahora)
            mi = hinfo[1]
            hm = (h, mi)
        base = _proximo_dow(ahora, dia[1], proximo=False, hora=hm)
    elif isinstance(dia, tuple) and dia and dia[0] == "dow_prox":
        base = _proximo_dow(ahora, dia[1], proximo=True)
    elif isinstance(dia, tuple) and dia and dia[0] == "fecha":
        d = _dia_mes(ahora, dia[1], dia[2])
        if d is None:
            return None, True
        base = d
    elif isinstance(dia, tuple) and dia and dia[0] == "dia":
        d = _dia_mes(ahora, dia[1], None)
        if d is None:
            return None, True
        base = d
    hora = info.get("hora")
    rango = info.get("rango")
    if rango:
        h1 = _ajustar_12h(rango[0], rango[4], ahora)
        dt = _aplicar_hm(base, h1, rango[1], tz)
        if dt <= ahora and dia is None and info.get("rel") is None:
            dt = dt + datetime.timedelta(days=1)
        return dt, False
    if hora:
        h = _ajustar_12h(hora[0], hora[2], ahora)
        dt = _aplicar_hm(base, h, hora[1], tz)
        if dt <= ahora and dia is None and info.get("rel") is None:
            dt = dt + datetime.timedelta(days=1)
        return dt, False
    if info.get("periodo") and not hora:
        p = _strip_acentos(info["periodo"].lower())
        h = 9 if p in ("manana",) else 15 if p == "tarde" else 20
        dt = _aplicar_hm(base, h, 0, tz)
        if dt <= ahora and dia is None:
            dt = dt + datetime.timedelta(days=1)
        return dt, False
    if info.get("todo"):
        return datetime.datetime(base.year, base.month, base.day, tzinfo=tz), True
    if dia is not None or info.get("rel"):
        return datetime.datetime(base.year, base.month, base.day, tzinfo=tz), True
    return None, True


def _parse_local(texto, ahora):
    ahora = _tz(ahora)
    t = _norm(texto)
    if not t:
        return _vacio(texto, "No entendí. Decime título y cuándo.")
    info = _extraer(t)
    if info.get("pasado"):
        return _vacio(texto, info.get("aviso") or "Esa fecha ya pasó.")
    if info.get("ambiguo"):
        r = _vacio(texto, info.get("aviso_amb") or "¿Podés aclarar el día?", ambiguo=True)
        r["titulo"] = _limpiar_titulo(info.get("resto") or t)
        return r
    inicio, solo_dia = _armar_inicio(info, ahora)
    titulo = _limpiar_titulo(info.get("resto") or "")
    if titulo in ("Evento", "") and t:
        titulo = _limpiar_titulo(t)
    if inicio is None:
        if titulo and titulo != "Evento":
            return _ok(
                ok=True, titulo=titulo, falta_hora=True,
                aviso="¿A qué hora?", texto=texto, lugar=info.get("lugar") or "",
            )
        return _vacio(texto, "No entendí la fecha. Probá con 'mañana a las 10'.")
    if inicio < ahora - datetime.timedelta(minutes=1) and not info.get("todo"):
        if solo_dia and inicio.date() < ahora.date():
            return _vacio(texto, "Esa fecha ya pasó. Decime un día de ahora en adelante.")
        if not solo_dia and inicio < ahora:
            return _vacio(texto, "Esa hora ya pasó. Decime otra.")
    todo = bool(info.get("todo") or (solo_dia and not info.get("hora") and not info.get("rango") and not info.get("rel")))
    falta = False
    if todo and not info.get("todo") and not (info.get("rel") and info["rel"][0] in ("horas", "min")):
        falta = True
        todo = False
    if info.get("rel") and info["rel"][0] == "dias" and not info.get("hora") and not info.get("todo"):
        falta = True
        todo = False
    dur = info.get("dur") or datetime.timedelta(hours=1)
    fin = None
    if info.get("rango"):
        h2 = _ajustar_12h(info["rango"][2], info["rango"][4], ahora)
        fin = _aplicar_hm(inicio.date(), h2, info["rango"][3], ahora.tzinfo)
        if fin <= inicio:
            fin = fin + datetime.timedelta(days=1)
    elif info.get("todo") or (todo and not falta):
        fin = inicio + datetime.timedelta(days=1)
        todo = True
    else:
        fin = inicio + dur
    if falta:
        return _ok(
            ok=True, titulo=titulo, inicio=inicio, fin=None,
            lugar=info.get("lugar") or "", recordar_min=info.get("rec"),
            todo_el_dia=False, falta_hora=True, aviso="¿A qué hora?",
            texto=texto,
        )
    return _ok(
        ok=True, titulo=titulo, inicio=inicio, fin=fin,
        lugar=info.get("lugar") or "", recordar_min=info.get("rec"),
        todo_el_dia=bool(info.get("todo") or todo),
        falta_hora=False, texto=texto,
    )


def _parse_ia(texto, ahora, local):
    from flow_lexa import ajustes, resumen
    if not ajustes.gcal_parser_ia():
        return local
    ahora = _tz(ahora)
    sistema = (
        "Parseá un evento de calendario en español rioplatense. "
        "Respondé SOLO JSON con claves: titulo, inicio (ISO 8601 con zona), "
        "fin (ISO o vacío), lugar, recordar_min (entero o null), todo_el_dia "
        "(bool), falta_hora (bool), ambiguo (bool), aviso. "
        "No adivines fechas pasadas. Si falta la hora, falta_hora=true. "
        f"Ahora es {ahora.isoformat()}."
    )
    fake = json.dumps({
        "titulo": local.get("titulo") or "Evento",
        "inicio": "",
        "fin": "",
        "lugar": "",
        "recordar_min": None,
        "todo_el_dia": False,
        "falta_hora": True,
        "ambiguo": False,
        "aviso": "¿A qué hora?",
    }, ensure_ascii=False)
    bruto, err = resumen.generar_texto(sistema, texto, fake=fake, json_mode=True, max_tokens=400)
    if err == "tope":
        local = dict(local)
        local["aviso"] = (local.get("aviso") or "") + " Llegué al presupuesto mensual de Claude."
        return local
    if err or not bruto:
        return local
    try:
        d = json.loads(bruto)
    except (ValueError, TypeError):
        return local
    if not isinstance(d, dict):
        return local
    ini = None
    s = str(d.get("inicio") or "").strip()
    if s:
        try:
            ini = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
            if ini.tzinfo is None:
                ini = ini.replace(tzinfo=ahora.tzinfo)
        except ValueError:
            ini = None
    fin = None
    s2 = str(d.get("fin") or "").strip()
    if s2:
        try:
            fin = datetime.datetime.fromisoformat(s2.replace("Z", "+00:00"))
            if fin.tzinfo is None:
                fin = fin.replace(tzinfo=ahora.tzinfo)
        except ValueError:
            fin = None
    rec = d.get("recordar_min")
    try:
        rec = int(rec) if rec is not None and str(rec).strip() != "" else None
    except (TypeError, ValueError):
        rec = None
    falta = bool(d.get("falta_hora"))
    amb = bool(d.get("ambiguo"))
    titulo = _capitalizar(d.get("titulo") or local.get("titulo") or "Evento")
    if amb:
        return _vacio(texto, d.get("aviso") or "¿Podés aclarar?", ambiguo=True, titulo=titulo, ia=True)
    if ini is None and not falta:
        falta = True
    return _ok(
        ok=True, titulo=titulo, inicio=ini, fin=fin,
        lugar=str(d.get("lugar") or ""), recordar_min=rec,
        todo_el_dia=bool(d.get("todo_el_dia")), falta_hora=falta,
        aviso=str(d.get("aviso") or ("¿A qué hora?" if falta else "")),
        texto=texto, ia=True,
    )


def parse_evento(texto, ahora=None, usar_ia=None):
    """Dict con titulo, inicio, fin, falta_hora, ambiguo, aviso. Nunca adivina el pasado."""
    ahora = _tz(ahora)
    local = _parse_local(texto, ahora)
    if local.get("ok") and not local.get("falta_hora") and not local.get("ambiguo"):
        return local
    if local.get("falta_hora") or local.get("ambiguo"):
        return local
    if usar_ia is False:
        return local
    if usar_ia is None:
        try:
            from flow_lexa import ajustes
            usar_ia = ajustes.gcal_parser_ia()
        except Exception:
            usar_ia = False
    if not usar_ia:
        return local
    return _parse_ia(texto, ahora, local)


_RE_REC_INI = re.compile(
    r"^(?:recordame|recordá|recorda|acordate|avisame|avisá|avisa)"
    r"(?:\s+de)?\s+",
    re.I,
)
_RE_PRIO = re.compile(
    r"\b(?:prioridad\s+)?(urgente|alta|media|baja|normal|p[123])\b",
    re.I,
)
_RE_HASH = re.compile(
    r"(?:^|(?<=\s))#([A-Za-zÁÉÍÓÚÜÑáéíóúüñ][\wÁÉÍÓÚÜÑáéíóúüñ-]{0,40})",
)
_RE_RESP = re.compile(
    r"\b(?:responsable|para)\s+"
    r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ][\wÁÉÍÓÚÜÑáéíóúüñ.'-]{0,40})",
    re.I,
)


def _prioridad_de(texto):
    m = _RE_PRIO.search(texto or "")
    if not m:
        return "p2", texto or ""
    raw = m.group(1).lower()
    if raw in ("urgente", "alta", "p1"):
        prio = "p1"
    elif raw in ("baja", "p3"):
        prio = "p3"
    else:
        prio = "p2"
    resto = (texto[:m.start()] + " " + texto[m.end():]).strip()
    resto = re.sub(r"\s+", " ", resto)
    return prio, resto


def _proyecto_de(texto):
    m = _RE_HASH.search(texto or "")
    if not m:
        return "", texto or ""
    nom = m.group(1).strip()
    resto = (texto[:m.start()] + " " + texto[m.end():]).strip()
    resto = re.sub(r"\s+", " ", resto)
    return nom, resto


def _responsable_de(texto):
    m = _RE_RESP.search(texto or "")
    if not m:
        return "", texto or ""
    nom = m.group(1).strip(" .,;:")
    if nom.lower() in ("el", "la", "los", "las", "un", "una"):
        return "", texto or ""
    resto = (texto[:m.start()] + " " + texto[m.end():]).strip()
    resto = re.sub(r"\s+", " ", resto)
    return nom[0].upper() + nom[1:] if nom else "", resto


def parse_linea(texto, ahora=None):
    """Tarea o recordatorio desde una línea en español.

    Devuelve dict: tipo ('tarea'|'recordatorio'), texto, inicio, fin,
    responsable, prioridad, recordar_min, falta_hora, aviso, ok.
    """
    ahora = _tz(ahora)
    bruto = _norm(texto)
    if not bruto:
        from flow_lexa import textos as tx
        return {
            "ok": False, "tipo": "tarea", "texto": "", "inicio": None,
            "fin": None, "responsable": "", "prioridad": "p2",
            "recordar_min": None, "falta_hora": False, "aviso": tx.PARSE_NO,
            "todo_el_dia": False, "proyecto": "", "rrule": "", "rrule_texto": "",
        }
    es_rec = bool(_RE_REC_INI.match(bruto))
    if re.search(r"\bantes\b", bruto, re.I) and re.search(
        r"\b(avisame|recordame|recordá|recorda)\b", bruto, re.I
    ):
        limpio = bruto
        es_rec = False
    else:
        limpio = _RE_REC_INI.sub("", bruto) if es_rec else bruto
    proyecto, limpio = _proyecto_de(limpio)
    prio, limpio = _prioridad_de(limpio)
    resp, limpio = _responsable_de(limpio)
    from flow_lexa import recurrencia
    rrule, rrule_txt, limpio = recurrencia.extraer(limpio)
    ev = parse_evento(limpio, ahora=ahora, usar_ia=False)
    titulo = ev.get("titulo") or _limpiar_titulo(limpio)
    if titulo.lower().startswith("de "):
        titulo = _capitalizar(titulo[3:])
    if titulo in ("Evento",):
        titulo = _capitalizar(limpio) if limpio else ""
    rel_min = False
    info = _extraer(limpio)
    if info.get("rel") and info["rel"][0] in ("min", "horas"):
        rel_min = True
        es_rec = True
    tipo = "recordatorio" if es_rec else "tarea"
    ok = bool(titulo) and titulo != "Evento"
    if tipo == "recordatorio" and ev.get("inicio") is None and not ev.get("ok"):
        ok = False
    if tipo == "tarea" and not titulo:
        ok = False
    aviso = ev.get("aviso") or ""
    if not ok and not aviso:
        from flow_lexa import textos as tx
        aviso = tx.PARSE_NO
    inicio = ev.get("inicio")
    if inicio is None and rrule:
        hora = None
        if info.get("hora"):
            hinfo = info["hora"]
            hora = (_ajustar_12h(hinfo[0], hinfo[2], ahora), hinfo[1])
        prim = recurrencia.primera(rrule, ahora=ahora, hora=hora)
        if prim is not None:
            inicio = prim
            ok = True
    return {
        "ok": bool(ok or (titulo and titulo != "Evento")),
        "tipo": tipo,
        "texto": titulo if titulo not in ("Evento", "") else _capitalizar(limpio),
        "inicio": inicio,
        "fin": ev.get("fin"),
        "responsable": resp,
        "prioridad": prio,
        "recordar_min": ev.get("recordar_min"),
        "falta_hora": bool(ev.get("falta_hora")) and not rel_min and not rrule,
        "aviso": aviso,
        "todo_el_dia": bool(ev.get("todo_el_dia")),
        "ambiguo": bool(ev.get("ambiguo")),
        "relativo": rel_min,
        "proyecto": proyecto,
        "rrule": rrule,
        "rrule_texto": rrule_txt,
    }


def chips_de(p, ahora=None):
    """Chips editables: fecha, hora, responsable, prioridad."""
    ahora = _tz(ahora)
    ini = p.get("inicio") if p else None
    fecha = ""
    hora = ""
    if ini is not None:
        fecha = ini.strftime("%Y-%m-%d")
        if not p.get("todo_el_dia") and not p.get("falta_hora"):
            hora = ini.strftime("%H:%M")
    rec = ""
    if (p or {}).get("sin_aviso"):
        rec = ""
    elif (p or {}).get("recordar_min"):
        from flow_lexa import textos as tx
        n = int(p["recordar_min"])
        if n % 60 == 0 and n >= 60:
            rec = tx.CHIP_H_ANTES.format(n=n // 60)
        else:
            rec = tx.CHIP_MIN_ANTES.format(n=n)
    elif hora:
        from flow_lexa import textos as tx
        rec = tx.CHIP_A_LA_HORA
    return {
        "fecha": fecha,
        "hora": hora,
        "responsable": (p or {}).get("responsable") or "",
        "prioridad": (p or {}).get("prioridad") or "p2",
        "texto": (p or {}).get("texto") or "",
        "tipo": (p or {}).get("tipo") or "tarea",
        "proyecto": (p or {}).get("proyecto") or "",
        "recurrencia": (p or {}).get("rrule_texto") or "",
        "recordatorio": rec,
    }


def como_humano(p):
    """Una línea: 'Teléfono con el dentista · mañana 10:00–11:00'."""
    if not p:
        return ""
    tit = p.get("titulo") or tx.EVENTO
    if p.get("ambiguo"):
        return f"{tit} · {p.get('aviso') or tx.HACE_FALTA_ACLARAR}"
    if p.get("falta_hora"):
        ini = p.get("inicio")
        dia = ""
        if ini is not None:
            dia = " " + ini.strftime("%d/%m")
        return f"{tit} · {tx.PARSE_HORA}{dia}"
    ini = p.get("inicio")
    if ini is None:
        return tit
    if p.get("todo_el_dia"):
        return f"{tit} · {tx.TODO_EL_DIA_MIN} {ini.strftime('%d/%m')}"
    hora = ini.strftime("%H:%M")
    fin = p.get("fin")
    extra = f"–{fin.strftime('%H:%M')}" if fin is not None else ""
    lugar = (" · " + p["lugar"]) if p.get("lugar") else ""
    return f"{tit} · {tx.fecha_dia(ini)} {hora}{extra}{lugar}"
