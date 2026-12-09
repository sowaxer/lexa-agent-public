"""Arreglos de lógica (claves en disco, caché gcal, gasto, parser de horas, atajos, recurrencia,
export .ics, deshacer gcal, actualizar, locks, teclas fijas, atajos_hypr, notas). Sin red ni escritorio."""
import datetime
import io
import json
import os
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402
from tests.test_actualizar import _entorno as _entorno_act  # noqa: E402


def _modo(p):
    return stat.S_IMODE(os.stat(p).st_mode)


# 1 -------------------------------------------------------------------------
def test_claves_en_disco_600_y_dos_hilos_sin_filenotfound():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import agenda, claves
        env = Path(tmp) / "xdg-config" / "voz" / ".env"
        claves._upsert_env(env, {"A": "1"})
        assert _modo(env) == 0o600
        cfg = Path(tmp) / "xdg-config" / "voz" / "config.txt"
        claves.guardar_ciudad("Lima", config_path=cfg)
        assert _modo(cfg) == 0o600
        claves.poner_voz_premium(True, config_path=cfg)
        assert _modo(cfg) == 0o600
        ics = Path(tmp) / "xdg-config" / "voz" / "u.txt"
        agenda._escribir_600(ics, "x")
        assert _modo(ics) == 0o600
        errores = []

        def trabajo(k):
            try:
                for i in range(200):
                    claves._upsert_env(env, {k: str(i)})
                    agenda._escribir_600(ics, f"{k}{i}")
                    claves.guardar_ciudad(f"c{i}", config_path=cfg)
            except Exception as e:  # noqa: BLE001
                errores.append(repr(e))

        hs = [threading.Thread(target=trabajo, args=(k,)) for k in ("K1", "K2")]
        [h.start() for h in hs]
        [h.join() for h in hs]
        assert not errores, errores[:2]
        txt = env.read_text()
        assert "K1=199" in txt and "K2=199" in txt  # sin actualización perdida
        assert _modo(env) == 0o600


# 2 y 8 ---------------------------------------------------------------------
def _gcal_prep(tmp):
    entorno_falso(tmp)
    from flow_lexa import gcal
    return gcal


def _ev(i, ini, fin, cid="c"):
    return {"id": i, "calendar_id": cid, "titulo": i, "start": ini, "end": fin}


def _titulos_cache(gcal):
    return sorted(e["id"] for e in gcal.cache_eventos())


def test_gcal_sincronizar_borra_solo_el_rango_y_sigue_paginas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        gcal = _gcal_prep(tmp)
        tz = datetime.timezone.utc
        d = lambda m, dd: datetime.datetime(2026, m, dd, 10, tzinfo=tz)  # noqa: E731
        gcal._guardar_cache([_ev("hoy", d(12, 8), d(12, 8) + datetime.timedelta(hours=1)),
                             _ev("ene", d(1, 5), d(1, 5) + datetime.timedelta(hours=1))], calendar_id="c")
        llamadas = []

        def api(metodo, ruta, query=None, body=None):
            llamadas.append(dict(query or {}))
            if "pageToken" not in (query or {}):
                return {"items": [{"id": "n1", "summary": "n1", "start": {"dateTime": "2026-01-05T09:00:00+00:00"},
                                   "end": {"dateTime": "2026-01-05T09:30:00+00:00"}}], "nextPageToken": "P2"}
            return {"items": [{"id": "n2", "summary": "n2", "start": {"dateTime": "2026-01-06T09:00:00+00:00"},
                               "end": {"dateTime": "2026-01-06T09:30:00+00:00"}}]}

        with mock.patch.object(gcal, "logueado", lambda: True), \
                mock.patch.object(gcal, "calendarios_elegidos", lambda path=None: ["c"]), \
                mock.patch.object(gcal, "api", api):
            gcal.sincronizar(d(1, 1), d(1, 31), forzar=True)
        assert len(llamadas) == 2 and llamadas[1]["pageToken"] == "P2"
        ids = _titulos_cache(gcal)
        assert "hoy" in ids          # el evento de hoy sobrevive a mirar enero
        assert "ene" not in ids      # lo viejo del rango se reemplazó
        assert "n1" in ids and "n2" in ids


def test_gcal_deshacer_crear_solo_ignora_404_410():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        gcal = _gcal_prep(tmp)
        undo = {"id": 1, "accion": "crear", "event_id": "e1", "calendar_id": "c", "previo": "{}"}

        def falla(codigo):
            def api(*a, **k):
                e = gcal.GcalError("otro", "x")
                e.codigo = codigo
                raise e
            return api

        borrados, popped = [], []
        with mock.patch.object(gcal, "_ultimo_undo", lambda: dict(undo)), \
                mock.patch.object(gcal, "_borrar_cache_uno", lambda e, c: borrados.append(e)), \
                mock.patch.object(gcal, "_pop_undo", lambda u: popped.append(u)):
            with mock.patch.object(gcal, "api", falla(500)):
                try:
                    gcal.deshacer()
                    assert False, "tenía que subir el error"
                except gcal.GcalError:
                    pass
            assert not borrados and not popped
            for cod in (404, 410):
                with mock.patch.object(gcal, "api", falla(cod)):
                    gcal.deshacer()
            assert borrados == ["e1", "e1"] and popped == [1, 1]


