"""La actualización pasa --si-atajos solo si los atajos ya estaban instalados."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flow_lexa import actualizar  # noqa: E402
from flow_lexa import atajos_hypr, atajos_escritorio  # noqa: E402


def test_hyprland_con_include(monkeypatch=None):
    orig = (atajos_hypr.archivos_config, atajos_hypr.tiene_include)
    try:
        atajos_hypr.archivos_config = lambda: [("x", "source = flow-lexa-binds", "conf")]
        atajos_hypr.tiene_include = lambda a: True
        assert actualizar.atajos_instalados_flag() == "--si-atajos"
        atajos_hypr.tiene_include = lambda a: False
        assert actualizar.atajos_instalados_flag() == "--sin-atajos"
    finally:
        atajos_hypr.archivos_config, atajos_hypr.tiene_include = orig


def test_escritorio_sin_hyprland():
    orig = (atajos_hypr.archivos_config, atajos_escritorio.tiene_actual)
    try:
        atajos_hypr.archivos_config = lambda: []
        atajos_escritorio.tiene_actual = lambda env=None: True
        assert actualizar.atajos_instalados_flag() == "--si-atajos"
        atajos_escritorio.tiene_actual = lambda env=None: False
        assert actualizar.atajos_instalados_flag() == "--sin-atajos"
    finally:
        atajos_hypr.archivos_config, atajos_escritorio.tiene_actual = orig


def test_error_es_sin_atajos():
    orig = atajos_hypr.archivos_config
    try:
        def boom():
            raise RuntimeError
        atajos_hypr.archivos_config = boom
        assert actualizar.atajos_instalados_flag() == "--sin-atajos"
    finally:
        atajos_hypr.archivos_config = orig
