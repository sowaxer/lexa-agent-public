"""Google Calendar: OAuth de escritorio (PKCE S256) + Calendar v3.

Sin dependencias nuevas (urllib, http.server, hashlib, secrets).
Fuente de verdad = Google. La app solo cachea. Nunca loguea secretos.
"""
import datetime
import hashlib
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from flow_lexa.cal_parse import como_humano, parse_evento, parsear_duracion_cli
from flow_lexa.io_atomico import escribir_atomico
from flow_lexa.paths import es_test, exigir_escritura_ok, gcal_dir
from flow_lexa.store import conectar
from flow_lexa import textos as tx

SCOPE = (
    "https://www.googleapis.com/auth/calendar.events "
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly"
)
AUTH_DEFAULT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_DEFAULT = "https://oauth2.googleapis.com/token"
REVOKE_DEFAULT = "https://oauth2.googleapis.com/revoke"
API_DEFAULT = "https://www.googleapis.com"
UA = "flow-lexa"
TIMEOUT_S = 20
SOURCE = "flow-lexa"

_abrir = None
_http = None


class GcalError(Exception):
    def __init__(self, clave, mensaje):
        super().__init__(mensaje)
        self.clave = clave
        self.mensaje = mensaje
        self.codigo = None  # HTTP status cuando se conoce


def set_abrir(fn):
    global _abrir
    _abrir = fn


def set_http(fn):
    global _http
    _http = fn


def _urls():
    return {
        "auth": (os.environ.get("FLOW_LEXA_GCAL_AUTH_URL") or AUTH_DEFAULT).rstrip("/"),
        "token": (os.environ.get("FLOW_LEXA_GCAL_TOKEN_URL") or TOKEN_DEFAULT).rstrip("/"),
        "revoke": (os.environ.get("FLOW_LEXA_GCAL_REVOKE_URL") or REVOKE_DEFAULT).rstrip("/"),
        "api": (os.environ.get("FLOW_LEXA_GCAL_API_URL") or API_DEFAULT).rstrip("/"),
    }


def dir_gcal():
    d = gcal_dir()
    exigir_escritura_ok(d / "x")
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def client_path():
    return dir_gcal() / "client.json"


def tokens_path():
    return dir_gcal() / "tokens.json"


