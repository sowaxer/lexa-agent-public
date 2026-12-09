"""Zona horaria local: el offset sale de LA FECHA concreta, no del "ahora" (enero y julio difieren)."""
import datetime
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flow_lexa import calendario, recurrencia  # noqa: E402

ENERO = datetime.datetime(2027, 1, 15, 9, 0)
JULIO = datetime.datetime(2027, 7, 15, 9, 0)


@pytest.fixture
def ny(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def _horas(dt):
    return dt.utcoffset().total_seconds() / 3600


def test_ics_sin_tzid_usa_offset_de_su_fecha(ny):
    ics = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:a\nSUMMARY:Invierno\nDTSTART:20270115T090000\nEND:VEVENT\n"
           "BEGIN:VEVENT\nUID:b\nSUMMARY:Verano\nDTSTART:20270715T090000\nEND:VEVENT\nEND:VCALENDAR\n")
    evs = {e["titulo"]: e for e in calendario.parsear_ics(ics)}
    ini = {k: v["start"] for k, v in evs.items()}
    assert _horas(ini["Invierno"]) == -5
    assert _horas(ini["Verano"]) == -4


def test_con_hora_recalcula_offset_congelado(ny):
    # Plantilla con el offset local de hoy "congelado" como timezone fija (lo que daba tzinfo cacheado).
    hoy_off = datetime.datetime.now().astimezone().tzinfo
    plantilla = datetime.datetime(2027, 1, 15, 9, 0).astimezone().replace(tzinfo=hoy_off)
    for dia, esperado in ((ENERO.date(), -5), (JULIO.date(), -4)):
        assert _horas(recurrencia._con_hora(dia, plantilla)) == esperado


def test_con_hora_respeta_zona_con_nombre(ny):
    from zoneinfo import ZoneInfo
    plantilla = datetime.datetime(2027, 1, 15, 9, 0, tzinfo=ZoneInfo("Europe/Madrid"))
    assert _horas(recurrencia._con_hora(JULIO.date(), plantilla)) == 2


def test_ahora_naive_se_localiza_por_fecha(ny):
    assert _horas(recurrencia._tz(ENERO)) == -5
    assert _horas(recurrencia._tz(JULIO)) == -4
