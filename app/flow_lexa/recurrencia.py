"""Reglas de repetición para tareas. Sin IA. Formato RRULE acotado + texto humano."""
import calendar
import datetime
import re
import unicodedata

from flow_lexa.util import con_zona

DIAS = {
    "lunes": 0, "martes": 1, "miercoles": 2, "miércoles": 2,
    "jueves": 3, "viernes": 4, "sabado": 5, "sábado": 5, "domingo": 6,
}
DOW_RRULE = {0: "MO", 1: "TU", 2: "WE", 3: "TH", 4: "FR", 5: "SA", 6: "SU"}
RRULE_DOW = {v: k for k, v in DOW_RRULE.items()}
DIAS_NOM = (
    "lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo",
)
_NUM_PAL = {
    "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
}
_RE_ESP = re.compile(r"\s+")


def _strip_acentos(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _norm(s):
    return _RE_ESP.sub(" ", str(s or "").replace("\n", " ").strip())

_RE_DIA = (
    r"lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo"
)


def _tz(ahora):
    if ahora is None:
        ahora = datetime.datetime.now().astimezone()
    if isinstance(ahora, datetime.date) and not isinstance(ahora, datetime.datetime):
        ahora = datetime.datetime(ahora.year, ahora.month, ahora.day, 9, 0).astimezone()
    if ahora.tzinfo is None:
        ahora = ahora.astimezone()
    return ahora


def _entero_pal(s):
    s = _strip_acentos(str(s or "").strip().lower())
    if s.isdigit():
        return int(s)
    return _NUM_PAL.get(s)


def parse_rrule(s):
    """FREQ=WEEKLY;INTERVAL=1;BYDAY=MO,TH → dict. Vacío si no hay regla."""
    bruto = str(s or "").strip()
    if not bruto:
        return {}
    partes = {}
    for bit in bruto.split(";"):
        if "=" not in bit:
            continue
        k, v = bit.split("=", 1)
        partes[k.strip().upper()] = v.strip()
    freq = (partes.get("FREQ") or "").upper()
    if freq not in ("DAILY", "WEEKLY", "MONTHLY"):
        return {}
    try:
        interval = max(1, int(partes.get("INTERVAL") or 1))
    except (TypeError, ValueError):
        interval = 1
    out = {"freq": freq.lower(), "interval": interval}
    byday = partes.get("BYDAY") or ""
    if byday:
        dias = []
        for d in byday.split(","):
            d = d.strip().upper()
            if d in RRULE_DOW:
                dias.append(RRULE_DOW[d])
        if dias:
            out["byweekday"] = tuple(sorted(set(dias)))
    bymd = partes.get("BYMONTHDAY")
    if bymd is not None and str(bymd).strip() != "":
        try:
            out["bymonthday"] = int(bymd)
        except (TypeError, ValueError):
            pass
    return out


def a_rrule(regla):
    if not regla:
        return ""
    if isinstance(regla, str):
        return regla.strip()
    freq = (regla.get("freq") or "").upper()
    if freq not in ("DAILY", "WEEKLY", "MONTHLY"):
        return ""
    bits = [f"FREQ={freq}", f"INTERVAL={int(regla.get('interval') or 1)}"]
    wd = regla.get("byweekday")
    if wd:
        bits.append("BYDAY=" + ",".join(DOW_RRULE[int(d)] for d in wd))
    if "bymonthday" in regla and regla["bymonthday"] is not None:
        bits.append(f"BYMONTHDAY={int(regla['bymonthday'])}")
    return ";".join(bits)


def texto_humano(regla):
    d = parse_rrule(regla) if isinstance(regla, str) else dict(regla or {})
    if not d:
        return ""
    freq = d.get("freq")
    n = int(d.get("interval") or 1)
    if freq == "daily":
        if n == 1:
            return "todos los días"
        return f"cada {n} días"
    if freq == "weekly":
        dias = [DIAS_NOM[i] for i in (d.get("byweekday") or ()) if 0 <= i <= 6]
        if n == 1 and dias:
            if len(dias) == 1:
                return f"todos los {dias[0]}"
            if len(dias) == 2:
                return f"todos los {dias[0]} y {dias[1]}"
            return "todos los " + ", ".join(dias[:-1]) + " y " + dias[-1]
        if n == 1:
            return "cada semana"
        if n == 2:
            return "cada 2 semanas"
        return f"cada {n} semanas"
    if freq == "monthly":
        day = d.get("bymonthday")
        if day == -1:
            return "fin de mes"
        if day:
            return f"cada {day} del mes"
        return "cada mes"
    return ""


def extraer(texto):
    """Saca la regla del texto. Devuelve (rrule, texto_humano, resto)."""
    original = texto or ""
    low = original
    spans = []
    regla = {}

    def mark(m):
        spans.append((m.start(), m.end()))
        return m

    # fin de mes
    for m in re.finditer(r"\b(?:a\s+)?fin\s+de\s+mes\b|\búltimo\s+d[ií]a\s+del\s+mes\b", low, re.I):
        mark(m)
        regla = {"freq": "monthly", "interval": 1, "bymonthday": -1}

    if not regla:
        m = re.search(
            r"\b(?:cada|el)\s+(\d{1,2}|primero|último|ultimo)\s+(?:del\s+mes|de\s+cada\s+mes)\b",
            low, re.I,
        )
        if m:
            mark(m)
            g = _strip_acentos(m.group(1).lower())
            if g in ("ultimo",):
                day = -1
            elif g in ("primero",):
                day = 1
            else:
                day = int(g)
            regla = {"freq": "monthly", "interval": 1, "bymonthday": day}

    if not regla:
        m = re.search(r"\bel\s+(\d{1,2})\s+de\s+cada\s+mes\b", low, re.I)
        if m:
            mark(m)
            regla = {"freq": "monthly", "interval": 1, "bymonthday": int(m.group(1))}

    if not regla:
        m = re.search(r"\bcada\s+mes\b", low, re.I)
        if m:
            mark(m)
            regla = {"freq": "monthly", "interval": 1}

    if not regla:
        m = re.search(
            r"\bcada\s+(\d+|un|una|dos|tres|cuatro)\s+semanas?\b",
            low, re.I,
        )
        if m:
            mark(m)
            n = _entero_pal(m.group(1)) or 1
            regla = {"freq": "weekly", "interval": n}

    if not regla:
        m = re.search(r"\bcada\s+semana\b|\bsemanal(?:mente)?\b", low, re.I)
        if m:
            mark(m)
            regla = {"freq": "weekly", "interval": 1}

    if not regla:
        m = re.search(
            r"\bcada\s+(\d+|un|una|dos|tres)\s+d[ií]as?\b|\btodos\s+los\s+d[ií]as\b",
            low, re.I,
        )
        if m:
            mark(m)
            if "todos" in m.group(0).lower():
                n = 1
            else:
                n = _entero_pal(m.group(1)) or 1
            regla = {"freq": "daily", "interval": n}

    if not regla:
        m = re.search(
            rf"\b(?:todos\s+los|los|cada)\s+({_RE_DIA})"
            rf"((?:\s*(?:,|y)\s*(?:los\s+)?(?:{_RE_DIA}))*)\b",
            low, re.I,
        )
        if m:
            mark(m)
            nombres = re.findall(_RE_DIA, m.group(0), flags=re.I)
            wds = []
            for nom in nombres:
                k = _strip_acentos(nom.lower())
                if k in DIAS:
                    wds.append(DIAS[k])
            if wds:
                regla = {"freq": "weekly", "interval": 1, "byweekday": tuple(sorted(set(wds)))}

    if not regla:
        return "", "", original

    chars = list(original)
    for a, z in spans:
        a = max(0, min(a, len(chars)))
        z = max(a, min(z, len(chars)))
        for i in range(a, z):
            chars[i] = " "
    resto = _norm("".join(chars))
    rrule = a_rrule(regla)
    return rrule, texto_humano(regla), resto


def _con_hora(dia, plantilla):
    if isinstance(plantilla, datetime.datetime):
        naive = datetime.datetime(
            dia.year, dia.month, dia.day,
            plantilla.hour, plantilla.minute, plantilla.second,
        )
        return con_zona(naive, plantilla.tzinfo)
    return datetime.datetime(dia.year, dia.month, dia.day, 9, 0).astimezone()


def _date_of(v):
    if v is None:
        return None
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, datetime.date):
        return v
    s = str(v).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        try:
            return datetime.date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def _add_months(d, n, day):
    y = d.year
    m = d.month + int(n)
    while m > 12:
        m -= 12
        y += 1
    while m < 1:
        m += 12
        y -= 1
    last = calendar.monthrange(y, m)[1]
    if day == -1:
        dd = last
    else:
        dd = min(max(1, int(day)), last)
    return datetime.date(y, m, dd)