def _escribir_json(path, obj):
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    escribir_atomico(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n", backup=False, modo=0o600)


def _leer_json(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    return d if isinstance(d, dict) else None


def guardar_client(client_id, client_secret):
    cid = str(client_id or "").strip()
    sec = str(client_secret or "").strip()
    if not cid or not sec:
        from flow_lexa import textos as tx
        raise GcalError("client", tx.CAL_CLIENT_FALTA)
    _escribir_json(client_path(), {"client_id": cid, "client_secret": sec})
    return True


def leer_client():
    cid = (os.environ.get("GCAL_CLIENT_ID") or os.environ.get("LEXA_GCAL_CLIENT_ID") or "").strip()
    sec = (os.environ.get("GCAL_CLIENT_SECRET") or os.environ.get("LEXA_GCAL_CLIENT_SECRET") or "").strip()
    if cid and sec:
        return {"client_id": cid, "client_secret": sec}
    d = _leer_json(client_path()) or {}
    cid = str(d.get("client_id") or "").strip()
    sec = str(d.get("client_secret") or "").strip()
    if not cid or not sec:
        return None
    return {"client_id": cid, "client_secret": sec}


def _marcar_permiso_ok():
    from flow_lexa import ajustes
    ajustes.guardar("gcal_revocado", "0")
    ajustes.guardar("gcal_offline", "0")


def _guardar_tokens(d):
    out = {
        "access_token": str(d.get("access_token") or ""),
        "refresh_token": str(d.get("refresh_token") or ""),
        "token_type": str(d.get("token_type") or "Bearer"),
        "expira": str(d.get("expira") or ""),
        "cuenta": str(d.get("cuenta") or ""),
    }
    viejo = _leer_json(tokens_path()) or {}
    if not out["refresh_token"]:
        out["refresh_token"] = str(viejo.get("refresh_token") or "")
    if not out["cuenta"]:
        out["cuenta"] = str(viejo.get("cuenta") or "")
    _escribir_json(tokens_path(), out)
    return out


def leer_tokens():
    return _leer_json(tokens_path())


def _borrar_archivo(path):
    p = Path(path)
    try:
        if p.is_file():
            exigir_escritura_ok(p)
            p.unlink()
    except OSError:
        pass


def logueado():
    t = leer_tokens() or {}
    return bool(t.get("refresh_token") or t.get("access_token"))


def _ahora():
    env = os.environ.get("FLOW_LEXA_AHORA")
    if env:
        try:
            dt = datetime.datetime.fromisoformat(env)
            if dt.tzinfo is None:
                dt = dt.astimezone()
            return dt
        except ValueError:
            pass
    return datetime.datetime.now().astimezone()


def _pkce():
    verifier = secrets.token_urlsafe(64)
    if len(verifier) > 128:
        verifier = verifier[:128]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64_url(digest)
    return verifier, challenge


def base64_url(data):
    import base64
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _error_http(exc, code=None, body=None):
    if isinstance(exc, urllib.error.URLError) and not isinstance(exc, urllib.error.HTTPError):
        return GcalError("internet", tx.GCAL_SIN_INTERNET)
    if isinstance(exc, (TimeoutError, socket.timeout, OSError)) and not isinstance(exc, urllib.error.HTTPError):
        return GcalError("internet", tx.GCAL_SIN_INTERNET)
    c = code
    txt = ""
    if isinstance(exc, urllib.error.HTTPError):
        c = exc.code
        try:
            txt = exc.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            txt = ""
    if body:
        txt = str(body)[:400]
    low = (txt or "").lower()
    if c in (401,) or "invalid_grant" in low:   # el permiso venció: reintentar no sirve
        return GcalError("revocado", tx.GCAL_REVOCADO)
    if c == 429 or "ratelimit" in low or "quota" in low or "usagelimits" in low:
        return GcalError("cuota", tx.GCAL_CUOTA)
    if c == 403:
        if "ratelimit" in low or "quota" in low:
            return GcalError("cuota", tx.GCAL_CUOTA)
        return GcalError(
            "permiso",
            tx.GCAL_PERMISO,
        )
    err = GcalError("otro", tx.GCAL_NO_RESPONDIO)
    err.codigo = c
    return err


def _request(method, url, data=None, headers=None, timeout=TIMEOUT_S, form=False):
    if _http is not None:
        return _http(method, url, data=data, headers=headers)
    hdrs = {"User-Agent": UA}
    hdrs.update(headers or {})
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif isinstance(data, (bytes, bytearray)):
            body = data
        else:
            body = json.dumps(data).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
            bruto = resp.read()
            code = getattr(resp, "status", None) or resp.getcode()
    except urllib.error.HTTPError as e:
        raise _error_http(e, code=e.code)
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as e:
        raise _error_http(e)
    if not bruto:
        return {}, code
    try:
        return json.loads(bruto.decode("utf-8")), code
    except (ValueError, UnicodeDecodeError):
        return {"raw": bruto.decode("utf-8", errors="replace")}, code


def _abrir_url(url):
    if _abrir is not None:
        return _abrir(url)
    if es_test() and not os.environ.get("FLOW_LEXA_GCAL_ABRIR"):
        return False
    import webbrowser
    try:
        webbrowser.open(url, new=1, autoraise=True)
        return True
    except Exception:
        return False


class _Loopback(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        code = (q.get("code") or [None])[0]
        err = (q.get("error") or [None])[0]
        if code or err:  # /favicon.ico y similares no pisan lo ya recibido
            self.server.auth_code = code
            self.server.auth_error = err
            self.server.auth_state = (q.get("state") or [None])[0]
        ok = bool(code) and not err
        html = (
            "<!doctype html><meta charset=utf-8><title>Lexa</title>"
            "<body style='font-family:sans-serif;padding:2rem'>"
            "<p>Ya podés cerrar esta ventana.</p></body>"
            if ok else
            "<!doctype html><meta charset=utf-8><title>Lexa</title>"
            "<body style='font-family:sans-serif;padding:2rem'>"
            "<p>No se pudo entrar. Cerrá y probá de nuevo.</p></body>"
        )
        b = html.encode("utf-8")
        self.send_response(200 if ok else 400)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *_a):
        return


def login(timeout=180):
    """Abre el navegador, recibe el código en loopback, guarda refresh_token."""
    from flow_lexa import textos as tx
    client = leer_client()
    if not client:
        from flow_lexa import textos as tx
        raise GcalError("client", tx.CAL_CLIENT_FALTA)
    code_env = (os.environ.get("FLOW_LEXA_GCAL_CODE") or "").strip()
    verifier, challenge = _pkce()
    state = secrets.token_urlsafe(16)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Loopback)
    httpd.auth_code = None
    httpd.auth_error = None
    httpd.auth_state = None
    port = httpd.server_address[1]
    redirect = f"http://127.0.0.1:{port}"
    urls = _urls()
    params = {
        "client_id": client["client_id"],
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": SCOPE.strip(),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    auth_url = urls["auth"] + "?" + urllib.parse.urlencode(params)
    if code_env:
        try:
            httpd.server_close()
        except Exception:
            pass
        tok = intercambiar_codigo(code_env, verifier, redirect)
        cuenta = _cuenta_desde_api(tok)
        tok["cuenta"] = cuenta
        _guardar_tokens(tok)
        _marcar_permiso_ok()
        return estado()
    httpd.timeout = 1.0
    limite = time.monotonic() + float(timeout)
    stop = threading.Event()

    def _atender():
        # Un GET /favicon.ico o un pedido sin state no deben consumir el turno: seguir hasta code/error válidos.
        while not stop.is_set() and time.monotonic() < limite:
            httpd.handle_request()
            if httpd.auth_error or (httpd.auth_code and httpd.auth_state == state):
                return

    th = threading.Thread(target=_atender, daemon=True)
    th.start()
    _abrir_url(auth_url)
    th.join(timeout=float(timeout) + 2.0)
    stop.set()
    try:
        httpd.server_close()
    except Exception:
        pass
    if httpd.auth_error:
        raise GcalError("login", tx.GCAL_CANCELO)
    if not httpd.auth_code:
        raise GcalError("login", tx.GCAL_SIN_CODIGO)
    if httpd.auth_state != state:
        raise GcalError("login", tx.GCAL_OAUTH_ESTADO)
    tok = intercambiar_codigo(httpd.auth_code, verifier, redirect)
    cuenta = _cuenta_desde_api(tok)
    tok["cuenta"] = cuenta
    _guardar_tokens(tok)
    _marcar_permiso_ok()
    return estado()


def intercambiar_codigo(code, verifier, redirect):
    client = leer_client()
    if not client:
        from flow_lexa import textos as tx
        raise GcalError("client", tx.CAL_CLIENT_FALTA)
    urls = _urls()
    data = {
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "code": code,
        "code_verifier": verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect,
    }
    r, _c = _request("POST", urls["token"], data=data, form=True)
    if not r.get("access_token"):
        from flow_lexa import textos as tx
        raise GcalError("login", tx.CAL_LOGIN_MAL)
    exp = _ahora() + datetime.timedelta(seconds=int(r.get("expires_in") or 3600) - 30)
    return {
        "access_token": r.get("access_token"),
        "refresh_token": r.get("refresh_token") or "",
        "token_type": r.get("token_type") or "Bearer",
        "expira": exp.isoformat(),
        "cuenta": "",
    }


def _refrescar():
    client = leer_client()
    tok = leer_tokens() or {}
    if not client or not tok.get("refresh_token"):
        raise GcalError("login", tx.GCAL_NO_CUENTA)
    urls = _urls()
    data = {
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "refresh_token": tok["refresh_token"],
        "grant_type": "refresh_token",
    }
    from flow_lexa import ajustes
    try:
        r, _c = _request("POST", urls["token"], data=data, form=True)
    except GcalError as e:
        if e.clave == "revocado":
            ajustes.guardar("gcal_revocado", "1")
        raise
    if not r.get("access_token"):
        raise GcalError("revocado", tx.GCAL_REVOCADO)
    exp = _ahora() + datetime.timedelta(seconds=int(r.get("expires_in") or 3600) - 30)
    tok["access_token"] = r["access_token"]
    tok["expira"] = exp.isoformat()
    if r.get("refresh_token"):
        tok["refresh_token"] = r["refresh_token"]
    _guardar_tokens(tok)
    ajustes.guardar("gcal_revocado", "0")
    return tok


def access_token():
    tok = leer_tokens() or {}
    if not tok.get("access_token") and not tok.get("refresh_token"):
        raise GcalError("login", tx.GCAL_NO_CUENTA)
    exp = tok.get("expira") or ""
    ok = False
    if exp:
        try:
            dt = datetime.datetime.fromisoformat(exp)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=_ahora().tzinfo)
            ok = dt > _ahora() + datetime.timedelta(seconds=20)
        except ValueError:
            ok = False
    if tok.get("access_token") and ok:
        return tok["access_token"]
    return _refrescar()["access_token"]


def _auth_headers():
    return {"Authorization": "Bearer " + access_token()}


def api(method, path, query=None, body=None):
    urls = _urls()
    url = urls["api"] + path
    if query:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(query, doseq=True)
    try:
        r, code = _request(method, url, data=body, headers=_auth_headers())
        return r
    except GcalError as e:
        if e.clave == "revocado" and (leer_tokens() or {}).get("refresh_token"):
            _refrescar()
            r, code = _request(method, url, data=body, headers=_auth_headers())
            return r
        raise


def logout():
    tok = leer_tokens() or {}
    token = tok.get("refresh_token") or tok.get("access_token") or ""
    if token:
        urls = _urls()
        try:
            _request("POST", urls["revoke"], data={"token": token}, form=True)
        except GcalError:
            pass
        except Exception:
            pass
    _borrar_archivo(tokens_path())
    with conectar() as conn:
        conn.execute("DELETE FROM gcal_eventos")
        conn.execute("DELETE FROM gcal_undo")
        conn.execute("DELETE FROM gcal_avisos")
        conn.commit()
    return True


def _cuenta_desde_api(tok=None):
    if tok and tok.get("access_token"):
        prev = leer_tokens()
        mezcla = dict(prev or {})
        mezcla.update(tok)
        _guardar_tokens(mezcla)
    try:
        r = api("GET", "/calendar/v3/users/me/calendarList", query={"maxResults": 50})
    except GcalError:
        return (tok or leer_tokens() or {}).get("cuenta") or ""
    for it in r.get("items") or []:
        if it.get("primary"):
            return str(it.get("id") or it.get("summary") or "")
    items = r.get("items") or []
    if items:
        return str(items[0].get("id") or "")
    return ""


def listar_calendarios(refrescar=True):
    """[{id, resumen, primario, acceso}]. Cache en ajustes si falla la red."""
    from flow_lexa import ajustes
    cache_key = "gcal_calendarios_lista"
    if not logueado():
        return []
    items = []
    try:
        if refrescar:
            r = api("GET", "/calendar/v3/users/me/calendarList", query={"minAccessRole": "reader"})
            for it in r.get("items") or []:
                items.append({
                    "id": str(it.get("id") or ""),
                    "resumen": str(it.get("summaryOverride") or it.get("summary") or it.get("id") or ""),
                    "primario": bool(it.get("primary")),
                    "acceso": str(it.get("accessRole") or ""),
                })
            ajustes.guardar(cache_key, json.dumps(items, ensure_ascii=False))
    except GcalError:
        items = []
    if not items:
        bruto = ajustes.leer(cache_key) or "[]"
        try:
            items = json.loads(bruto)
        except (ValueError, TypeError):
            items = []
    if not isinstance(items, list):
        items = []
    return [x for x in items if isinstance(x, dict) and x.get("id")]


def calendarios_elegidos(path=None):
    from flow_lexa import ajustes
    bruto = ajustes.leer("gcal_calendarios", path=path) or "[]"
    try:
        ids = json.loads(bruto)
    except (ValueError, TypeError):
        ids = []
    if not isinstance(ids, list):
        ids = []
    ids = [str(x) for x in ids if str(x).strip()]
    if ids:
        return ids
    return ["primary"]


def set_calendarios_elegidos(ids, path=None):
    from flow_lexa import ajustes
    limpio = [str(x).strip() for x in (ids or []) if str(x).strip()]
    if not limpio:
        limpio = ["primary"]
    ajustes.guardar("gcal_calendarios", json.dumps(limpio, ensure_ascii=False), path=path)
    esc = calendario_escritura(path=path)
    if esc not in limpio and esc != "primary":
        ajustes.guardar("gcal_escritura", limpio[0], path=path)
    return limpio


def calendario_escritura(path=None):
    from flow_lexa import ajustes
    v = (ajustes.leer("gcal_escritura", path=path) or "primary").strip() or "primary"
    eleg = calendarios_elegidos(path=path)
    if v in eleg or v == "primary":
        return v
    return eleg[0] if eleg else "primary"


def set_calendario_escritura(cid, path=None):
    from flow_lexa import ajustes
    cid = str(cid or "primary").strip() or "primary"
    ajustes.guardar("gcal_escritura", cid, path=path)
    return cid


def _iso(dt):
    if dt is None:
        return ""
    if isinstance(dt, datetime.datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_ahora().tzinfo)
        return dt.isoformat()
    return str(dt)


def _parse_dt(s, todo=False):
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
            tz = _ahora().tzinfo
            return datetime.datetime(d.year, d.month, d.day, tzinfo=tz)
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_ahora().tzinfo)
    return dt


