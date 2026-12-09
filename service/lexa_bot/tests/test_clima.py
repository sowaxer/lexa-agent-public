"""Clima Open-Meteo mockeado (sin red)."""
from __future__ import annotations

from unittest.mock import patch

from lexa_bot import clima


FAKE_GEO = {
    "results": [{
        "name": "Denver",
        "latitude": 25.7617,
        "longitude": -80.1918,
        "country": "United States",
        "admin1": "Colorado",
    }]
}
FAKE_FC = {
    "current": {
        "temperature_2m": 27.0,
        "apparent_temperature": 29.0,
        "precipitation": 0.0,
        "weather_code": 1,
    },
    "daily": {
        "temperature_2m_max": [30.0, 29.0],
        "temperature_2m_min": [23.0, 22.0],
        "precipitation_sum": [0.1, 5.0],
        "precipitation_probability_max": [15, 70],
    },
}


def _http(url: str):
    if "geocoding" in url:
        return FAKE_GEO
    return FAKE_FC


def test_frase_hoy(monkeypatch):
    monkeypatch.setenv("LEXA_CIUDAD", "Denver")
    monkeypatch.setenv("LEXA_CLIMA_UNIDAD", "C")
    with patch.object(clima, "_http_get_json", _http):
        t = clima.consultar_frase("qué clima hace")
    assert "Denver" in t
    assert "27" in t
    assert "°C" in t


def test_frase_manana(monkeypatch):
    monkeypatch.setenv("LEXA_CLIMA_UNIDAD", "C")
    with patch.object(clima, "_http_get_json", _http):
        t = clima.consultar_frase("va a llover mañana en Denver")
    assert "Mañana" in t or "mañana" in t.lower()
    assert "lluvia" in t.lower() or "70" in t


def test_fahrenheit(monkeypatch):
    monkeypatch.setenv("LEXA_CLIMA_UNIDAD", "F")
    assert clima.unidad_temp() == "fahrenheit"
    assert clima.simbolo_temp() == "°F"


def test_parece_pedido():
    assert clima.parece_pedido_clima("qué clima hace")
    assert clima.parece_pedido_clima("va a llover mañana")
    assert not clima.parece_pedido_clima("qué tengo mañana en la agenda")


def test_extraer_ciudad():
    assert "Boulder" in clima.extraer_ciudad("clima en Boulder")
    assert clima.extraer_ciudad("") == clima.ciudad_default()


def test_sin_ciudad_no_inventa_madrid(monkeypatch, tmp_path):
    monkeypatch.delenv("LEXA_CIUDAD", raising=False)
    monkeypatch.delenv("LEXA_UBICACION_AUTO", raising=False)
    monkeypatch.setenv("LEXA_ENV", str(tmp_path / "no.env"))
    monkeypatch.setenv("VOZ_CONFIG", str(tmp_path / "config.txt"))
    assert clima.ciudad_default() == ""
    with patch.object(clima, "_http_get_json", _http):
        assert clima.consultar_frase("qué clima hace") == clima.MSG_FALTA_CIUDAD
    assert "Decime tu ciudad" in clima.MSG_FALTA_CIUDAD
    assert clima.extraer_mi_ciudad("mi ciudad es Córdoba") == "Córdoba"
    clima.guardar_ciudad("Lima")
    assert clima.ciudad_default() == "Lima"


def test_unidad_por_locale(monkeypatch, tmp_path):
    monkeypatch.delenv("LEXA_CLIMA_UNIDAD", raising=False)
    monkeypatch.delenv("LEXA_TEMP_UNIT", raising=False)
    monkeypatch.setenv("LEXA_ENV", str(tmp_path / "no.env"))
    monkeypatch.setenv("VOZ_CONFIG", str(tmp_path / "config.txt"))
    monkeypatch.delenv("LC_MEASUREMENT", raising=False)
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.setenv("LANG", "es_AR.UTF-8")
    assert clima.unidad_temp() == "celsius"
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert clima.unidad_temp() == "fahrenheit"
    monkeypatch.setenv("LEXA_CLIMA_UNIDAD", "C")
    assert clima.unidad_temp() == "celsius"
