"""No entendidas, mapa de calor y enseñar (con log y script falsos)."""
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

LOG = (
    "2026-10-28 18:00:00 | Abrí Spotify | OK: abrir spotify\n"
    "2026-10-28 18:05:10 | Prendé la luz del cuarto | NOMATCH\n"
    "2026-10-27 09:01:00 | prende la luz del cuarto! | NOMATCH\n"
    "2026-10-27 09:02:00 | [SILENCIO] | NOMATCH\n"
    "2026-10-27 09:03:00 | Error: algo | NOMATCH\n"
)


def _log():
    tmp = tempfile.mkdtemp()
    p = Path(tmp) / "log.txt"
    p.write_text(LOG, encoding="utf-8")
    return p


def test_no_entendidas_agrupa_y_filtra_ruido():
    from flow_lexa import lexa
    r = lexa.no_entendidas(path=_log(), dia="2026-10-28")
    assert len(r) == 2  # sin [SILENCIO] ni Error
    assert all("luz" in x["frase"].lower() for x in r)


def test_mapa_calor_cuenta_por_dia_y_hora():
    from flow_lexa import lexa
    g = lexa.mapa_calor(path=_log(), dia="2026-10-28")
    assert len(g) == 7 and len(g[0]) == 24
    assert g[2][18] == 2  # miércoles 28, 18 h
    assert g[1][9] == 3   # martes 27, 9 h
    assert sum(map(sum, g)) == 5


def test_ensenar_usa_el_script_y_manda_s():
    from flow_lexa import lexa
    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / "voz-aprender"
        fake.write_text('#!/bin/sh\nread r\n[ "$r" = "s" ] && echo "ok $1 = $2"\n')
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        os.environ["FLOW_LEXA_VOZ_APRENDER"] = str(fake)
        try:
            assert lexa.ensenar("prende la luz", "prendé la luz")[0] is True
            assert lexa.ensenar("x", "")[0] is False
        finally:
            os.environ.pop("FLOW_LEXA_VOZ_APRENDER", None)
    assert lexa.ensenar("a", "b")[0] is False  # en tests no hay script real


def test_evento_vivo_en_curso_y_proximo():
    import datetime
    from flow_lexa import hoy
    tz = datetime.timezone.utc
    t = datetime.datetime(2026, 10, 28, 19, 0, tzinfo=tz)
    ev = [
        {"titulo": "Clase", "start": datetime.datetime(2026, 10, 28, 18, 30, tzinfo=tz),
         "end": datetime.datetime(2026, 10, 28, 20, 0, tzinfo=tz)},
        {"titulo": "Cena", "start": datetime.datetime(2026, 10, 28, 21, 30, tzinfo=tz),
         "end": datetime.datetime(2026, 10, 28, 22, 0, tzinfo=tz)},
    ]
    v = hoy.evento_vivo(ev, ahora=t)
    assert v["estado"] == "en_curso" and v["titulo"] == "Clase"
    assert round(v["frac"], 2) == 0.33 and v["restante_s"] == 3600
    v2 = hoy.evento_vivo(ev[1:], ahora=t)
    assert v2["estado"] == "proximo" and v2["restante_s"] == 9000
    assert hoy.evento_vivo([], ahora=t) is None
    assert hoy.texto_restante(9000) == "2 h 30 min"
    assert hoy.texto_restante(3600) == "1 h"
    assert hoy.texto_restante(30) == "menos de 1 min"
