"""Empaquetado 1.2.0: versión, desktop, ícono, gitignore, instalador en HOME temporal."""
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

APP_ID = "ar.lexa.flow"
VERSION = (ROOT.parent / "VERSION").read_text().strip()   # la versión sale del archivo VERSION, no fija


def test_version_1_2_0_y_cli():
    from flow_lexa import __version__
    assert __version__ == VERSION
    r = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "flow-lexa"), "--version"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == f"flow-lexa {VERSION}"
    r2 = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "flow-lexa"), "-V"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert r2.returncode == 0
    assert r2.stdout.strip() == f"flow-lexa {VERSION}"


def test_desktop_name_icon_wmclass():
    desk = (ROOT / "data" / "flow-lexa.desktop").read_text(encoding="utf-8")
    assert "Name=Lexa" in desk
    assert "Exec=flow-lexa" in desk
    assert "--background" not in desk
    assert "Icon=flow-lexa" in desk
    assert "Categories=Utility;AudioVideo;" in desk
    assert f"StartupWMClass={APP_ID}" in desk
    src = (ROOT / "flow_lexa" / "app.py").read_text(encoding="utf-8")
    assert f'application_id="{APP_ID}"' in src


def test_icono_nudo_violeta():
    svg = ROOT / "data" / "icons" / "hicolor" / "scalable" / "apps" / "flow-lexa.svg"
    assert svg.is_file()
    t = svg.read_text(encoding="utf-8")
    assert "data:image/png;base64," in t
    assert "radialGradient" not in t  # la esfera blanca quedó atrás: el ícono es el nudo
    for sz in ("256x256", "128x128", "64x64"):
        png = ROOT / "data" / "icons" / "hicolor" / sz / "apps" / "flow-lexa.png"
        assert png.is_file(), sz
        assert png.stat().st_size > 32


def test_licencia_mit_sin_nombre_personal():
    lic = (ROOT.parent / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lic
    assert "Vurix Research" in lic
    assert not (ROOT / "LICENSE").exists()  # una sola licencia, en la raíz
    cl = (ROOT.parent / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "1.0.0" in cl
    en = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "consent" in en
    assert "Anthropic" in en or "Claude" in en
    assert "Groq" in en
    assert "--purge" in en
    assert "delete calls" in en


def test_gitignore_datos_audios_obrero():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pedazo in (".obrero/", "__pycache__/", "*.wav", "*.db", ".env", "*.key"):
        assert pedazo in gi, pedazo


def test_logs_no_imprimen_key_ni_cuerpo_llamada():
    ban = (
        "print(key",
        "print(key)",
        "print(self.key",
        "logging.info(key",
        "print(transcripcion",
        "print(texto)",
    )
    for p in (ROOT / "flow_lexa").glob("*.py"):
        t = p.read_text(encoding="utf-8")
        low = t.lower()
        for b in ban:
            assert b not in t, f"{p.name} contiene {b}"
        if p.name == "resumen.py":
            assert "nunca loguea la key" in low or "nunca la imprime" in low
            assert "print(" not in t
    pap = (ROOT / "flow_lexa" / "papelera.py").read_text(encoding="utf-8")
    assert "_es_dentro_sin_seguir" in pap
    assert "_eliminar_arbol_seguro" in pap
    assert "islink" in pap


def test_permisos_db_600_en_conectar():
    src = (ROOT / "flow_lexa" / "store.py").read_text(encoding="utf-8")
    assert "0o600" in src
    assert "0o700" in src
    grab = (ROOT / "flow_lexa" / "grabador.py").read_text(encoding="utf-8")
    assert "0o700" in grab
    assert "AVISO_CONSENTIMIENTO" in grab


def _env_home(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
    env["HOME"] = str(home)
    env["PATH"] = os.environ.get("PATH", "/usr/bin")
    env.pop("FLOW_LEXA_PREFIX", None)
    return env


def test_instalador_home_temporal_idempotente_y_purge():
    home = Path(tempfile.mkdtemp(prefix="flow-lexa-home."))
    env = _env_home(home)
    inst = [str(ROOT / "install.sh")]
    unin = [str(ROOT / "uninstall.sh")]
    try:
        r = subprocess.run(inst, cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stdout + r.stderr
        binp = home / ".local" / "bin" / "flow-lexa"
        app = home / ".local" / "share" / "flow-lexa-app"
        desk = home / ".local" / "share" / "applications" / "flow-lexa.desktop"
        svg = home / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "flow-lexa.svg"
        data = home / ".local" / "share" / "flow-lexa"
        assert binp.is_symlink() or binp.is_file()
        tbin = home / ".local" / "bin" / "t"
        assert tbin.is_symlink() or tbin.is_file()
        assert (app / "flow_lexa" / "__init__.py").is_file()
        assert desk.is_file()
        desk_txt = desk.read_text(encoding="utf-8")
        assert "Name=Lexa" in desk_txt
        # ruta absoluta: recién instalado ~/.local/bin puede no estar en el PATH de la sesión
        assert f"\nExec={binp}\n" in desk_txt and f"\nTryExec={binp}\n" in desk_txt
        assert svg.is_file()
        assert not data.exists()
        ver = subprocess.run(
            [str(binp), "--version"],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert ver.returncode == 0, ver.stderr
        assert ver.stdout.strip() == f"flow-lexa {VERSION}"

        r2 = subprocess.run(
            inst + ["--autostart"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert r2.returncode == 0, r2.stdout + r2.stderr
        auto = home / ".config" / "autostart" / "flow-lexa.desktop"
        assert auto.is_file()
        auto_txt = auto.read_text(encoding="utf-8")
        assert f"\nExec={binp} --background\n" in auto_txt
        assert f"\nTryExec={binp}\n" in auto_txt

        data.mkdir(parents=True)
        os.chmod(data, 0o700)
        db = data / "flow-lexa.db"
        db.write_text("no-tocar", encoding="utf-8")
        os.chmod(db, 0o600)
        (data / "llamadas").mkdir()
        os.chmod(data / "llamadas", 0o700)

        r3 = subprocess.run(unin, cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30)
        assert r3.returncode == 0, r3.stdout + r3.stderr
        assert not binp.exists()
        assert not tbin.exists()
        assert not app.exists()
        assert not desk.exists()
        assert not auto.exists()
        assert db.is_file() and db.read_text(encoding="utf-8") == "no-tocar"
        assert stat.S_IMODE(db.stat().st_mode) == 0o600

        r4 = subprocess.run(
            unin + ["--purge"],
            cwd=str(ROOT),
            env=env,
            input="no\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert db.is_file()

        r5 = subprocess.run(
            unin + ["--purge"],
            cwd=str(ROOT),
            env=env,
            input="delete calls\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert r5.returncode == 0, r5.stdout + r5.stderr
        assert not data.exists()
    finally:
        subprocess.run(unin, cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30)
        subprocess.run(
            unin + ["--purge"],
            cwd=str(ROOT),
            env=env,
            input="borrar llamadas\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        import shutil
        shutil.rmtree(home, ignore_errors=True)
