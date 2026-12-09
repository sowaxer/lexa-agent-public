"""Agenda local: .ics, URL secreta de Google Calendar, agenda.json. Sin loguear secretos."""
import datetime
import json
import os
import stat
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from flow_lexa import calendario, io_atomico
from flow_lexa.paths import data_dir, exigir_escritura_ok, hoy as fecha_hoy
from flow_lexa import textos as tx

HOSTS_DEFAULT = ("calendar.google.com", "outlook.live.com", "outlook.office365.com", "outlook.office.com")
# iCloud reparte los calendarios públicos en pNN-caldav.icloud.com: se acepta cualquier subdominio.
SUFIJOS_DEFAULT = (".icloud.com",)
TIMEOUT_S = 10
CACHE_MAX_S = 30 * 60
MAX_ICS_BYTES = 2 * 1024 * 1024

_bajar = None  # inyectable en tests


def ics_url_path():
    env = os.environ.get("FLOW_LEXA_ICS_URL_FILE")
    if env:
        return Path(env)
    return data_dir() / "ics.url"


def cache_ics_path():
    env = os.environ.get("FLOW_LEXA_ICS_CACHE")
    if env:
        return Path(env)
    return data_dir() / "ics-cache.ics"


def agenda_json_path():
    env = os.environ.get("FLOW_LEXA_AGENDA_JSON")
    if env:
        return Path(env)
    return data_dir() / "agenda.json"


def _chmod(path, modo):
    try:
        os.chmod(path, modo)
    except OSError:
        pass


def _escribir_600(path, texto):
    path = Path(path)
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _chmod(path.parent, 0o700)
    with io_atomico.bloqueo(path):
        io_atomico.escribir_unico(path, texto if texto is not None else "", 0o600)
    return path


def leer_url_secreta(path=None):
    """URL iCal secreta. Nunca loguear el valor."""
    env = (os.environ.get("FLOW_LEXA_ICS_URL") or "").strip()
    if env:
        return env
    p = Path(path) if path else ics_url_path()
    try:
        if not p.is_file():
            return ""
        modo = stat.S_IMODE(p.stat().st_mode)
        if modo & 0o077:
            try:
                os.chmod(p, 0o600)
            except OSError:
                pass
        return p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def normalizar_url(url):
    """webcal:// (lo que dan Apple y Outlook) es https:// con otro nombre."""
    u = (url or "").strip()
    if u.lower().startswith("webcal://"):
        u = "https://" + u[len("webcal://"):]
    return u


def guardar_url_secreta(url, path=None):
    url = normalizar_url(url)
    p = Path(path) if path else ics_url_path()
    if not url:
        try:
            if p.is_file():
                exigir_escritura_ok(p)
                p.unlink()
        except OSError:
            pass
        return ""
    _escribir_600(p, url)
    return url


def hosts_permitidos(path=None):
    from flow_lexa import ajustes
    bruto = (os.environ.get("FLOW_LEXA_ICS_HOSTS") or "").strip()
    if not bruto:
        bruto = (ajustes.leer("ics_hosts", path=path) or "").strip()
    extra = []
    for h in bruto.replace(";", ",").split(","):
        h = h.strip().lower().rstrip(".")
        if h and "://" not in h and "/" not in h and " " not in h:
            extra.append(h)
    return tuple(dict.fromkeys(list(HOSTS_DEFAULT) + extra))


def url_permitida(url, extra_hosts=None):
    """https + calendar.google.com (o hosts de Ajustes). En tests: http localhost."""
    from flow_lexa.paths import es_test
    u = normalizar_url(url)
    if not u:
        return False
    try:
        p = urlparse(u)
    except Exception:
        return False
    host = (p.hostname or "").lower().rstrip(".")
    if not host:
        return False
    scheme = (p.scheme or "").lower()
    if scheme == "https":
        permitidos = set(extra_hosts or hosts_permitidos())
        permitidos.update(HOSTS_DEFAULT)
        return host in permitidos or any(host.endswith(suf) for suf in SUFIJOS_DEFAULT)
    if es_test() and scheme == "http" and host in ("127.0.0.1", "localhost", "::1"):
        return True
    return False


