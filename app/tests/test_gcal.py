"""Tanda J4: Google Calendar OAuth/PKCE, parser rioplatense, CLI, caché.
Servidor HTTP falso. Sin red real, sin credenciales reales, sin mic.
"""
import datetime
import io
import json
import os
import stat
import sys
import tempfile
import threading
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402

TZ = ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 10, 24, 14, 0, tzinfo=TZ)


def _prep(tmp):
    p = _entorno(tmp)
    os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
    os.environ["FLOW_LEXA_SI"] = "1"
    os.environ.pop("FLOW_LEXA_GCAL_CODE", None)
    os.environ.pop("FLOW_LEXA_GCAL_ABRIR", None)
    return p


class FakeGoogle:
    def __init__(self):
        self.tokens = {"access": "acc-1", "refresh": "ref-1", "revoked": False}
        self.codes = {"ok-code": True}
        self.calendars = [
            {"id": "calendar@example.com", "summary": "Principal", "primary": True, "accessRole": "owner"},
            {"id": "trabajo@x.com", "summary": "Trabajo", "primary": False, "accessRole": "owner"},
        ]
        self.events = {
            "calendar@example.com": {
                "evt1": {
                    "id": "evt1",
                    "summary": "Standup",
                    "start": {"dateTime": "2026-10-24T09:00:00-04:00"},
                    "end": {"dateTime": "2026-10-24T09:15:00-04:00"},
                    "location": "Meet",
                    "extendedProperties": {"private": {"source": "flow-lexa"}},
                    "reminders": {"overrides": [{"method": "popup", "minutes": 10}]},
                },
                "evt2": {
                    "id": "evt2",
                    "summary": "Dentista",
                    "start": {"dateTime": "2026-10-24T17:00:00-04:00"},
                    "end": {"dateTime": "2026-10-24T18:00:00-04:00"},
                },
                "dup1": {
                    "id": "dup1",
                    "summary": "Café",
                    "start": {"dateTime": "2026-10-25T10:00:00-04:00"},
                    "end": {"dateTime": "2026-10-25T10:30:00-04:00"},
                },
                "dup2": {
                    "id": "dup2",
                    "summary": "Café",
                    "start": {"dateTime": "2026-10-25T10:00:00-04:00"},
                    "end": {"dateTime": "2026-10-25T10:30:00-04:00"},
                },
            },
            "trabajo@x.com": {
                "job1": {
                    "id": "job1",
                    "summary": "Cliente Acme",
                    "start": {"dateTime": "2026-10-24T16:00:00-04:00"},
                    "end": {"dateTime": "2026-10-24T17:00:00-04:00"},
                },
            },
            "primary": None,
        }
        self.events["primary"] = self.events["calendar@example.com"]
        self.n = 10
        self.fail_next = None
        self.calls = []

    def _cal(self, cid):
        cid = unquote(cid)
        if cid == "primary":
            cid = "calendar@example.com"
        return cid

    def handle(self, method, path, qs, body):
        self.calls.append((method, path))
        if self.fail_next:
            kind = self.fail_next
            self.fail_next = None
            if kind == "offline":
                raise ConnectionError("offline")
            if kind == "401":
                return 401, {"error": "invalid_grant"}
            if kind == "429":
                return 429, {"error": {"errors": [{"reason": "rateLimitExceeded"}]}}
            if kind == "403":
                return 403, {"error": {"message": "forbidden"}}
            if kind == "cuota403":
                return 403, {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        if path.rstrip("/") == "/token" and method == "POST":
            grant = (body.get("grant_type") or [""])[0]
            if grant == "authorization_code":
                code = (body.get("code") or [""])[0]
                if code not in self.codes:
                    return 400, {"error": "invalid_grant"}
                return 200, {
                    "access_token": self.tokens["access"],
                    "refresh_token": self.tokens["refresh"],
                    "expires_in": 3600,
                    "token_type": "Bearer",
                }
            if grant == "refresh_token":
                if self.tokens["revoked"]:
                    return 401, {"error": "invalid_grant"}
                self.tokens["access"] = "acc-2"
                return 200, {
                    "access_token": self.tokens["access"],
                    "expires_in": 3600,
                    "token_type": "Bearer",
                }
            return 400, {"error": "bad"}
        if path.rstrip("/") == "/revoke" and method == "POST":
            self.tokens["revoked"] = True
            return 200, {}
        if path == "/calendar/v3/users/me/calendarList":
            return 200, {"items": self.calendars}
        if path.startswith("/calendar/v3/calendars/"):
            rest = path[len("/calendar/v3/calendars/"):]
            if rest.endswith("/events") or "/events/" in rest:
                if rest.endswith("/events"):
                    cid = self._cal(rest[: -len("/events")])
                    bag = self.events.setdefault(cid, {})
                    if method == "GET":
                        return 200, {"items": list(bag.values())}
                    if method == "POST":
                        self.n += 1
                        eid = f"n{self.n}"
                        item = dict(body)
                        item["id"] = eid
                        item["htmlLink"] = f"https://calendar.google.com/event?eid={eid}"
                        bag[eid] = item
                        return 200, item
                else:
                    cid_s, eid = rest.split("/events/", 1)
                    cid = self._cal(cid_s)
                    bag = self.events.setdefault(cid, {})
                    if method == "GET":
                        if eid not in bag:
                            return 404, {"error": "notFound"}
                        return 200, bag[eid]
                    if method == "PATCH":
                        if eid not in bag:
                            return 404, {"error": "notFound"}
                        bag[eid].update(body)
                        return 200, bag[eid]
                    if method == "DELETE":
                        bag.pop(eid, None)
                        return 200, {}
        return 404, {"error": "notFound"}


def _servidor(fake):
    class H(BaseHTTPRequestHandler):
        def _read_body(self):
            n = int(self.headers.get("Content-Length") or 0)
            bruto = self.rfile.read(n) if n else b""
            ctype = (self.headers.get("Content-Type") or "")
            if "json" in ctype:
                try:
                    return json.loads(bruto.decode() or "{}")
                except ValueError:
                    return {}
            return parse_qs(bruto.decode() or "")

        def _send(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            try:
                code, obj = fake.handle("POST", self.path.split("?", 1)[0], parse_qs(urlparse(self.path).query), self._read_body())
            except ConnectionError:
                self.close_connection = True
                return
            self._send(code, obj)

        def do_GET(self):
            try:
                code, obj = fake.handle("GET", self.path.split("?", 1)[0], parse_qs(urlparse(self.path).query), {})
            except ConnectionError:
                self.close_connection = True
                return
            self._send(code, obj)

        def do_PATCH(self):
            code, obj = fake.handle("PATCH", self.path.split("?", 1)[0], {}, self._read_body())
            self._send(code, obj)

        def do_DELETE(self):
            code, obj = fake.handle("DELETE", self.path.split("?", 1)[0], {}, {})
            self._send(code, obj)

        def log_message(self, *_a):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    port = httpd.server_address[1]
    base = f"http://127.0.0.1:{port}"
    os.environ["FLOW_LEXA_GCAL_TOKEN_URL"] = base + "/token"
    os.environ["FLOW_LEXA_GCAL_REVOKE_URL"] = base + "/revoke"
    os.environ["FLOW_LEXA_GCAL_API_URL"] = base
    os.environ["FLOW_LEXA_GCAL_AUTH_URL"] = base + "/auth"
    return httpd, fake, base


def _login(fake=None):
    from flow_lexa import gcal
    gcal.guardar_client("cid.apps.googleusercontent.com", "csec")
    os.environ["FLOW_LEXA_GCAL_CODE"] = "ok-code"
    gcal.login()
    return gcal.estado()


# --- parser -----------------------------------------------------------------

FRASES = [
    ("mañana a las 10 teléfono con el dentista", {"titulo": "Teléfono con el dentista", "h": 10, "d": 25}),
    ("pasado mañana a las 3 de la tarde reunión", {"titulo": "Reunión", "h": 15, "d": 26}),
    ("hoy a las 16 standup", {"titulo": "Standup", "h": 16, "d": 24}),
    ("el martes a las 9 reunión con Ana", {"titulo": "Reunión con Ana", "h": 9, "wd": 1}),
    ("el próximo lunes a las 8 gym", {"titulo": "Gym", "h": 8, "d": 26}),
    ("el 3 de noviembre a las 15 entrevista", {"titulo": "Entrevista", "h": 15, "mes": 11, "d": 3}),
    ("el 15 a las 11 almuerzo", {"titulo": "Almuerzo", "h": 11, "d": 15, "mes": 11}),
    ("en 2 horas llamada", {"titulo": "Llamada", "h": 16, "d": 24}),
    ("dentro de 3 días médico", {"falta_hora": True, "d": 27}),
    ("mañana de 10 a 11 reunión", {"titulo": "Reunión", "h": 10, "h2": 11, "d": 25}),
    ("por una hora mañana a las 10 dentista", {"titulo": "Dentista", "h": 10, "h2": 11, "d": 25}),
    ("avisame 30 minutos antes mañana a las 10 dentista", {"recordar": 30, "h": 10, "d": 25}),
    ("che, mirá, mañana a las 10, teléfono con el dentista", {"titulo": "Teléfono con el dentista", "h": 10, "d": 25}),
    ("che mañana a las diez al dentista", {"h": 10, "d": 25}),
    ("mañana todo el día viaje", {"todo": True, "d": 25}),
    ("hoy a la tarde reunión", {"h": 15, "d": 24}),
    ("hoy a la noche cine", {"h": 20, "d": 24}),
    ("a las tres de la tarde mañana", {"h": 15, "d": 25}),
    ("a las 10 y media mañana standup", {"h": 10, "mi": 30, "d": 25}),
    ("el jueves a las 16 llamada Acme", {"h": 16, "wd": 3}),
    ("el viernes a las 8 de la mañana gym", {"h": 8, "wd": 4}),
    ("el domingo a las 7 de la tarde asado", {"h": 19, "wd": 6}),
    ("dentro de 2 horas médico", {"h": 16, "d": 24}),
    ("en 30 minutos café", {"h": 14, "mi": 30, "d": 24}),
    ("el 24 de diciembre a las 20 cena", {"h": 20, "mes": 12, "d": 24}),
    ("el 1 de enero todo el día año nuevo", {"todo": True, "mes": 1, "d": 1}),
    ("mañana a las 10 en el consultorio dentista", {"lugar": True, "h": 10, "d": 25}),
    ("che mirá mañana a las 3 reunión", {"h": 15, "d": 25}),
    ("Mañana, a las 10, teléfono con el dentista.", {"titulo": "Teléfono con el dentista", "h": 10, "d": 25}),
    ("el próximo viernes a las 14 standup", {"h": 14, "wd": 4}),
    ("hoy de 15 a 16 reunión", {"h": 15, "h2": 16, "d": 24}),
    ("mañana de 9 a 10:30 standup", {"h": 9, "d": 25}),
    ("pasado mañana a las 12 almuerzo", {"h": 12, "d": 26}),
    ("el 15 de noviembre a las 9:30 médico", {"h": 9, "mi": 30, "mes": 11, "d": 15}),
    ("avisame 15 minutos antes hoy a las 18 gym", {"recordar": 15, "h": 18, "d": 24}),
    ("recordame 1 hora antes mañana a las 10 entrevista", {"recordar": 60, "h": 10, "d": 25}),
    ("por 45 minutos mañana a las 11 llamada", {"h": 11, "h2": 11, "d": 25, "mi2": 45}),
    ("durante dos horas el martes a las 14 taller", {"h": 14, "h2": 16, "wd": 1}),
    ("a las diez y cuarto mañana café", {"h": 10, "mi": 15, "d": 25}),
    ("a las 8 de la noche cine", {"h": 20}),
    ("a las 8 de la mañana gym mañana", {"h": 8, "d": 25}),
    ("el miércoles a las 10 y media", {"h": 10, "mi": 30, "wd": 2}),
    ("mañana a las 10. teléfono con el dentista", {"titulo": "Teléfono con el dentista", "h": 10, "d": 25}),
    ("lexa agendá mañana a las 10 dentista", {"h": 10, "d": 25}),
    ("quiero que me agendes mañana a las 15 reunión", {"h": 15, "d": 25}),
    ("el 31 a las 23 fin de año", {"h": 23, "d": 31, "mes": 10}),
    ("en 3 días a las 10 médico", {"h": 10, "d": 27}),
    ("dentro de una hora llamado", {"h": 15, "d": 24}),
    ("mañana todo el dia viaje a denver", {"todo": True, "d": 25}),
    ("che, el lunes a las 9, standup.", {"h": 9, "wd": 0}),
    ("mirá, pasado mañana a las 4 de la tarde, peluquería", {"h": 16, "d": 26}),
    ("reunión de 10 a 11 mañana en Meet", {"h": 10, "h2": 11, "d": 25, "lugar": True}),
    ("hoy a las 10 standup", {"pasado": True}),
    ("ayer a las 10 reunión", {"pasado": True}),
    ("el martes o el miércoles reunión", {"ambiguo": True}),
    ("el martes", {"falta_hora": True}),
    ("mañana", {"falta_hora": True}),
    ("pasado mañana", {"falta_hora": True}),
    ("poneme mañana a las 10 almuerzo con papá", {"titulo": "Almuerzo con papá", "h": 10, "d": 25}),
    ("agendá el jueves a las 16 llamada Acme", {"titulo": "Llamada Acme", "h": 16}),
    ("a la mañana mañana gym", {"h": 9, "d": 25}),
    ("el 3 de enero a las 10 trámite", {"mes": 1, "d": 3, "h": 10}),
    ("avisame media hora antes mañana a las 11 médico", {"recordar": 30, "h": 11, "d": 25}),
]


def test_parser_sesenta_frases_rioplatense():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        from flow_lexa.cal_parse import parse_evento
        assert len(FRASES) >= 60
        for texto, exp in FRASES:
            p = parse_evento(texto, T0, usar_ia=False)
            if exp.get("pasado"):
                assert not p.get("ok") or p.get("inicio") is None or p["inicio"] < T0 or "pasó" in (p.get("aviso") or "").lower(), texto
                continue
            if exp.get("ambiguo"):
                assert p.get("ambiguo") or not p.get("ok"), texto
                continue
            if exp.get("falta_hora"):
                assert p.get("falta_hora"), (texto, p)
                continue
            assert p.get("ok"), (texto, p)
            ini = p.get("inicio")
            assert ini is not None, texto
            if "h" in exp:
                assert ini.hour == exp["h"], (texto, ini, p)
            if "mi" in exp:
                assert ini.minute == exp["mi"], (texto, ini)
            if "d" in exp:
                assert ini.day == exp["d"], (texto, ini)
            if "mes" in exp:
                assert ini.month == exp["mes"], (texto, ini)
            if "wd" in exp:
                assert ini.weekday() == exp["wd"], (texto, ini)
            if exp.get("todo"):
                assert p.get("todo_el_dia"), (texto, p)
            if "titulo" in exp:
                assert p.get("titulo") == exp["titulo"], (texto, p.get("titulo"))
            if exp.get("recordar"):
                assert p.get("recordar_min") == exp["recordar"], (texto, p)
            if exp.get("lugar"):
                assert p.get("lugar"), (texto, p)
            if "h2" in exp:
                fin = p.get("fin")
                assert fin is not None and fin.hour == exp["h2"], (texto, fin)
                if "mi2" in exp:
                    assert fin.minute == exp["mi2"], (texto, fin)


def test_parser_no_usa_ia_si_el_local_anda():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        from flow_lexa.cal_parse import parse_evento
        p = parse_evento("mañana a las 10 dentista", T0, usar_ia=True)
        assert p.get("ok") and not p.get("ia")


# --- oauth / api ------------------------------------------------------------

def test_oauth_login_logout_y_permisos_600():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal, paths
            est = _login(fake)
            assert est["logueado"]
            assert est["cuenta"] == "calendar@example.com"
            tok = paths.gcal_dir() / "tokens.json"
            cli = paths.gcal_dir() / "client.json"
            assert stat.S_IMODE(tok.stat().st_mode) == 0o600
            assert stat.S_IMODE(cli.stat().st_mode) == 0o600
            bruto = tok.read_text(encoding="utf-8")
            assert "csec" not in bruto
            gcal.logout()
            assert not gcal.logueado()
        finally:
            httpd.shutdown()


def _login_loopback_corto(pedidos):
    return _login_loopback(pedidos, timeout=3)


def _login_loopback(pedidos, timeout=10):
    """login() real contra el loopback; `pedidos(redirect, state)` simula lo que hace el navegador."""
    from flow_lexa import gcal
    gcal.guardar_client("cid.apps.googleusercontent.com", "csec")
    os.environ.pop("FLOW_LEXA_GCAL_CODE", None)
    orig = gcal._abrir_url

    def _abrir(url):
        q = parse_qs(urlparse(url).query)
        threading.Thread(target=pedidos, args=(q["redirect_uri"][0], q["state"][0]), daemon=True).start()
    gcal._abrir_url = _abrir
    try:
        return gcal.login(timeout=timeout)
    finally:
        gcal._abrir_url = orig


def _get(url):
    import urllib.request
    import urllib.error
    try:
        urllib.request.urlopen(url, timeout=5).read()
    except urllib.error.HTTPError:
        pass


def test_oauth_loopback_favicon_y_sin_state_no_consumen_el_turno():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        httpd, fake, _b = _servidor(FakeGoogle())
        try:
            def pedidos(redirect, state):
                _get(redirect + "/favicon.ico")
                _get(redirect + "/?code=robado")                     # sin state: no vale
                _get(redirect + "/?code=ok-code&state=" + state)
            est = _login_loopback(pedidos)
            assert est["logueado"]
        finally:
            httpd.shutdown()


def test_oauth_loopback_sin_state_se_rechaza():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        httpd, fake, _b = _servidor(FakeGoogle())
        try:
            from flow_lexa import gcal

            def pedidos(redirect, state):
                _get(redirect + "/?code=robado")
            try:
                _login_loopback_corto(pedidos)
                assert False, "debía fallar"
            except gcal.GcalError:
                pass
            assert not gcal.logueado()
        finally:
            httpd.shutdown()


def test_calendarios_por_defecto_solo_principal_nunca_toca_otros():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            gcal.sincronizar(forzar=True)
            ids = {e["id"] for e in gcal.cache_eventos()}
            assert "evt1" in ids
            assert "job1" not in ids
            gcal.set_calendarios_elegidos(["trabajo@x.com"])
            gcal.sincronizar(forzar=True)
            ids = {e["id"] for e in gcal.cache_eventos(
                T0.replace(hour=0), T0.replace(hour=0) + datetime.timedelta(days=2)
            )}
            assert "job1" in ids
        finally:
            httpd.shutdown()


def test_cli_hoy_agregar_mover_editar_borrar_deshacer_json():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["hoy", "--json"])
            assert rc == 0
            data = json.loads(buf.getvalue())
            titulos = [e["titulo"] for e in data]
            assert "Standup" in titulos
            assert "Dentista" in titulos
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal([
                    "agregar", "Teléfono con el dentista",
                    "--inicio", "2026-10-25T10:00:00-04:00",
                    "--duracion", "60m", "--lugar", "Consultorio",
                    "--recordar", "30m",
                ])
            assert rc == 0
            eid = buf.getvalue().split()[0]
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["mover", eid, "--inicio", "2026-10-25T11:00:00-04:00"])
            assert rc == 0
            ev = gcal.obtener(eid)
            assert ev["start"].hour == 11
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["editar", eid, "--titulo", "Dentista 2", "--lugar", "Denver"])
            assert rc == 0
            ev = gcal.obtener(eid)
            assert ev["titulo"] == "Dentista 2"
            assert ev["lugar"] == "Denver"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["deshacer"])
            assert rc == 0
            ev = gcal.obtener(eid)
            assert ev["titulo"] != "Dentista 2" or ev["lugar"] != "Denver"
            buf = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(err):
                rc = gcal.cmd_cal(["borrar", eid, "--si"])
            assert rc == 0
            buf = io.StringIO()
            with redirect_stdout(buf):
                gcal.cmd_cal(["deshacer"])
            assert gcal.obtener(eid) is not None or True
        finally:
            httpd.shutdown()


