"""Tras actualizar, la burbuja abierta se reabre con el código nuevo (si no hay burbuja, no se abre ninguna)."""
import subprocess
import sys

from flow_lexa.ventana import reabrir_isla_tras_actualizar


def test_sin_burbuja_no_abre_nada(tmp_path):
    lanzadas = []
    assert reabrir_isla_tras_actualizar(run_dir=str(tmp_path), lanzar=lanzadas.append) is False
    assert lanzadas == []


def test_burbuja_viva_se_cierra_y_se_reabre(tmp_path):
    vieja = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        (tmp_path / "voz").mkdir()
        (tmp_path / "voz" / "isla.pid").write_text(f"{vieja.pid}\n")
        lanzadas = []
        assert reabrir_isla_tras_actualizar(run_dir=str(tmp_path), lanzar=lanzadas.append) is True
        assert vieja.wait(timeout=5) is not None
        assert len(lanzadas) == 1 and lanzadas[0][0].endswith("/.local/bin/voz-isla")
    finally:
        if vieja.poll() is None:
            vieja.kill()


def test_pid_huerfano_no_abre_nada(tmp_path):
    (tmp_path / "voz").mkdir()
    (tmp_path / "voz" / "isla.pid").write_text("999999\n")
    lanzadas = []
    assert reabrir_isla_tras_actualizar(run_dir=str(tmp_path), lanzar=lanzadas.append) is False
    assert lanzadas == []