def _de_google(item, calendar_id):
    start = item.get("start") or {}
    end = item.get("end") or {}
    todo = "date" in start and "dateTime" not in start
    inicio = _parse_dt(start.get("dateTime") or start.get("date"), todo)
    fin = _parse_dt(end.get("dateTime") or end.get("date"), todo)
    priv = ((item.get("extendedProperties") or {}).get("private") or {})
    rec = None
    reminders = item.get("reminders") or {}
    for ov in reminders.get("overrides") or []:
        if str(ov.get("method") or "") in ("popup", "email"):
            try:
                rec = int(ov.get("minutes"))
            except (TypeError, ValueError):
                rec = None
            break
    return {
        "id": str(item.get("id") or ""),
        "calendar_id": calendar_id,
        "titulo": str(item.get("summary") or "Evento"),
        "start": inicio,
        "end": fin,
        "lugar": str(item.get("location") or ""),
        "descripcion": str(item.get("description") or ""),
        "enlace": str(item.get("htmlLink") or ""),
        "todo_el_dia": bool(todo),
        "source": str(priv.get("source") or ""),
        "recordar_min": rec,
        "uid": str(item.get("id") or ""),
        "fuente": "gcal",
        "raw": item,
    }


def _tz_iana():
    """Nombre IANA de la zona local (America/New_York). Google rechaza 'EDT' o 'UTC-04:00'."""
    try:
        from zoneinfo import ZoneInfo
        cand = [os.environ.get("TZ", "").lstrip(":")]
        real = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in real:
            cand.append(real.split("zoneinfo/", 1)[1])
        zn = datetime.datetime.now().astimezone().tzinfo
        cand.append(getattr(zn, "key", ""))
        for c in cand:
            if c and "/" in c:
                ZoneInfo(c)
                return c
    except Exception:
        pass
    return "America/New_York"


def _a_google(titulo, inicio, fin, lugar="", descripcion="", todo=False, recordar_min=None, tz=None):
    tz = tz or _tz_iana()
    body = {
        "summary": titulo,
        "extendedProperties": {"private": {"source": SOURCE}},
    }
    if lugar:
        body["location"] = lugar
    if descripcion:
        body["description"] = descripcion
    if todo:
        d0 = inicio.date() if hasattr(inicio, "date") else datetime.date.fromisoformat(str(inicio)[:10])
        d1 = fin.date() if fin is not None and hasattr(fin, "date") else d0 + datetime.timedelta(days=1)
        body["start"] = {"date": d0.isoformat()}
        body["end"] = {"date": d1.isoformat()}
    else:
        body["start"] = {"dateTime": _iso(inicio), "timeZone": tz}
        body["end"] = {"dateTime": _iso(fin or (inicio + datetime.timedelta(hours=1))), "timeZone": tz}
    if recordar_min is not None:
        body["reminders"] = {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": int(recordar_min)}],
        }
    return body


def _guardar_cache(evs, calendar_id=None, desde=None, hasta=None):
    ahora = _ahora().isoformat()
    with conectar() as conn:
        if calendar_id and desde is not None and hasta is not None:
            # Solo el rango sincronizado: ver otro mes no borra el resto de la caché.
            conn.execute(
                "DELETE FROM gcal_eventos WHERE calendar_id = ? AND inicio < ? AND fin > ?",
                (calendar_id, _iso(hasta), _iso(desde)),
            )
        elif calendar_id:
            conn.execute("DELETE FROM gcal_eventos WHERE calendar_id = ?", (calendar_id,))
        for e in evs:
            conn.execute(
                "INSERT OR REPLACE INTO gcal_eventos "
                "(id, calendar_id, titulo, inicio, fin, lugar, descripcion, enlace, "
                "todo_el_dia, source, recordar_min, raw, actualizado) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    e.get("id") or "",
                    e.get("calendar_id") or calendar_id or "",
                    e.get("titulo") or "",
                    _iso(e.get("start")),
                    _iso(e.get("end")),
                    e.get("lugar") or "",
                    e.get("descripcion") or "",
                    e.get("enlace") or "",
                    1 if e.get("todo_el_dia") else 0,
                    e.get("source") or "",
                    e.get("recordar_min"),
                    json.dumps(e.get("raw") or {}, ensure_ascii=False),
                    ahora,
                ),
            )
        conn.commit()