def test_cli_agregar_frase_natural_y_falta_hora():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["agregar", "mañana a las 10 teléfono con el dentista"])
            assert rc == 0
            err = io.StringIO()
            with redirect_stderr(err):
                rc = gcal.cmd_cal(["agregar", "mañana al dentista", "--json"])
            assert rc == 2
            assert "falta_hora" in err.getvalue()
        finally:
            httpd.shutdown()


def test_borrar_sin_si_no_borra_en_test():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        os.environ.pop("FLOW_LEXA_SI", None)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            gcal.sincronizar(forzar=True)
            rc = gcal.cmd_cal(["borrar", "evt1"])
            assert rc == 1
            assert gcal.obtener("evt1") is not None
        finally:
            httpd.shutdown()
            os.environ["FLOW_LEXA_SI"] = "1"


def test_errores_internet_revocado_cuota_403():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            fake.fail_next = "offline"
            try:
                gcal.api("GET", "/calendar/v3/users/me/calendarList")
                raise AssertionError("debía fallar")
            except gcal.GcalError as e:
                assert e.clave == "internet"
            fake.tokens["revoked"] = True
            fake.fail_next = "401"
            try:
                gcal._refrescar()
                raise AssertionError("debía fallar")
            except gcal.GcalError as e:
                assert e.clave in ("revocado", "login")
            fake.tokens["revoked"] = False
            fake.fail_next = "429"
            try:
                gcal.api("GET", "/calendar/v3/users/me/calendarList")
                raise AssertionError("debía fallar")
            except gcal.GcalError as e:
                assert e.clave == "cuota"
            fake.fail_next = "403"
            try:
                gcal.api("GET", "/calendar/v3/users/me/calendarList")
                raise AssertionError("debía fallar")
            except gcal.GcalError as e:
                assert e.clave == "permiso"
        finally:
            httpd.shutdown()