# 3 -------------------------------------------------------------------------
def test_gasto_serie_dias_no_suma_dos_veces_snapshot_y_log():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import gasto
        dia = "2026-10-20"
        regs = [{"fecha": dia, "usd": 0.04}]
        with mock.patch.object(gasto, "_snapshots", lambda db_path=None, mes=None: {dia: 0.04}), \
                mock.patch.object(gasto, "_registros_gasto", lambda path=None, log_path=None: iter(regs)):
            s = gasto.serie_dias(14, dia="2026-10-24")
        assert dict(s["serie"])[dia] == 0.04


# 4 -------------------------------------------------------------------------
def test_parser_horas_invalidas_sin_excepcion_y_12am():
    from flow_lexa import cal_parse
    ahora = datetime.datetime(2026, 12, 8, 10, 0).astimezone()
    for t in ("reunión mañana a las 11:60", "reunión mañana a las 99", "reunión mañana a las 25",
              "reunión mañana a las 11:60 de la noche"):
        r = cal_parse.parse_evento(t, ahora, usar_ia=False)
        assert r["falta_hora"] is True, t
        cal_parse.parse_linea(t, ahora)
    for t in ("reunión mañana a las 12:30am", "reunión mañana a las 12 am", "reunión mañana 12am"):
        r = cal_parse.parse_evento(t, ahora, usar_ia=False)
        assert r["inicio"].hour == 0, t
    r = cal_parse.parse_evento("reunión mañana a las 12:30 pm", ahora, usar_ia=False)
    assert (r["inicio"].hour, r["inicio"].minute) == (12, 30)


# 5 -------------------------------------------------------------------------
def test_atajos_rechaza_tecla_usada_por_otra_accion():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import atajos
        assert atajos.guardar_tecla("nueva", "x") is False       # 'x' es completar
        assert atajos.guardar_tecla("nueva", "X") is False
        assert atajos.mapa_actual()["nueva"] == "n"
        assert atajos.guardar_tecla("nueva", "j") is True
        assert atajos.guardar_tecla("nueva", "j") is True        # la suya propia sigue valiendo


# 6 -------------------------------------------------------------------------
def test_recurrencia_cada_mes_mantiene_el_dia_31():
    from flow_lexa import recurrencia
    ahora = datetime.datetime(2026, 1, 1).astimezone()
    a = recurrencia.siguiente("2026-01-31", "FREQ=MONTHLY;INTERVAL=1", ahora=ahora)
    assert a == datetime.date(2026, 2, 28)
    b = recurrencia.siguiente(a, "FREQ=MONTHLY;INTERVAL=1", ahora=ahora)
    assert b == datetime.date(2026, 3, 31)
    # una regla con día explícito no cambia
    assert recurrencia.siguiente("2026-01-15", "FREQ=MONTHLY;BYMONTHDAY=15", ahora=ahora) == datetime.date(2026, 2, 15)


# 7 -------------------------------------------------------------------------
def test_export_ics_todas_las_tareas_y_dtend_distinto():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import cli, tareas
        for i in range(230):
            tareas.crear(f"t{i}", vencimiento="2026-12-09")
        tareas.crear("con hora", vencimiento="2026-12-09T10:00:00")
        dest = Path(tmp) / "out.ics"
        cli.exportar_ics(dest)
        txt = dest.read_bytes().decode()
        assert txt.count("BEGIN:VTODO") == 231
        assert "DTSTART;VALUE=DATE:20261209\r\nDTEND;VALUE=DATE:20261210" in txt
        assert "DTSTART:20261209T100000\r\nDTEND:20261209T110000" in txt