def _row_evento(r):
    return {
        "id": r["id"],
        "calendar_id": r["calendar_id"],
        "titulo": r["titulo"],
        "start": _parse_dt(r["inicio"]),
        "end": _parse_dt(r["fin"]),
        "lugar": r["lugar"] or "",
        "descripcion": r["descripcion"] or "",
        "enlace": r["enlace"] or "",
        "todo_el_dia": bool(r["todo_el_dia"]),
        "source": r["source"] or "",
        "recordar_min": r["recordar_min"],
        "uid": r["id"],
        "fuente": "gcal",
    }


def cache_eventos(desde=None, hasta=None, path=None):
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM gcal_eventos ORDER BY inicio, titulo"
        ).fetchall()
    out = [_row_evento(r) for r in rows]
    if desde is not None or hasta is not None:
        d0 = _parse_dt(desde) if not isinstance(desde, datetime.datetime) else desde
        d1 = _parse_dt(hasta) if not isinstance(hasta, datetime.datetime) else hasta
        fil = []
        for e in out:
            s, f = e.get("start"), e.get("end") or e.get("start")
            if s is None:
                continue
            if d1 is not None and s >= d1:
                continue
            if d0 is not None and f is not None and f <= d0:
                continue
            fil.append(e)
        return fil
    return out


def _permitido(calendar_id):
    cid = str(calendar_id or "")
    eleg = calendarios_elegidos()
    if cid in eleg:
        return True
    if cid == "primary" and ("primary" in eleg):
        return True
    return False


def sincronizar(desde=None, hasta=None, forzar=False):
    """Baja eventos de los calendarios elegidos. Offline → cache."""
    from flow_lexa import ajustes
    if not logueado():
        return cache_eventos(desde, hasta)
    ahora = _ahora()
    if desde is None:
        d0 = ahora.date() - datetime.timedelta(days=1)
        desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
    if hasta is None:
        hasta = desde + datetime.timedelta(days=16)
    if not isinstance(desde, datetime.datetime):
        desde = _parse_dt(desde) or ahora
    if not isinstance(hasta, datetime.datetime):
        hasta = _parse_dt(hasta) or (desde + datetime.timedelta(days=16))
    ultima = ajustes.leer("gcal_ultima_sync") or ""
    if not forzar and ultima:
        try:
            dt = datetime.datetime.fromisoformat(ultima)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=ahora.tzinfo)
            if (ahora - dt).total_seconds() < 120:
                return cache_eventos(desde, hasta)
        except ValueError:
            pass
    all_evs = []
    offline = False
    for cid in calendarios_elegidos():
        q = {
            "timeMin": _iso(desde),
            "timeMax": _iso(hasta),
            "singleEvents": "true",
            "orderBy": "startTime",
            "maxResults": 250,
        }
        items = []
        try:
            for _pag in range(40):  # tope de seguridad: 40 x 250 eventos
                r = api("GET", f"/calendar/v3/calendars/{urllib.parse.quote(cid, safe='')}/events", query=q)
                items.extend(r.get("items") or [])
                tok = r.get("nextPageToken")
                if not tok:
                    break
                q = dict(q, pageToken=tok)
        except GcalError as e:
            if e.clave == "internet":
                offline = True
                break
            raise
        evs = [_de_google(it, cid) for it in items if it.get("id")]
        _guardar_cache(evs, calendar_id=cid, desde=desde, hasta=hasta)
        all_evs.extend(evs)
    if not offline:
        ajustes.guardar("gcal_ultima_sync", ahora.isoformat())
        ajustes.guardar("gcal_offline", "0")
    else:
        ajustes.guardar("gcal_offline", "1")
        return cache_eventos(desde, hasta)
    return all_evs


def eventos_rango(desde=None, hasta=None, refrescar=False):
    if logueado() and refrescar:
        try:
            return sincronizar(desde, hasta, forzar=True)
        except GcalError as e:
            if e.clave == "internet":
                from flow_lexa import ajustes
                ajustes.guardar("gcal_offline", "1")
                return cache_eventos(desde, hasta)
            raise
    return cache_eventos(desde, hasta)


def obtener(eid, calendar_id=None, path=None):
    cid = calendar_id or calendario_escritura()
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT * FROM gcal_eventos WHERE id = ? AND calendar_id = ?",
            (str(eid), cid),
        ).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT * FROM gcal_eventos WHERE id = ?", (str(eid),)
            ).fetchone()
        return _row_evento(row) if row else None


def _push_undo(accion, event_id, calendar_id, previo):
    with conectar() as conn:
        conn.execute(
            "INSERT INTO gcal_undo (accion, event_id, calendar_id, previo, creado_en) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                accion, str(event_id), str(calendar_id),
                json.dumps(previo or {}, ensure_ascii=False, default=str),
                _ahora().isoformat(),
            ),
        )
        conn.commit()


def _ultimo_undo():
    with conectar() as conn:
        row = conn.execute(
            "SELECT * FROM gcal_undo ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def _pop_undo(uid):
    with conectar() as conn:
        conn.execute("DELETE FROM gcal_undo WHERE id = ?", (int(uid),))
        conn.commit()


def insertar(titulo, inicio, fin=None, lugar="", descripcion="", recordar_min=None,
             todo_el_dia=False, calendar_id=None, registrar_undo=True):
    cid = calendar_id or calendario_escritura()
    if not _permitido(cid):
        raise GcalError("permiso", tx.GCAL_NO_ELEGIDO)
    titulo = " ".join(str(titulo or "").split()) or "Evento"
    if not isinstance(inicio, datetime.datetime):
        inicio = _parse_dt(inicio)
    if inicio is None:
        raise GcalError("fecha", tx.GCAL_FALTA_INICIO)
    if fin is not None and not isinstance(fin, datetime.datetime):
        fin = _parse_dt(fin)
    if fin is None:
        fin = inicio + (datetime.timedelta(days=1) if todo_el_dia else datetime.timedelta(hours=1))
    body = _a_google(titulo, inicio, fin, lugar, descripcion, todo_el_dia, recordar_min)
    r = api("POST", f"/calendar/v3/calendars/{urllib.parse.quote(cid, safe='')}/events", body=body)
    ev = _de_google(r, cid)
    _guardar_cache_uno(ev)
    if registrar_undo:
        _push_undo("crear", ev["id"], cid, ev)
    return ev


def _guardar_cache_uno(e):
    with conectar() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO gcal_eventos "
            "(id, calendar_id, titulo, inicio, fin, lugar, descripcion, enlace, "
            "todo_el_dia, source, recordar_min, raw, actualizado) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                e.get("id") or "", e.get("calendar_id") or "",
                e.get("titulo") or "", _iso(e.get("start")), _iso(e.get("end")),
                e.get("lugar") or "", e.get("descripcion") or "",
                e.get("enlace") or "", 1 if e.get("todo_el_dia") else 0,
                e.get("source") or "", e.get("recordar_min"),
                json.dumps(e.get("raw") or {}, ensure_ascii=False, default=str),
                _ahora().isoformat(),
            ),
        )
        conn.commit()