class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
    def __init__(self, extra_hosts=None):
        super().__init__()
        self._hosts = extra_hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not url_permitida(newurl, extra_hosts=self._hosts):
            raise urllib.error.URLError("redirect bloqueado")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def bajar_ics(url, timeout=TIMEOUT_S, extra_hosts=None):
    """Descarga el .ics. Nunca incluye la URL en el error. None si falla."""
    if _bajar is not None:
        return _bajar(url)
    if not url_permitida(url, extra_hosts=extra_hosts):
        return None
    url = normalizar_url(url)
    try:
        opener = urllib.request.build_opener(_RedirectSeguro(extra_hosts))
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "flow-lexa", "Accept": "text/calendar, text/plain, */*"},
        )
        with opener.open(req, timeout=float(timeout)) as resp:
            final = resp.geturl() if hasattr(resp, "geturl") else url
            if final and not url_permitida(final, extra_hosts=extra_hosts):
                return None
            data = resp.read(MAX_ICS_BYTES + 1)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError):
        return None
    except Exception:
        return None
    if not data or len(data) > MAX_ICS_BYTES:
        return None
    try:
        texto = data.decode("utf-8", errors="replace")
    except Exception:
        return None
    if "BEGIN:VCALENDAR" not in texto.upper() and "BEGIN:VEVENT" not in texto.upper():
        return None
    return texto


def leer_cache():
    p = cache_ics_path()
    try:
        if not p.is_file():
            return ""
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def guardar_cache(texto):
    if not texto:
        return None
    try:
        return _escribir_600(cache_ics_path(), texto)
    except (OSError, RuntimeError):
        return None


def _mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return 0.0


def refrescar_url(forzar=False, ahora=None, extra_hosts=None):
    """Baja la URL secreta si hace falta. Usa cache si no hay red. No loguea la URL."""
    url = leer_url_secreta()
    if not url:
        return leer_cache()
    cache_p = cache_ics_path()
    if not forzar and cache_p.is_file():
        age = datetime.datetime.now().timestamp() - _mtime(cache_p)
        if 0 <= age < CACHE_MAX_S:
            return leer_cache()
    texto = bajar_ics(url, extra_hosts=extra_hosts)
    if texto:
        guardar_cache(texto)
        return texto
    return leer_cache()


def _parse_iso(s, todo_el_dia=False):
    s = str(s or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        if len(s) >= 10 and s[4] == "-" and s[7] == "-":
            try:
                d = datetime.date.fromisoformat(s[:10])
            except ValueError:
                return None
            dt = datetime.datetime(d.year, d.month, d.day)
            todo_el_dia = True
        else:
            return None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt, todo_el_dia


def leer_agenda_json(path=None):
    """[{titulo, inicio, fin, lugar, enlace}] ISO 8601. [] si no hay o está roto."""
    p = Path(path) if path else agenda_json_path()
    try:
        bruto = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError, TypeError):
        return []
    if isinstance(bruto, dict):
        items = bruto.get("eventos") or bruto.get("items") or bruto.get("agenda") or []
    elif isinstance(bruto, list):
        items = bruto
    else:
        return []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        titulo = " ".join(str(it.get("titulo") or it.get("title") or "").split())
        if not titulo:
            continue
        ini = _parse_iso(it.get("inicio") or it.get("start") or it.get("dtstart"))
        if ini is None:
            continue
        start, todo = ini
        fin = _parse_iso(it.get("fin") or it.get("end") or it.get("dtend"), todo_el_dia=todo)
        if fin is None:
            end = start + (datetime.timedelta(days=1) if todo else datetime.timedelta(hours=1))
        else:
            end = fin[0]
        out.append({
            "titulo": titulo,
            "start": start,
            "end": end,
            "lugar": str(it.get("lugar") or it.get("location") or "").strip(),
            "enlace": str(it.get("enlace") or it.get("url") or it.get("link") or "").strip(),
            "uid": str(it.get("uid") or "").strip(),
            "rrule": "",
            "exdates": [],
            "todo_el_dia": bool(it.get("todo_el_dia") or todo),
            "fuente": "json",
        })
    return out


def _clave_dedup(ev):
    start = ev.get("start")
    if isinstance(start, datetime.datetime):
        s = start.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M")
    else:
        s = str(start or "")[:16]
    tit = " ".join(str(ev.get("titulo") or "").lower().split())
    return (tit, s)


def unir(listas):
    """Une listas de eventos sin duplicados (mismo título + minuto de inicio)."""
    out = []
    vistos = set()
    for lista in listas:
        for ev in lista or []:
            k = _clave_dedup(ev)
            if k in vistos:
                continue
            vistos.add(k)
            out.append(ev)
    out.sort(key=lambda e: (e.get("start") or datetime.datetime.min.replace(
        tzinfo=datetime.timezone.utc), e.get("titulo") or ""))
    return out


