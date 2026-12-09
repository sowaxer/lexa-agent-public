"""Título desde un .ics local. Sin red, sin credenciales."""
import datetime
import os
import re
from pathlib import Path

MAX_DIST_S = 3 * 3600


def ruta_ics():
    bruto = (os.environ.get("FLOW_LEXA_ICS") or "").strip()
    if not bruto:
        from flow_lexa import ajustes
        bruto = (ajustes.leer("ics_path") or "").strip()
    if not bruto:
        return None
    if "://" in bruto:
        scheme = bruto.split("://", 1)[0].lower()
        if scheme in ("http", "https", "webcal", "ftp", "sftp"):
            return None
    return Path(bruto).expanduser()


def _desplegar(texto):
    texto = (texto or "").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for line in texto.split("\n"):
        if line.startswith(" ") or line.startswith("\t"):
            if out:
                out[-1] += line[1:]
            continue
        out.append(line)
    return out


def _params(nombre):
    partes = nombre.split(";")
    clave = partes[0].upper()
    p = {}
    for x in partes[1:]:
        if "=" in x:
            k, v = x.split("=", 1)
            p[k.upper()] = v.strip().strip('"')
    return clave, p


def _unescape(s):
    return (s or "").replace("\\n", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()


def _tzinfo(tzid):
    """ZoneInfo del TZID, o None si falta o no se conoce."""
    if not tzid:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(tzid)
    except Exception:
        return None


def _con_zona(naive, tzid):
    """Hora de pared `naive` en su TZID; sin zona, en la local DE ESA FECHA (el offset de enero no es el de julio)."""
    tz = _tzinfo(tzid)
    return naive.replace(tzinfo=tz) if tz is not None else naive.astimezone()


def _parse_dt(valor, params):
    valor = (valor or "").strip()
    if not valor:
        return None
    if params.get("VALUE", "").upper() == "DATE" or ("T" not in valor and len(valor) >= 8):
        try:
            d = datetime.datetime.strptime(valor[:8], "%Y%m%d")
        except ValueError:
            return None
        return _con_zona(d, params.get("TZID"))
    utc = valor.endswith("Z")
    bruto = valor[:-1] if utc else valor
    dt = None
    if len(bruto) >= 15:
        try:
            dt = datetime.datetime.strptime(bruto[:15], "%Y%m%dT%H%M%S")
        except ValueError:
            dt = None
    if dt is None and len(bruto) >= 13:
        try:
            dt = datetime.datetime.strptime(bruto[:13], "%Y%m%dT%H%M")
        except ValueError:
            dt = None
    if dt is None:
        return None
    if utc:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    else:
        dt = _con_zona(dt, params.get("TZID"))
    return dt


def _parse_duration(valor):
    """PT1H30M / P1DT2H → timedelta. 0 si no se entiende."""
    s = (valor or "").strip().upper()
    if not s.startswith("P"):
        return datetime.timedelta(0)
    dias = horas = mins = segs = 0
    m = re.match(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$", s)
    if not m:
        return datetime.timedelta(hours=1)
    dias = int(m.group(1) or 0)
    horas = int(m.group(2) or 0)
    mins = int(m.group(3) or 0)
    segs = int(m.group(4) or 0)
    return datetime.timedelta(days=dias, hours=horas, minutes=mins, seconds=segs)


def _es_fecha(valor, params):
    if (params.get("VALUE") or "").upper() == "DATE":
        return True
    v = (valor or "").strip()
    return "T" not in v and len(v) >= 8 and v[:8].isdigit()


def _parse_exdates(valor, params):
    out = []
    for pedazo in (valor or "").split(","):
        dt = _parse_dt(pedazo.strip(), params)
        if dt is not None:
            out.append(dt)
    return out


def parsear_ics(texto):
    """Lista de {titulo, start, end, lugar, enlace, uid, rrule, exdates, todo_el_dia}."""
    eventos = []
    cur = None
    for line in _desplegar(texto):
        if not line:
            continue
        if ":" not in line:
            continue
        izq, der = line.split(":", 1)
        clave, params = _params(izq)
        if clave == "BEGIN" and der.strip().upper() == "VEVENT":
            cur = {
                "titulo": "", "start": None, "end": None, "duration": None,
                "lugar": "", "enlace": "", "uid": "", "rrule": "",
                "exdates": [], "todo_el_dia": False,
            }
            continue
        if clave == "END" and der.strip().upper() == "VEVENT":
            if cur and cur.get("start"):
                if cur["end"] is None:
                    if cur.get("todo_el_dia"):
                        cur["end"] = cur["start"] + datetime.timedelta(days=1)
                    else:
                        dur = cur.get("duration") or datetime.timedelta(hours=1)
                        cur["end"] = cur["start"] + dur
                eventos.append({
                    "titulo": cur["titulo"] or "Evento",
                    "start": cur["start"],
                    "end": cur["end"],
                    "lugar": cur.get("lugar") or "",
                    "enlace": cur.get("enlace") or "",
                    "uid": cur.get("uid") or "",
                    "rrule": cur.get("rrule") or "",
                    "exdates": list(cur.get("exdates") or []),
                    "todo_el_dia": bool(cur.get("todo_el_dia")),
                })
            cur = None
            continue
        if cur is None:
            continue
        if clave == "SUMMARY":
            cur["titulo"] = _unescape(der)
        elif clave == "DTSTART":
            cur["start"] = _parse_dt(der, params)
            cur["todo_el_dia"] = _es_fecha(der, params)
        elif clave == "DTEND":
            cur["end"] = _parse_dt(der, params)
        elif clave == "DURATION":
            cur["duration"] = _parse_duration(der)
        elif clave == "LOCATION":
            cur["lugar"] = _unescape(der)
        elif clave == "URL":
            cur["enlace"] = _unescape(der)
        elif clave == "UID":
            cur["uid"] = _unescape(der)
        elif clave == "RRULE":
            cur["rrule"] = der.strip()
        elif clave == "EXDATE":
            cur["exdates"].extend(_parse_exdates(der, params))
    return eventos


def _como_dt(cuando):
    if isinstance(cuando, datetime.datetime):
        dt = cuando
    else:
        s = str(cuando or "").strip()
        if not s:
            return None
        try:
            dt = datetime.datetime.fromisoformat(s)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


def _dist(t, start, end):
    if start <= t <= end:
        return 0.0
    if t < start:
        return (start - t).total_seconds()
    return (t - end).total_seconds()


def elegir(eventos, cuando, max_dist=MAX_DIST_S):
    """Evento en curso o el más cercano. None si está más lejos que max_dist."""
    t = _como_dt(cuando)
    if t is None or not eventos:
        return None
    mejor = None
    mejor_d = None
    for e in eventos:
        start, end = e.get("start"), e.get("end")
        if start is None:
            continue
        if end is None:
            end = start + datetime.timedelta(hours=1)
        try:
            start = start.astimezone(t.tzinfo)
            end = end.astimezone(t.tzinfo)
        except Exception:
            pass
        d = _dist(t, start, end)
        if mejor is None or d < mejor_d or (d == mejor_d and start > mejor["start"]):
            mejor, mejor_d = e, d
    if mejor is None or mejor_d is None or mejor_d > max_dist:
        return None
    return mejor


_DIAS_ICS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
MAX_OCURRENCIAS = 400


def _parse_rrule(s):
    out = {}
    for part in (s or "").split(";"):
        part = part.strip()
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        out[k.strip().upper()] = v.strip()
    return out


def _parse_until(valor, tz):
    if not valor:
        return None
    v = valor.strip()
    params = {}
    if "T" not in v:
        params["VALUE"] = "DATE"
    dt = _parse_dt(v, params)
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    if "T" not in v:
        dt = dt.replace(hour=23, minute=59, second=59)
    return dt


def _add_months(dt, n):
    import calendar
    m0 = dt.month - 1 + int(n)
    y = dt.year + m0 // 12
    m = m0 % 12 + 1
    last = calendar.monthrange(y, m)[1]
    return dt.replace(year=y, month=m, day=min(dt.day, last))


def _clave_ex(dt, todo_el_dia):
    if dt is None:
        return ""
    if todo_el_dia:
        return dt.date().isoformat()
    try:
        u = dt.astimezone(datetime.timezone.utc)
    except Exception:
        u = dt
    return u.strftime("%Y%m%dT%H%M")


def _exset(exdates, todo_el_dia):
    return {_clave_ex(d, todo_el_dia) for d in (exdates or []) if d is not None}


def _bydays(bruto):
    out = []
    for p in (bruto or "").split(","):
        p = p.strip().upper()
        if len(p) >= 2 and p[-2:] in _DIAS_ICS:
            out.append(_DIAS_ICS[p[-2:]])
    return out


def _siguiente_freq(cur, freq, interval):
    if freq == "DAILY":
        return cur + datetime.timedelta(days=interval)
    if freq == "WEEKLY":
        return cur + datetime.timedelta(weeks=interval)
    if freq == "MONTHLY":
        return _add_months(cur, interval)
    return None


def expandir_evento(ev, desde, hasta, max_n=MAX_OCURRENCIAS):
    """Ocurrencias de un VEVENT (RRULE diario/semanal/mensual + EXDATE) entre desde y hasta."""
    start = ev.get("start")
    if start is None:
        return []
    end = ev.get("end")
    dur = (end - start) if end is not None else datetime.timedelta(hours=1)
    if dur.total_seconds() < 0:
        dur = datetime.timedelta(hours=1)
    todo = bool(ev.get("todo_el_dia"))
    base = {
        "titulo": ev.get("titulo") or "Evento",
        "lugar": ev.get("lugar") or "",
        "enlace": ev.get("enlace") or "",
        "uid": ev.get("uid") or "",
        "todo_el_dia": todo,
        "fuente": ev.get("fuente") or "",
    }
    rrule = (ev.get("rrule") or "").strip()
    if not rrule:
        fin = start + dur
        if fin > desde and start < hasta:
            d = dict(base)
            d["start"], d["end"] = start, fin
            return [d]
        return []

    r = _parse_rrule(rrule)
    freq = (r.get("FREQ") or "").upper()
    if freq not in ("DAILY", "WEEKLY", "MONTHLY"):
        fin = start + dur
        d = dict(base)
        d["start"], d["end"] = start, fin
        return [d] if fin > desde and start < hasta else []

    try:
        interval = max(1, int(r.get("INTERVAL") or 1))
    except (TypeError, ValueError):
        interval = 1
    try:
        count = int(r.get("COUNT") or 0)
    except (TypeError, ValueError):
        count = 0
    until = _parse_until(r.get("UNTIL"), start.tzinfo)
    excl = _exset(ev.get("exdates"), todo)
    dias = _bydays(r.get("BYDAY"))
    out = []
    n = 0
    tope = count if count > 0 else max_n

    if freq == "WEEKLY" and dias:
        ancla = start.date()
        dia = ancla
        fin_fecha = hasta.date() + datetime.timedelta(days=1)
        while dia <= fin_fecha and n < max_n and len(out) < max_n:
            delta = (dia - ancla).days
            semana_ok = (delta // 7) % interval == 0
            if semana_ok and dia.weekday() in dias:
                cand = datetime.datetime.combine(dia, start.timetz())
                if cand.tzinfo is None:
                    cand = cand.replace(tzinfo=start.tzinfo)
                n += 1
                if count and n > count:
                    break
                if until is not None and cand > until:
                    break
                if cand >= start and _clave_ex(cand, todo) not in excl:
                    fin = cand + dur
                    if fin > desde and cand < hasta:
                        d = dict(base)
                        d["start"], d["end"] = cand, fin
                        out.append(d)
            dia += datetime.timedelta(days=1)
        return out

    cur = start
    while cur is not None and n < max_n:
        n += 1
        if count and n > count:
            break
        if until is not None and cur > until:
            break
        if cur > hasta and n > 1:
            break
        if _clave_ex(cur, todo) not in excl:
            fin = cur + dur
            if fin > desde and cur < hasta and cur >= start:
                d = dict(base)
                d["start"], d["end"] = cur, fin
                out.append(d)
        cur = _siguiente_freq(cur, freq, interval)
        if cur is None:
            break
        if n >= tope and count:
            break
    return out


def ocurrencias(eventos, desde, hasta, max_n=MAX_OCURRENCIAS):
    """Expande RRULE de una lista de VEVENT entre desde y hasta."""
    t0 = _como_dt(desde)
    t1 = _como_dt(hasta)
    if t0 is None or t1 is None:
        return []
    if t1 < t0:
        t0, t1 = t1, t0
    out = []
    for ev in eventos or []:
        out.extend(expandir_evento(ev, t0, t1, max_n=max_n))
    out.sort(key=lambda e: (e.get("start") or datetime.datetime.min.replace(
        tzinfo=datetime.timezone.utc), e.get("titulo") or ""))
    return out


def leer_ics(path=None, texto_ics=None):
    """Lee el .ics local (FLOW_LEXA_ICS / ajustes). [] si no hay archivo."""
    if texto_ics is None:
        ruta = path or ruta_ics()
        if ruta is None:
            return []
        try:
            if not Path(ruta).is_file():
                return []
            texto_ics = Path(ruta).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
    return parsear_ics(texto_ics)


def titulo_para(cuando, texto_ics=None, path=None):
    """Título del evento en curso o más cercano. None si no hay .ics / evento."""
    t = _como_dt(cuando)
    if t is None:
        return None
    eventos = leer_ics(path=path, texto_ics=texto_ics)
    if not eventos:
        return None
    ventana = ocurrencias(
        eventos,
        t - datetime.timedelta(days=2),
        t + datetime.timedelta(days=400),
    )
    ev = elegir(ventana, t)
    if ev is None:
        return None
    titulo = " ".join(str(ev.get("titulo") or "").split())
    return titulo or None