def _borrar_cache_uno(eid, cid):
    with conectar() as conn:
        conn.execute(
            "DELETE FROM gcal_eventos WHERE id = ? AND calendar_id = ?",
            (str(eid), str(cid)),
        )
        conn.commit()


def patch(eid, calendar_id=None, titulo=None, inicio=None, fin=None, lugar=None,
          descripcion=None, recordar_min=None, todo_el_dia=None, registrar_undo=True):
    prev = obtener(eid, calendar_id)
    if prev is None and logueado():
        cid = calendar_id or calendario_escritura()
        r = api("GET", f"/calendar/v3/calendars/{urllib.parse.quote(cid, safe='')}/events/{urllib.parse.quote(str(eid), safe='')}")
        prev = _de_google(r, cid)
    if prev is None:
        raise GcalError("nohay", tx.GCAL_NO_EVENTO)
    cid = prev["calendar_id"]
    if not _permitido(cid):
        raise GcalError("permiso", tx.GCAL_NO_ELEGIDO)
    body = {}
    if titulo is not None:
        body["summary"] = titulo
    if lugar is not None:
        body["location"] = lugar
    if descripcion is not None:
        body["description"] = descripcion
    tz = _tz_iana()
    nuevo_ini = _parse_dt(inicio) if inicio is not None and not isinstance(inicio, datetime.datetime) else inicio
    nuevo_fin = _parse_dt(fin) if fin is not None and not isinstance(fin, datetime.datetime) else fin
    todo = prev["todo_el_dia"] if todo_el_dia is None else bool(todo_el_dia)
    if nuevo_ini is not None:
        if nuevo_fin is None and prev.get("start") and prev.get("end"):
            dur = prev["end"] - prev["start"]
            nuevo_fin = nuevo_ini + dur
        if todo:
            d0 = nuevo_ini.date()
            d1 = nuevo_fin.date() if nuevo_fin is not None else d0 + datetime.timedelta(days=1)
            body["start"] = {"date": d0.isoformat()}
            body["end"] = {"date": d1.isoformat()}
        else:
            body["start"] = {"dateTime": _iso(nuevo_ini), "timeZone": tz}
            body["end"] = {"dateTime": _iso(nuevo_fin or (nuevo_ini + datetime.timedelta(hours=1))), "timeZone": tz}
    if recordar_min is not None:
        body["reminders"] = {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": int(recordar_min)}],
        }
    r = api(
        "PATCH",
        f"/calendar/v3/calendars/{urllib.parse.quote(cid, safe='')}/events/{urllib.parse.quote(str(eid), safe='')}",
        body=body,
    )
    ev = _de_google(r, cid)
    _guardar_cache_uno(ev)
    if registrar_undo:
        _push_undo("editar", eid, cid, {
            "titulo": prev.get("titulo"), "start": _iso(prev.get("start")),
            "end": _iso(prev.get("end")), "lugar": prev.get("lugar"),
            "descripcion": prev.get("descripcion"), "todo_el_dia": prev.get("todo_el_dia"),
            "recordar_min": prev.get("recordar_min"),
        })
    return ev


def borrar(eid, calendar_id=None, confirmar=True, argv=None):
    if confirmar and not pedir_confirmacion(f"¿Borrar el evento {eid}?", argv=argv):
        return None
    prev = obtener(eid, calendar_id)
    cid = (prev or {}).get("calendar_id") or calendar_id or calendario_escritura()
    if not _permitido(cid):
        raise GcalError("permiso", tx.GCAL_NO_ELEGIDO)
    api(
        "DELETE",
        f"/calendar/v3/calendars/{urllib.parse.quote(cid, safe='')}/events/{urllib.parse.quote(str(eid), safe='')}",
    )
    if prev:
        _push_undo("borrar", eid, cid, {
            "titulo": prev.get("titulo"), "start": _iso(prev.get("start")),
            "end": _iso(prev.get("end")), "lugar": prev.get("lugar"),
            "descripcion": prev.get("descripcion"), "todo_el_dia": prev.get("todo_el_dia"),
            "recordar_min": prev.get("recordar_min"),
        })
    _borrar_cache_uno(eid, cid)
    return True


def mover(eid, inicio, calendar_id=None):
    prev = obtener(eid, calendar_id)
    return patch(eid, calendar_id=calendar_id, inicio=inicio)


def deshacer():
    u = _ultimo_undo()
    if not u:
        return None
    accion = u["accion"]
    eid = u["event_id"]
    cid = u["calendar_id"]
    try:
        previo = json.loads(u.get("previo") or "{}")
    except (ValueError, TypeError):
        previo = {}
    if accion == "crear":
        try:
            api(
                "DELETE",
                f"/calendar/v3/calendars/{urllib.parse.quote(cid, safe='')}/events/{urllib.parse.quote(str(eid), safe='')}",
            )
        except GcalError as e:
            # Ya no existe en Google (404/410): se puede olvidar. Otro error: sigue allá, no tocar nada.
            if e.codigo not in (404, 410):
                raise
        _borrar_cache_uno(eid, cid)
    elif accion in ("editar", "mover"):
        patch(
            eid, calendar_id=cid,
            titulo=previo.get("titulo"),
            inicio=previo.get("start"),
            fin=previo.get("end"),
            lugar=previo.get("lugar"),
            descripcion=previo.get("descripcion"),
            todo_el_dia=previo.get("todo_el_dia"),
            recordar_min=previo.get("recordar_min"),
            registrar_undo=False,
        )
        _pop_undo(u["id"])
        return obtener(eid, cid)
    elif accion == "borrar":
        ini = _parse_dt(previo.get("start"))
        fin = _parse_dt(previo.get("end"))
        ev = insertar(
            previo.get("titulo") or "Evento",
            ini, fin=fin, lugar=previo.get("lugar") or "",
            descripcion=previo.get("descripcion") or "",
            recordar_min=previo.get("recordar_min"),
            todo_el_dia=bool(previo.get("todo_el_dia")),
            calendar_id=cid,
            registrar_undo=False,
        )
        _pop_undo(u["id"])
        return ev
    _pop_undo(u["id"])
    return True


def buscar(texto, desde=None, hasta=None):
    q = " ".join(str(texto or "").lower().split())
    evs = eventos_rango(desde, hasta, refrescar=False)
    if not q:
        return evs
    out = []
    for e in evs:
        blob = " ".join([
            str(e.get("titulo") or ""),
            str(e.get("lugar") or ""),
            str(e.get("descripcion") or ""),
        ]).lower()
        if q in blob:
            out.append(e)
    return out


def estado():
    from flow_lexa import ajustes
    tok = leer_tokens() or {}
    offline = str(ajustes.leer("gcal_offline") or "0") in ("1", "true")
    revocado = str(ajustes.leer("gcal_revocado") or "0") == "1"
    return {
        "revocado": revocado,
        "logueado": logueado(),
        "cuenta": tok.get("cuenta") or "",
        "ultima_sync": ajustes.leer("gcal_ultima_sync") or "",
        "offline": offline,
        "client": bool(leer_client()),
    }