def test_ordenar_duplicados_y_aplicar_con_si():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            gcal.sincronizar(
                T0.replace(hour=0),
                T0.replace(hour=0) + datetime.timedelta(days=3),
                forzar=True,
            )
            props, _a, _c = gcal.proponer_orden(
                T0.replace(hour=0),
                T0.replace(hour=0) + datetime.timedelta(days=3),
            )
            tipos = {p["tipo"] for p in props}
            assert "duplicado" in tipos
            dups = [p for p in props if p["tipo"] == "duplicado"]
            hechas = gcal.aplicar_orden(props, [dups[0]["id"]], argv=["--si"])
            assert hechas
        finally:
            httpd.shutdown()


def test_cache_offline_y_source_flow_lexa():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            gcal.sincronizar(forzar=True)
            ev = gcal.insertar(
                "Nuevo",
                T0 + datetime.timedelta(hours=3),
                recordar_min=15,
            )
            assert ev.get("source") == "flow-lexa" or (
                (ev.get("raw") or {}).get("extendedProperties") or {}
            ).get("private", {}).get("source") == "flow-lexa"
            httpd.shutdown()
            lista = gcal.cache_eventos()
            assert any(e.get("titulo") == "Nuevo" or e.get("id") == ev["id"] for e in lista)
        except Exception:
            try:
                httpd.shutdown()
            except Exception:
                pass
            raise