def eventos_fuentes(texto_url=None, texto_local=None, json_path=None):
    """Plantillas (sin expandir RRULE) de las tres fuentes."""
    local = calendario.leer_ics(texto_ics=texto_local)
    for e in local:
        e["fuente"] = e.get("fuente") or "ics"
    remoto = calendario.parsear_ics(texto_url) if texto_url else []
    if not texto_url:
        cache = leer_cache()
        if cache:
            remoto = calendario.parsear_ics(cache)
    for e in remoto:
        e["fuente"] = e.get("fuente") or "url"
    js = leer_agenda_json(path=json_path)
    return local, remoto, js


def eventos(desde=None, hasta=None, ahora=None, refrescar=False):
    """Ocurrencias unidas entre desde y hasta (defecto: hoy y 14 días)."""
    ahora = ahora or datetime.datetime.now().astimezone()
    if ahora.tzinfo is None:
        ahora = ahora.astimezone()
    if desde is None:
        d0 = fecha_hoy()
        desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
    else:
        desde = calendario._como_dt(desde) or ahora
    if hasta is None:
        hasta = desde + datetime.timedelta(days=14)
    else:
        hasta = calendario._como_dt(hasta) or (desde + datetime.timedelta(days=14))
    texto_url = refrescar_url(forzar=True) if refrescar else None
    local, remoto, js = eventos_fuentes(texto_url=texto_url)
    expandido = []
    for grupo in (local, remoto, js):
        expandido.append(calendario.ocurrencias(grupo, desde, hasta))
    gcal_evs = []
    try:
        from flow_lexa import gcal
        if gcal.logueado():
            gcal_evs = gcal.eventos_rango(desde, hasta, refrescar=bool(refrescar))
    except Exception:
        gcal_evs = []
    return unir(expandido + [gcal_evs])


def conectado():
    """Hay alguna fuente de agenda (iCal, archivo o Google)."""
    if leer_url_secreta():
        return True
    try:
        from flow_lexa import ajustes
        if (ajustes.leer("ics_path") or "").strip():
            return True
    except Exception:
        pass
    try:
        from flow_lexa import gcal
        if gcal.logueado():
            return True
    except Exception:
        pass
    return False


def probar_url(url):
    """(ok, mensaje, n). No loguea la URL."""
    from flow_lexa import textos as tx
    u = (url or "").strip()
    if not u:
        return False, tx.CAL_PROBAR_MAL, 0
    if not url_permitida(u):
        return False, tx.CAL_PROBAR_HOST, 0
    texto = bajar_ics(u)
    if not texto:
        return False, tx.CAL_PROBAR_MAL, 0
    try:
        evs = calendario.parsear_ics(texto)
    except Exception:
        return False, tx.CAL_PROBAR_MAL, 0
    n = len(evs or [])
    try:
        guardar_url_secreta(u)
        guardar_cache(texto)
    except Exception:
        pass
    if n <= 0:
        return True, tx.CAL_PROBAR_VACIO, 0
    return True, tx.CAL_PROBAR_OK.format(n=n), n


def eventos_hoy(ahora=None, refrescar=False):
    ahora = ahora or datetime.datetime.now().astimezone()
    if ahora.tzinfo is None:
        ahora = ahora.astimezone()
    d0 = ahora.date()
    desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
    hasta = desde + datetime.timedelta(days=1)
    return eventos(desde=desde, hasta=hasta, ahora=ahora, refrescar=refrescar)


def en_cuanto(start, ahora=None, end=None):
    """'en 25 min' / 'ahora' / 'todo el día'."""
    ahora = ahora or datetime.datetime.now().astimezone()
    if start is None:
        return ""
    try:
        start = start.astimezone(ahora.tzinfo)
    except Exception:
        pass
    if end is not None:
        try:
            end = end.astimezone(ahora.tzinfo)
        except Exception:
            pass
        if start <= ahora < end:
            return "ahora"
    delta = (start - ahora).total_seconds()
    if delta < 0:
        return tx.PASO
    mins = int(round(delta / 60.0))
    if mins <= 0:
        return tx.EN_UN_MOMENTO
    if mins == 1:
        return tx.EN_1_MIN
    if mins < 60:
        return tx.EN_N_MIN.format(n=mins)
    horas, rest = divmod(mins, 60)
    if rest == 0:
        if horas == 1:
            return tx.EN_1_H
        return tx.EN_N_H.format(n=horas)
    if horas < 24:
        return tx.EN_H_MIN.format(h=horas, m=rest)
    dias = horas // 24
    if dias == 1:
        return tx.MANANA_MIN
    return tx.EN_N_DIAS.format(n=dias)