def frase_estado():
    from flow_lexa import textos as tx
    from flow_lexa import agenda
    e = estado()
    if not e["client"] and not e["logueado"]:
        if agenda.leer_url_secreta():
            return tx.CAL_ESTADO_ICAL
        from flow_lexa import ajustes
        if (ajustes.leer("ics_path") or "").strip():
            return tx.CAL_ESTADO_ARCHIVO
        return tx.CAL_ESTADO_SIN
    if not e["logueado"]:
        return tx.CAL_ESTADO_SIN_CUENTA
    cuenta = e["cuenta"] or "Google"
    if e["revocado"]:
        return tx.CAL_ESTADO_VENCIDO.format(cuenta=cuenta)
    if e["offline"]:
        return tx.CAL_ESTADO_OFFLINE.format(cuenta=cuenta)
    sync = e["ultima_sync"]
    if sync:
        try:
            dt = datetime.datetime.fromisoformat(sync)
            hora = dt.strftime("%H:%M")
        except ValueError:
            hora = sync
        return tx.CAL_ESTADO_SYNC.format(cuenta=cuenta, hora=hora)
    return tx.CAL_ESTADO_OK.format(cuenta=cuenta)


def pedir_confirmacion(pregunta, argv=None):
    argv = list(argv or [])
    if "--si" in argv or "-y" in argv or os.environ.get("FLOW_LEXA_SI") == "1":
        return True
    if es_test() and os.environ.get("FLOW_LEXA_TARJETA") != "1":
        return False
    usar_tarjeta = (
        os.environ.get("FLOW_LEXA_TARJETA") == "1"
        or not sys.stdin.isatty()
    )
    if usar_tarjeta:
        return _tarjeta_confirmar(pregunta)
    try:
        sys.stdout.write(pregunta + " [s/N] ")
        sys.stdout.flush()
        r = sys.stdin.readline()
    except Exception:
        return False
    return str(r or "").strip().lower() in ("s", "si", "sí", "y", "yes")


def voz_tarjeta_cmd():
    env = os.environ.get("FLOW_LEXA_VOZ_TARJETA")
    if env:
        return Path(env)
    return Path.home() / ".local" / "bin" / "voz-tarjeta"


def _tarjeta_confirmar(pregunta):
    from flow_lexa import recordatorios, textos as tx
    cmd = recordatorios.argv_tarjeta(
        "confirmar", tx.TITULO_PAGINA["calendario"], pregunta,
        si=tx.CAL_CONFIRMAR_SI, no=tx.CAL_CONFIRMAR_NO,
        id_tarjeta="gcal-ok", segundos=0,
    )
    r = recordatorios.lanzar_tarjeta(cmd, timeout=3600)
    return r is not None and r.returncode == 0


def _evento_json(e):
    start, end = e.get("start"), e.get("end")
    return {
        "id": e.get("id") or "",
        "calendar_id": e.get("calendar_id") or "",
        "titulo": e.get("titulo") or "",
        "inicio": start.isoformat() if hasattr(start, "isoformat") else str(start or ""),
        "fin": end.isoformat() if hasattr(end, "isoformat") else str(end or ""),
        "lugar": e.get("lugar") or "",
        "descripcion": e.get("descripcion") or "",
        "enlace": e.get("enlace") or "",
        "todo_el_dia": bool(e.get("todo_el_dia")),
        "source": e.get("source") or "",
    }


def _linea_evento(e):
    start = e.get("start")
    if e.get("todo_el_dia"):
        hora = "todo el día"
    elif hasattr(start, "strftime"):
        hora = start.strftime("%H:%M")
    else:
        hora = str(start or "")[:16]
    tit = e.get("titulo") or "Evento"
    extra = f" · {e['lugar']}" if e.get("lugar") else ""
    return f"{hora}  {tit}{extra}"


def _rango_vista(nombre, ahora=None):
    ahora = ahora or _ahora()
    d0 = ahora.date()
    tz = ahora.tzinfo
    inicio = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=tz)
    n = (nombre or "hoy").lower().replace("ñ", "n")
    if n in ("hoy", "today"):
        return inicio, inicio + datetime.timedelta(days=1)
    if n in ("manana", "mañana", "tomorrow"):
        return inicio + datetime.timedelta(days=1), inicio + datetime.timedelta(days=2)
    if n == "tira":  # lunes a domingo de esta semana (panel «Tu día» de la barra)
        lunes = inicio - datetime.timedelta(days=d0.weekday())
        return lunes, lunes + datetime.timedelta(days=7)
    if n in ("semana", "week"):
        return inicio, inicio + datetime.timedelta(days=7)
    if n in ("proximo", "próximo", "next"):
        return ahora, ahora + datetime.timedelta(days=14)
    return inicio, inicio + datetime.timedelta(days=1)


def listar_vista(nombre, refrescar=True):
    ahora = _ahora()
    a, b = _rango_vista(nombre, ahora)
    if nombre in ("proximo", "próximo", "next"):
        evs = [e for e in eventos_rango(a, b, refrescar=refrescar) if e.get("start") and e["start"] >= ahora]
        evs.sort(key=lambda e: e.get("start") or ahora)
        return evs[:1]
    return eventos_rango(a, b, refrescar=refrescar)


def proponer_orden(desde=None, hasta=None, con_ia=False):
    """Limpiezas locales: duplicados, títulos confusos, choques, sin hora."""
    ahora = _ahora()
    if desde is None:
        d0 = ahora.date()
        desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
    if hasta is None:
        hasta = desde + datetime.timedelta(days=7)
    evs = eventos_rango(desde, hasta, refrescar=False)
    props = []
    vistos = {}
    confusos = ("evento", "busy", "ocupado", "untitled", "sin título", "sin titulo", "busy")
    for e in evs:
        k = (
            " ".join(str(e.get("titulo") or "").lower().split()),
            _iso(e.get("start"))[:16],
            _iso(e.get("end"))[:16],
        )
        if k in vistos:
            props.append({
                "id": f"dup:{e.get('id')}",
                "tipo": "duplicado",
                "texto": tx.GCAL_DUPLICADO.format(titulo=e.get('titulo')),
                "accion": "borrar",
                "event_id": e.get("id"),
                "calendar_id": e.get("calendar_id"),
            })
        else:
            vistos[k] = e
        tit = " ".join(str(e.get("titulo") or "").split())
        if len(tit) < 3 or tit.lower() in confusos:
            props.append({
                "id": f"tit:{e.get('id')}",
                "tipo": "titulo",
                "texto": tx.GCAL_TITULO_CONFUSO.format(titulo=tit or tx.VACIO_PAREN),
                "accion": "revisar",
                "event_id": e.get("id"),
                "calendar_id": e.get("calendar_id"),
            })
        if e.get("todo_el_dia"):
            props.append({
                "id": f"hora:{e.get('id')}",
                "tipo": "sin_hora",
                "texto": tx.GCAL_SIN_HORA.format(titulo=tit),
                "accion": "revisar",
                "event_id": e.get("id"),
                "calendar_id": e.get("calendar_id"),
            })
    timed = [e for e in evs if not e.get("todo_el_dia") and e.get("start") and e.get("end")]
    for i, a in enumerate(timed):
        for b in timed[i + 1 :]:
            if a["start"] < b["end"] and b["start"] < a["end"]:
                props.append({
                    "id": f"choque:{a.get('id')}:{b.get('id')}",
                    "tipo": "choque",
                    "texto": f"Choque: «{a.get('titulo')}» y «{b.get('titulo')}»",
                    "accion": "revisar",
                    "event_id": a.get("id"),
                    "calendar_id": a.get("calendar_id"),
                    "otro_id": b.get("id"),
                })
    if con_ia:
        extra, aviso, costo = _ordenar_ia(evs)
        return props + extra, aviso, costo
    return props, "", 0.0