def _avanzar(desde, regla):
    """Siguiente ocurrencia estrictamente después de `desde` (date o datetime)."""
    d = parse_rrule(regla) if isinstance(regla, str) else dict(regla or {})
    if not d:
        return None
    plantilla = desde if isinstance(desde, datetime.datetime) else None
    base = _date_of(desde)
    if base is None:
        return None
    freq = d.get("freq")
    n = int(d.get("interval") or 1)
    if freq == "daily":
        nxt = base + datetime.timedelta(days=n)
        return _con_hora(nxt, plantilla) if plantilla else nxt
    if freq == "weekly":
        wds = list(d.get("byweekday") or [])
        if not wds:
            nxt = base + datetime.timedelta(days=7 * n)
            return _con_hora(nxt, plantilla) if plantilla else nxt
        # buscar el próximo weekday de la lista, después de base
        for i in range(1, 8 * max(1, n) + 8):
            cand = base + datetime.timedelta(days=i)
            if cand.weekday() not in wds:
                continue
            if n <= 1:
                return _con_hora(cand, plantilla) if plantilla else cand
            # interval > 1: contar semanas desde la fecha original
            delta_w = (cand - base).days // 7
            if delta_w % n == 0 or cand.weekday() != base.weekday():
                # para varios weekdays con interval 1 ya salimos arriba
                # con interval 2 y un solo weekday: cada 2 semanas ese día
                if len(wds) == 1:
                    if ((cand - base).days % (7 * n)) == 0:
                        return _con_hora(cand, plantilla) if plantilla else cand
                    continue
                if cand.weekday() == wds[0] and ((cand - base).days // 7) % n != 0:
                    continue
                return _con_hora(cand, plantilla) if plantilla else cand
        return None
    if freq == "monthly":
        day = d.get("bymonthday")
        if day is None:
            day = base.day
        nxt = _add_months(base, n, day)
        if nxt <= base:
            nxt = _add_months(base, n + 1, day)
        return _con_hora(nxt, plantilla) if plantilla else nxt
    return None


def fijar_dia_mes(regla, vencimiento):
    """«Cada mes» sin día: fija BYMONTHDAY con el día de la tarea (-1 si era fin de mes),
    así 31-ene → 28-feb → 31-mar en vez de quedarse en 28. Otras reglas, intactas."""
    d = parse_rrule(regla) if isinstance(regla, str) else dict(regla or {})
    if not d or d.get("freq") != "monthly" or d.get("bymonthday") is not None:
        return d
    base = _date_of(vencimiento)
    if base is None:
        return d
    ultimo = calendar.monthrange(base.year, base.month)[1]
    d["bymonthday"] = -1 if (base.day == ultimo and base.day >= 28) else base.day
    return d


def siguiente(vencimiento, regla, ahora=None):
    """Próxima fecha desde el vencimiento, saltando las ya pasadas respecto de `ahora`."""
    ahora = _tz(ahora)
    d = parse_rrule(regla) if isinstance(regla, str) else dict(regla or {})
    if not d:
        return None
    d = fijar_dia_mes(d, vencimiento)
    plantilla = vencimiento if isinstance(vencimiento, datetime.datetime) else None
    if plantilla is None and isinstance(ahora, datetime.datetime):
        # conservar hora si el vencimiento era solo fecha
        s = str(vencimiento or "")
        if "T" in s or (len(s) > 10 and " " in s):
            try:
                plantilla = datetime.datetime.fromisoformat(s.replace(" ", "T"))
            except ValueError:
                plantilla = None
    cur = vencimiento
    if isinstance(cur, str):
        try:
            if "T" in cur or len(cur) > 10:
                cur = datetime.datetime.fromisoformat(cur.replace(" ", "T"))
            else:
                cur = datetime.date.fromisoformat(cur[:10])
        except ValueError:
            cur = _date_of(cur)
    if cur is None:
        cur = ahora
    # comparar contra ahora: si la ocurrencia es datetime, usar datetime; si es date, comparar fechas
    limite = ahora
    for _ in range(400):
        nxt = _avanzar(cur, d)
        if nxt is None:
            return None
        if isinstance(nxt, datetime.datetime):
            if nxt.tzinfo is None:
                nxt = con_zona(nxt, ahora.tzinfo)
            if nxt > limite:
                return nxt
        else:
            if nxt >= limite.date():
                return nxt
        cur = nxt
    return None


def primera(regla, ahora=None, hora=None):
    """Primera ocurrencia a partir de ahora (hoy si calza y no pasó)."""
    ahora = _tz(ahora)
    d = parse_rrule(regla) if isinstance(regla, str) else dict(regla or {})
    if not d:
        return None
    plantilla = ahora
    if hora is not None:
        h, mi = hora[0], hora[1] if len(hora) > 1 else 0
        plantilla = ahora.replace(hour=int(h), minute=int(mi), second=0, microsecond=0)
    freq = d.get("freq")
    # candidato = hoy (con hora) si hoy calza
    hoy_d = ahora.date()
    cand = None
    if freq == "daily":
        cand = _con_hora(hoy_d, plantilla)
    elif freq == "weekly":
        wds = list(d.get("byweekday") or [hoy_d.weekday()])
        if hoy_d.weekday() in wds:
            cand = _con_hora(hoy_d, plantilla)
        else:
            for i in range(1, 8):
                dia = hoy_d + datetime.timedelta(days=i)
                if dia.weekday() in wds:
                    cand = _con_hora(dia, plantilla)
                    break
    elif freq == "monthly":
        day = d.get("bymonthday")
        if day == -1:
            last = calendar.monthrange(hoy_d.year, hoy_d.month)[1]
            dia = datetime.date(hoy_d.year, hoy_d.month, last)
            if dia < hoy_d:
                dia = _add_months(hoy_d, 1, -1)
            cand = _con_hora(dia, plantilla)
        else:
            day = int(day or hoy_d.day)
            last = calendar.monthrange(hoy_d.year, hoy_d.month)[1]
            if day <= last and day >= hoy_d.day:
                cand = _con_hora(datetime.date(hoy_d.year, hoy_d.month, day), plantilla)
            else:
                cand = _con_hora(_add_months(hoy_d, 1, day), plantilla)
    if cand is None:
        return siguiente(ahora, d, ahora=ahora)
    if isinstance(cand, datetime.datetime) and cand <= ahora:
        return siguiente(cand, d, ahora=ahora) or cand
    return cand