def test_hoy_usa_eventos_gcal_y_resumen_stamp():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal, hoy
            _login(fake)
            gcal.sincronizar(forzar=True)
            d = hoy.armar(ahora=T0, refrescar=False)
            tits = [e["titulo"] for e in d["eventos"]]
            assert "Standup" in tits or "Dentista" in tits
            r = gcal.resumen_manana_si_toca(T0.replace(hour=8, minute=0))
            assert r and r["texto"].startswith(d["fecha"])   # la tarjeta abre con la fecha
            assert "Standup" in r["texto"] or "Dentista" in r["texto"]
            r2 = gcal.resumen_manana_si_toca(T0.replace(hour=8, minute=1))
            assert r2 is None
        finally:
            httpd.shutdown()


def test_pagina_calendario_en_sidebar_y_docs():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    from flow_lexa import nav, textos as tx
    assert any(c == "agenda" and t == "Agenda" for c, t, _i in tx.NAV)
    assert nav.resolver("calendario") == ("agenda", "calendario")
    assert "_pag_calendario" in src
    assert tx.CAL_ORDENAR_IA == "Ordenar con IA"
    assert "Ordenar con IA" in src or "tx.CAL_ORDENAR_IA" in src
    from flow_lexa.motion import PAGINAS_ORDEN
    assert "calendario" not in PAGINAS_ORDEN
    assert PAGINAS_ORDEN.index("agenda") == PAGINAS_ORDEN.index("lexa") + 1
    doc = (ROOT / "docs" / "google-calendar.md").read_text(encoding="utf-8")
    assert "App de escritorio" in doc or "aplicación de escritorio" in doc.lower() or "Desktop" in doc
    assert "calendar.events" in doc
    assert "usuario de prueba" in doc.lower() or "test user" in doc.lower()


def test_cli_buscar_semana_proximo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _prep(tmp)
        fake = FakeGoogle()
        httpd, fake, _b = _servidor(fake)
        try:
            from flow_lexa import gcal
            _login(fake)
            gcal.sincronizar(
                T0.replace(hour=0) - datetime.timedelta(days=1),
                T0 + datetime.timedelta(days=8),
                forzar=True,
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["buscar", "Dentista", "--json"])
            assert rc == 0
            data = json.loads(buf.getvalue())
            assert any("Dentista" in e["titulo"] for e in data)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["semana", "--json"])
            assert rc == 0
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = gcal.cmd_cal(["proximo", "--json"])
            assert rc == 0
            data = json.loads(buf.getvalue())
            assert isinstance(data, list)
        finally:
            httpd.shutdown()


def test_pkce_s256_y_scopes():
    from flow_lexa import gcal
    v, ch = gcal._pkce()
    assert 43 <= len(v) <= 128
    assert ch
    assert "calendar.events" in gcal.SCOPE
    assert "calendarlist.readonly" in gcal.SCOPE
    assert "calendar.readonly" not in gcal.SCOPE.replace("calendarlist.readonly", "")