def _ordenar_ia(evs):
    from flow_lexa import resumen
    if not resumen.permitir():
        return [], tx.TOPE_API, 0.0
    n = max(1, len(evs))
    costo = round(resumen.USD_TURNO, 6)
    lineas = []
    for e in evs[:40]:
        lineas.append(_linea_evento(e) + f" [{e.get('id')}]")
    sistema = (
        "Proponé limpiezas de calendario. JSON lista de "
        "{id, tipo, texto, accion, event_id}. Tipos: duplicado, titulo, choque, sin_hora. "
        "No inventes event_id."
    )
    fake = json.dumps([], ensure_ascii=False)
    bruto, err = resumen.generar_texto(sistema, "\n".join(lineas) or "(vacío)", fake=fake, json_mode=True)
    if err == "tope":
        return [], tx.TOPE_API, costo
    if err or not bruto:
        return [], tx.GCAL_CLAUDE_NO_ORDENO, costo
    try:
        items = json.loads(bruto)
    except (ValueError, TypeError):
        return [], tx.GCAL_CLAUDE_NO_JSON, costo
    if not isinstance(items, list):
        return [], tx.GCAL_CLAUDE_NO_LISTA, costo
    ids = {e.get("id") for e in evs}
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        eid = str(it.get("event_id") or "")
        if eid and eid not in ids:
            continue
        out.append({
            "id": str(it.get("id") or f"ia:{eid}"),
            "tipo": str(it.get("tipo") or "revisar"),
            "texto": str(it.get("texto") or ""),
            "accion": str(it.get("accion") or "revisar"),
            "event_id": eid,
            "calendar_id": "",
            "ia": True,
        })
    return out, "", costo


def aplicar_orden(props, confirmados, argv=None):
    """Aplica solo las propuestas aceptadas (ids). Borrar pide confirmación."""
    hechas = []
    por_id = {p["id"]: p for p in props}
    for cid_p in confirmados:
        p = por_id.get(cid_p)
        if not p:
            continue
        if p.get("accion") == "borrar" and p.get("event_id"):
            r = borrar(p["event_id"], calendar_id=p.get("calendar_id") or None, confirmar=True, argv=argv)
            if r:
                hechas.append(p)
    return hechas


def disparar_avisos(ahora=None, path=None):
    """Recordatorios de eventos GCal (popup minutes)."""
    ahora = ahora or _ahora()
    if not logueado():
        return []
    evs = cache_eventos(ahora - datetime.timedelta(hours=2), ahora + datetime.timedelta(days=2), path=path)
    hechos = []
    with conectar(path) as conn:
        for e in evs:
            if e.get("todo_el_dia") or not e.get("start"):
                continue
            mins = e.get("recordar_min")
            if mins is None:
                continue
            when = e["start"] - datetime.timedelta(minutes=int(mins))
            if when <= ahora < e["start"]:
                clave = _iso(when)[:16]
                row = conn.execute(
                    "SELECT 1 FROM gcal_avisos WHERE event_id = ? AND calendar_id = ? AND clave = ?",
                    (e["id"], e["calendar_id"], clave),
                ).fetchone()
                if row:
                    continue
                conn.execute(
                    "INSERT INTO gcal_avisos (event_id, calendar_id, clave) VALUES (?, ?, ?)",
                    (e["id"], e["calendar_id"], clave),
                )
                hechos.append(e)
        conn.commit()
    return hechos


def resumen_manana_si_toca(ahora=None):
    """Tarjeta de la agenda del día a la hora configurada. A lo sumo una vez."""
    from flow_lexa import ajustes, hoy
    from flow_lexa.paths import data_dir
    ahora = ahora or _ahora()
    if not ajustes.gcal_resumen_activo():
        return None
    hh, mm = ajustes.gcal_resumen_hora()
    if ahora.hour < hh or (ahora.hour == hh and ahora.minute < mm):
        return None
    stamp = data_dir() / "gcal-resumen.stamp"
    iso = ahora.date().isoformat()
    try:
        if stamp.read_text(encoding="utf-8").strip() == iso:
            return None
    except OSError:
        pass
    texto = hoy.como_texto_corto(ahora=ahora)
    try:
        exigir_escritura_ok(stamp)
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(iso + "\n", encoding="utf-8")
        try:
            os.chmod(stamp, 0o600)
        except OSError:
            pass
    except (OSError, RuntimeError):
        pass
    return {"texto": texto, "voz": ajustes.gcal_resumen_voz()}


def _tomar_flag(argv, nombres):
    for n in nombres:
        if n in argv:
            i = argv.index(n)
            if i + 1 < len(argv) and not str(argv[i + 1]).startswith("-"):
                return argv[i + 1], [a for j, a in enumerate(argv) if j not in (i, i + 1)]
            return "", [a for j, a in enumerate(argv) if j != i]
    return None, argv


def _json_print(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + "\n")


def _humano_lista(evs, titulo):
    lineas = [titulo, ""]
    if not evs:
        lineas.append(tx.SIN_EVENTOS)
        return "\n".join(lineas) + "\n"
    dia_ant = None
    for e in evs:
        st = e.get("start")
        d = st.date() if hasattr(st, "date") else None
        if d is not None and d != dia_ant:
            lineas.append(tx.fecha_dia_larga(d))
            dia_ant = d
        ident = f"  [{e.get('id')}]" if e.get("id") else ""
        lineas.append(_linea_evento(e) + ident)
    return "\n".join(lineas).rstrip() + "\n"


def cmd_cal(argv=None):
    argv = list(argv or [])
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(
            "uso: flow-lexa cal login|logout|hoy|manana|semana|proximo|buscar|"
            "agregar|mover|editar|borrar|deshacer|ordenar",
            file=sys.stderr,
        )
        return 2
    sub = argv[0]
    rest = argv[1:]
    try:
        return _cmd_cal_sub(sub, rest)
    except GcalError as e:
        print(e.mensaje, file=sys.stderr)
        if e.clave == "login":
            return 3
        if e.clave == "internet":
            return 4
        return 1


