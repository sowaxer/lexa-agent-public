"""Barra de escritorio opcional: ./install.sh --con-barra la enlaza; sin el flag no se instala."""
import os
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent


def _dry(*flags):
    with tempfile.TemporaryDirectory() as h:
        env = dict(os.environ, HOME=h, LEXA_IDIOMA="es")
        r = subprocess.run([str(REPO / "install.sh"), "--dry-run", "--skip-system", "--sin-atajos", *flags],
                           cwd=str(REPO), env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr
        return r.stdout


def test_sin_flag_no_instala_la_barra():
    out = _dry()
    assert "omitida (opcional; usá --con-barra" in out
    assert "voz-barra" not in out.split("==> 6.")[1].split("==> 7.")[0].replace("Barra de escritorio (voz-barra)", "")


def test_con_barra_enlaza_los_dos_comandos():
    out = _dry("--con-barra")
    sec = out.split("==> 6.")[1].split("==> 7.")[0]
    for n in ("voz-barra", "voz-barra-ctl"):
        assert f"ln -sfn {REPO}/voice/bin/{n} " in sec


def test_doctor_no_menciona_la_barra():
    src = (REPO / "app" / "flow_lexa" / "doctor.py").read_text(encoding="utf-8")
    assert "barra" not in src.lower()


def test_ayuda_lista_con_barra():
    r = subprocess.run([str(REPO / "install.sh"), "--help"], capture_output=True, text=True, timeout=20)
    assert "--con-barra" in r.stdout
