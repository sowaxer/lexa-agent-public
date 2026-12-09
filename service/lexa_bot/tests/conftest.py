"""Fixtures de gasto y clima: sin red real."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

# Asegurar import de lexa_bot y flow_lexa
SERVICIO = Path(__file__).resolve().parents[2]
APP = SERVICIO.parent / "app"
import sys

if str(SERVICIO) not in sys.path:
    sys.path.insert(0, str(SERVICIO))
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))


@pytest.fixture
def tmp_data(tmp_path, monkeypatch):
    monkeypatch.setenv("LEXA_BOT_DATA", str(tmp_path))
    monkeypatch.setenv("LEXA_BOT_HOY", "2026-10-15")
    return tmp_path


@pytest.fixture
def precios_ok(tmp_path):
    p = tmp_path / "precios.json"
    p.write_text(
        json.dumps({
            "modelos": {
                "claude-haiku-5-5": {
                    "input_per_mtok": 0.10,
                    "output_per_mtok": 0.50,
                    "cache_write_5m_per_mtok": 0.125,
                    "cache_read_per_mtok": 0.01,
                },
                "claude-sonnet-5-5": {
                    "input_per_mtok": 2.0,
                    "output_per_mtok": 10.0,
                    "cache_write_5m_per_mtok": 2.50,
                    "cache_read_per_mtok": 0.10,
                },
            }
        }),
        encoding="utf-8",
    )
    return p
