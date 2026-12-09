"""lib/paquetes.sh: la detección de paquetes no depende del idioma del sistema (apt traduce su salida)."""
import os
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

APT_CACHE_FALSO = """#!/bin/sh
# Como el apt-cache real: en español dice "Candidato" (con LC_ALL=C, en inglés).
case "$LC_ALL" in es*) echo "  Candidato: 1.0" ;; *) echo "  Candidate: 1.0" ;; esac
"""


def _existe(paquete, idioma):
    d = Path(tempfile.mkdtemp(prefix="lexa-apt."))
    f = d / "apt-cache"
    f.write_text(APT_CACHE_FALSO, encoding="utf-8")
    f.chmod(0o755)
    env = dict(os.environ, PATH=f"{d}:{os.environ.get('PATH', '/usr/bin:/bin')}", LANG=idioma, LC_ALL=idioma)
    r = subprocess.run(["bash", "-c", f'. "{REPO}/lib/paquetes.sh" && _lexa_existe apt {paquete}'],
                       env=env, capture_output=True, text=True, timeout=20)
    return r.returncode == 0


def test_apt_en_espanol_encuentra_el_paquete():
    assert _existe("jq", "es_AR.UTF-8")


def test_apt_en_ingles_encuentra_el_paquete():
    assert _existe("jq", "en_US.UTF-8")


ZYPPER_FALSO = """#!/bin/sh
# Como zypper en openSUSE con busybox-diffutils: si en la tanda va diffutils, choca y cancela TODO.
echo "$*" >> "$LOG_Z"
case "$*" in *install*diffutils*) exit 4 ;; esac
exit 0
"""


def test_zypper_un_choque_no_deja_sin_instalar_lo_demas():
    d = Path(tempfile.mkdtemp(prefix="lexa-zyp."))
    f = d / "zypper"
    f.write_text(ZYPPER_FALSO, encoding="utf-8")
    f.chmod(0o755)
    log = d / "log"
    env = dict(os.environ, PATH=f"{d}:{os.environ.get('PATH', '/usr/bin:/bin')}", LOG_Z=str(log))
    # Solo zypper en el PATH falso (sin pacman/apt/dnf), y sudo de mentira que corre el comando tal cual.
    r = subprocess.run(["bash", "-c", f'. "{REPO}/lib/paquetes.sh"; sudo() {{ "$@"; }}; '
                        'lexa_gestor() { echo zypper; }; lexa_instalar libadwaita diffutils; echo rc=$?'],
                       env=env, capture_output=True, text=True, timeout=20)
    hechos = log.read_text().splitlines()
    assert any(h.endswith("install --no-recommends typelib-1_0-Adw-1") for h in hechos), hechos
    assert "no se pudo instalar: diffutils" in r.stdout and "rc=1" in r.stdout


def test_zypper_layer_shell_tiene_el_nombre_de_opensuse():
    r = subprocess.run(["bash", "-c", f'. "{REPO}/lib/paquetes.sh" && lexa_nombres zypper gtk4-layer-shell'],
                       capture_output=True, text=True, timeout=20)
    assert r.stdout.split() == ["libgtk4-layer-shell0", "typelib-1_0-Gtk4LayerShell-1_0"]


def _sh(codigo, **env):
    e = dict(os.environ, **env)
    return subprocess.run(["bash", "-c", f'. "{REPO}/lib/paquetes.sh" && {codigo}'], env=e,
                          capture_output=True, text=True, timeout=20).returncode == 0


def test_layer_shell_no_se_compila_en_gnome_ni_fuera_de_apt():
    apt = 'lexa_gestor(){ echo apt; }; _lexa_existe(){ return 1; }; python3(){ return 1; }; '
    assert _sh(apt + "lexa_falta_layer_shell", WAYLAND_DISPLAY="wayland-1", XDG_CURRENT_DESKTOP="COSMIC")
    assert not _sh(apt + "lexa_falta_layer_shell", WAYLAND_DISPLAY="wayland-1", XDG_CURRENT_DESKTOP="ubuntu:GNOME")
    assert not _sh(apt.replace("echo apt", "echo dnf") + "lexa_falta_layer_shell",
                   WAYLAND_DISPLAY="wayland-1", XDG_CURRENT_DESKTOP="COSMIC")
    # si la distro lo trae, se instala el paquete y no se compila
    assert not _sh(apt.replace("_lexa_existe(){ return 1; }", "_lexa_existe(){ return 0; }") + "lexa_falta_layer_shell",
                   WAYLAND_DISPLAY="wayland-1", XDG_CURRENT_DESKTOP="COSMIC")


def test_ydotool_se_compila_solo_en_wayland_sin_ydotoold():
    sin = 'command(){ [ "$2" = ydotoold ] && return 1; builtin command "$@"; }; '
    con = 'command(){ [ "$2" = ydotoold ] && return 0; builtin command "$@"; }; '
    assert _sh(sin + "lexa_falta_ydotoold", WAYLAND_DISPLAY="wayland-0")
    assert not _sh(con + "lexa_falta_ydotoold", WAYLAND_DISPLAY="wayland-0")
    assert not _sh(sin + "WAYLAND_DISPLAY= lexa_falta_ydotoold")


def test_versiones_fijadas_tienen_suma():
    t = (REPO / "lib/paquetes.sh").read_text(encoding="utf-8")
    for v in ("LEXA_GLS_SHA256=", "LEXA_YDOTOOL_SHA256="):
        suma = t.split(v, 1)[1].split()[0]
        assert len(suma) == 64 and all(c in "0123456789abcdef" for c in suma)