def _cmd_cal_sub(sub, rest):
    js = "--json" in rest
    rest = [a for a in rest if a != "--json"]
    if sub == "login":
        e = login()
        if js:
            _json_print(e)
        else:
            print(f"Listo: {e.get('cuenta') or 'cuenta de Google'}")
        return 0
    if sub == "logout":
        logout()
        if js:
            _json_print({"ok": True})
        else:
            print("Sesión cerrada.")
        return 0
    if sub in ("hoy", "manana", "mañana", "semana", "tira", "proximo", "próximo"):
        if not logueado() and not cache_eventos():
            raise GcalError("login", tx.GCAL_NO_CUENTA)
        try:
            evs = listar_vista(sub, refrescar=True)
        except GcalError as e:
            if e.clave == "internet":
                evs = listar_vista(sub, refrescar=False)
                if not js:
                    print(e.mensaje)
            else:
                raise
        if js:
            _json_print([_evento_json(e) for e in evs])
        else:
            titulos = {
                "hoy": "Hoy", "manana": "Mañana", "mañana": "Mañana",
                "semana": "Esta semana", "proximo": "Próximo", "próximo": "Próximo",
            }
            sys.stdout.write(_humano_lista(evs, titulos.get(sub, sub)))
        return 0
    if sub == "buscar":
        q = " ".join(a for a in rest if not a.startswith("-")).strip()
        if not q:
            print("uso: flow-lexa cal buscar TEXTO", file=sys.stderr)
            return 2
        evs = buscar(q)
        if js:
            _json_print([_evento_json(e) for e in evs])
        else:
            sys.stdout.write(_humano_lista(evs, f"Buscar: {q}"))
        return 0
    if sub == "agregar":
        return _cmd_agregar(rest, js)
    if sub == "mover":
        return _cmd_mover(rest, js)
    if sub == "editar":
        return _cmd_editar(rest, js)
    if sub == "borrar":
        eid = ""
        for a in rest:
            if not a.startswith("-"):
                eid = a
                break
        if not eid:
            print("uso: flow-lexa cal borrar ID [--si]", file=sys.stderr)
            return 2
        r = borrar(eid, confirmar=True, argv=rest)
        if r is None:
            print("Cancelado.")
            return 1
        if js:
            _json_print({"ok": True, "id": eid})
        else:
            print(f"Borrado {eid}")
        return 0
    if sub == "deshacer":
        r = deshacer()
        if not r:
            print("Nada para deshacer.", file=sys.stderr)
            return 1
        if js:
            _json_print({"ok": True})
        else:
            print("Deshecho.")
        return 0
    if sub == "ordenar":
        return _cmd_ordenar(rest, js)
    print(f"subcomando desconocido: {sub}", file=sys.stderr)
    return 2


def _cmd_agregar(rest, js):
    dur, rest = _tomar_flag(rest, ("--duracion", "--duración"))
    ini, rest = _tomar_flag(rest, ("--inicio",))
    fin, rest = _tomar_flag(rest, ("--fin",))
    lugar, rest = _tomar_flag(rest, ("--lugar",))
    desc, rest = _tomar_flag(rest, ("--descripcion", "--descripción"))
    rec, rest = _tomar_flag(rest, ("--recordar",))
    todo = "--todo-el-dia" in rest or "--todo-el-día" in rest
    rest = [a for a in rest if a not in ("--todo-el-dia", "--todo-el-día", "--si")]
    titulo = " ".join(a for a in rest if not a.startswith("-")).strip()
    if not titulo:
        print(
            'uso: flow-lexa cal agregar TITULO --inicio ISO [--fin ISO|--duracion 60m]',
            file=sys.stderr,
        )
        return 2
    recordar = None
    if rec:
        td = parsear_duracion_cli(rec, default_min=30)
        recordar = int(td.total_seconds() // 60)
    if ini:
        inicio = _parse_dt(ini)
        if inicio is None:
            print("inicio inválido (ISO)", file=sys.stderr)
            return 2
        if fin:
            f = _parse_dt(fin)
        elif dur:
            f = inicio + parsear_duracion_cli(dur)
        elif todo:
            f = inicio + datetime.timedelta(days=1)
        else:
            f = inicio + datetime.timedelta(hours=1)
        ev = insertar(
            titulo, inicio, fin=f, lugar=lugar or "", descripcion=desc or "",
            recordar_min=recordar, todo_el_dia=todo,
        )
    else:
        p = parse_evento(titulo, _ahora())
        if p.get("ambiguo"):
            print(p.get("aviso") or "¿Podés aclarar?", file=sys.stderr)
            if js:
                _json_print(p)
            return 2
        if p.get("falta_hora"):
            print("falta_hora", file=sys.stderr)
            if js:
                _json_print(p)
            return 2
        if not p.get("ok") or p.get("inicio") is None:
            print(p.get("aviso") or "No entendí el evento.", file=sys.stderr)
            if js:
                _json_print(p)
            return 2
        ev = insertar(
            p.get("titulo") or titulo,
            p["inicio"], fin=p.get("fin"), lugar=p.get("lugar") or (lugar or ""),
            descripcion=desc or "", recordar_min=p.get("recordar_min") if recordar is None else recordar,
            todo_el_dia=bool(p.get("todo_el_dia") or todo),
        )
    if js:
        _json_print(_evento_json(ev))
    else:
        print(f"{ev.get('id')}  {ev.get('titulo')}")
    return 0


def _cmd_mover(rest, js):
    ini, rest = _tomar_flag(rest, ("--inicio",))
    palabras = [a for a in rest if not a.startswith("-")]
    eid = palabras[0] if palabras else ""
    if not eid or not ini:
        print("uso: flow-lexa cal mover ID --inicio ISO", file=sys.stderr)
        return 2
    ev = mover(eid, ini)
    if js:
        _json_print(_evento_json(ev))
    else:
        print(f"Movido {ev.get('id')}")
    return 0


def _cmd_editar(rest, js):
    tit, rest = _tomar_flag(rest, ("--titulo",))
    lugar, rest = _tomar_flag(rest, ("--lugar",))
    desc, rest = _tomar_flag(rest, ("--descripcion", "--descripción"))
    palabras = [a for a in rest if not a.startswith("-")]
    eid = palabras[0] if palabras else ""
    if not eid or (tit is None and lugar is None and desc is None):
        print("uso: flow-lexa cal editar ID [--titulo X] [--lugar X] [--descripcion Y]", file=sys.stderr)
        return 2
    ev = patch(eid, titulo=tit, lugar=lugar, descripcion=desc)
    if js:
        _json_print(_evento_json(ev))
    else:
        print(f"Editado {ev.get('id')}")
    return 0


def _cmd_ordenar(rest, js):
    con_ia = "--ia" in rest
    rest = [a for a in rest if a not in ("--ia",)]
    aplicar, rest = _tomar_flag(rest, ("--aplicar",))
    props, aviso, costo = proponer_orden(con_ia=con_ia)
    if con_ia and costo and "--si" not in rest:
        print(f"Ordenar con IA sale ~{costo:.4f} USD. Pasá --si para confirmar.", file=sys.stderr)
        if js:
            _json_print({"pide_confirmar": True, "costo_estimado": costo, "propuestas": props})
        return 2
    if aplicar:
        ids = [x.strip() for x in str(aplicar).split(",") if x.strip()]
        hechas = aplicar_orden(props, ids, argv=rest)
        if js:
            _json_print({"aplicadas": hechas})
        else:
            print(f"Apliqué {len(hechas)} cambio(s).")
        return 0
    if js:
        _json_print({"propuestas": props, "aviso": aviso, "costo_estimado": costo})
    else:
        if aviso:
            print(aviso)
        if not props:
            print("Nada para ordenar.")
            return 0
        for i, p in enumerate(props, 1):
            print(f"{i}. [{p['id']}] {p['texto']}")
        print("Para aplicar: flow-lexa cal ordenar --aplicar id1,id2 --si")
    return 0