# 9 -------------------------------------------------------------------------
def test_actualizar_texto_honesto_esquemas_y_timeout_mata_el_grupo():
    from flow_lexa import actualizar
    assert "sigue como estaba" not in actualizar.ERR_INSTALAR
    try:
        actualizar._abrir("http://example.com/x", 1)
        assert False, "http no debe abrirse"
    except ValueError:
        pass
    try:
        actualizar._abrir("ftp://example.com/x", 1)
        assert False
    except ValueError:
        pass
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno_act(t)
        pidf = tmp / "hijo.pid"
        script = f'#!/usr/bin/env bash\nsleep 300 &\necho $! > "{pidf}"\nwait\n'
        ruta = tmp / "lexa.tar.gz"
        with tarfile.open(ruta, "w:gz") as tf:
            for rel, datos, modo in (("x/install.sh", script, 0o755), ("x/VERSION", "1.4.0\n", 0o644),
                                     ("x/bin/lexa", "#!/bin/sh\n", 0o755)):
                b = datos.encode()
                ti = tarfile.TarInfo(rel)
                ti.size, ti.mode = len(b), modo
                tf.addfile(ti, io.BytesIO(b))
        os.environ["LEXA_FUENTE_TAR"] = ruta.as_uri()
        ok, msg = actualizar.actualizar(inicio=inicio, timeout_instalar=2)
        assert not ok and msg == actualizar.ERR_INSTALAR
        pid = int(pidf.read_text())
        time.sleep(0.3)
        try:
            os.kill(pid, 0)
            vivo = True
        except ProcessLookupError:
            vivo = False
        except PermissionError:
            vivo = True
        if vivo:  # puede quedar zombi hasta que init lo recoja
            estado = Path(f"/proc/{pid}/stat").read_text().split(")")[-1].split()[0] if Path(f"/proc/{pid}").exists() else "Z"
            vivo = estado != "Z"
        assert not vivo, "el hijo del instalador sigue vivo"


# 10 ------------------------------------------------------------------------
def test_config_hyprwhspr_se_escribe_bajo_el_mismo_lock():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        from flow_lexa import claves, diccionario
        from flow_lexa.io_atomico import bloqueo
        hw = Path(tmp) / "hyprwhspr.json"
        hw.write_text(json.dumps({"word_overrides": {}, "rest_api_key": "viejaviejaviejaa"}))
        os.environ["FLOW_LEXA_DICCIONARIO"] = str(Path(tmp) / "dic.txt")

        def bloqueada(fn):
            hecho = threading.Event()
            with bloqueo(hw):
                th = threading.Thread(target=lambda: (fn(), hecho.set()))
                th.start()
                esperó = not hecho.wait(0.5)       # mientras tengo el lock, no puede terminar
            th.join(5)
            return esperó and hecho.is_set()

        assert bloqueada(lambda: claves.guardar_groq("gsk_abcdefgh1234", cred_path=Path(tmp) / "cred",
                                                     env_path=Path(tmp) / ".env", config_path=hw))
        assert bloqueada(lambda: diccionario.guardar([("a", "b")], path=hw, dicc_path=Path(tmp) / "dic.txt"))
        assert bloqueada(lambda: diccionario.sincronizar(dicc_path=Path(tmp) / "dic.txt",
                                                         corr_path=Path(tmp) / "corr.txt", hw_path=hw))


# 11 ------------------------------------------------------------------------
def test_tiene_anthropic_mira_el_env_guardado():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        os.environ.pop("LEXA_ANTHROPIC_KEY", None)
        from flow_lexa import claves
        assert claves.tiene_anthropic() is False
        claves.guardar_anthropic("sk-ant-1234567890")
        os.environ.pop("LEXA_ANTHROPIC_KEY", None)
        assert claves.tiene_anthropic() is True


# 12 ------------------------------------------------------------------------
def test_teclas_rechaza_las_fijas_de_lexa():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import teclas
        with mock.patch.object(teclas, "reaplicar", lambda: True):
            for spec in ("super+shift+l", "SHIFT+SUPER+H", "Super + Shift + C"):
                for que in (teclas.LEXA, teclas.DICTAR):
                    try:
                        teclas.aplicar(que, spec)
                        assert False, spec
                    except ValueError:
                        pass
            assert teclas.aplicar(teclas.LEXA, "super+f10")[0] == "SUPER + F10"


# 13 ------------------------------------------------------------------------
def test_atajos_hypr_reescribe_conservando_modo_y_symlink():
    with tempfile.TemporaryDirectory() as t:
        from flow_lexa import atajos_hypr
        real = Path(t) / "dots" / "hyprland.conf"
        real.parent.mkdir()
        real.write_text("a\n")
        os.chmod(real, 0o640)
        link = Path(t) / "hyprland.conf"
        link.symlink_to(real)
        atajos_hypr._reescribir_conservando_modo(link, "a\nb\n")
        assert link.is_symlink() and real.read_text() == "a\nb\n"
        assert _modo(real) == 0o640


# 14 ------------------------------------------------------------------------
def test_cerebro_dos_notas_mismo_nombre_no_se_pisan():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import cerebro
        raiz = Path(tmp) / "cerebro"
        raiz.mkdir(exist_ok=True)
        ahora = datetime.datetime(2026, 12, 8, 10, 0)
        res = []
        barrera = threading.Barrier(8)

        def guardar():
            barrera.wait()
            res.append(cerebro.guardar_nota("hola mundo uno", ahora_dt=ahora, raiz=raiz))

        hs = [threading.Thread(target=guardar) for _ in range(8)]
        [h.start() for h in hs]
        [h.join() for h in hs]
        rutas = {str(r["path"]) for r in res if r.get("ok")}
        assert len(res) == 8 and len(rutas) == 8, (len(res), len(rutas))
        assert all(Path(r).read_text() for r in rutas)
