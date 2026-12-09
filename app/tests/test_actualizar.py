"""Actualizaciones con un botón. Fuentes falsas file:// (nunca internet), HOME y XDG en carpetas temporales."""
import io
import os
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flow_lexa import actualizar  # noqa: E402


def _entorno(tmp, instalada="1.3.0", remota=None):
    """Entorno aislado. Devuelve (tmp, inicio): `inicio` simula una instalación normal (sin .git)."""
    tmp = Path(tmp)
    os.environ["FLOW_LEXA_TEST"] = "1"
    os.environ["HOME"] = str(tmp / "home")
    os.environ["XDG_DATA_HOME"] = str(tmp / "data")
    os.environ["XDG_CACHE_HOME"] = str(tmp / "cache")
    os.environ["XDG_CONFIG_HOME"] = str(tmp / "config")
    for k in ("FLOW_LEXA_CONFIG", "VOZ_CONFIG", "LEXA_FUENTE_VERSION", "LEXA_FUENTE_TAR", "LEXA_PAQUETE_DIR"):
        os.environ.pop(k, None)
    os.environ["LEXA_PAQUETE_DIR"] = str(tmp / "sin-paquete")
    (tmp / "home").mkdir(exist_ok=True)
    if instalada:
        (tmp / "data" / "lexa").mkdir(parents=True, exist_ok=True)
        (tmp / "data" / "lexa" / "version").write_text(instalada + "\n")
    if remota is not None:
        f = tmp / "VERSION-remota"
        f.write_text(remota + "\n")
        os.environ["LEXA_FUENTE_VERSION"] = f.as_uri()
    inicio = tmp / "instalada" / "flow_lexa" / "actualizar.py"
    return tmp, inicio


def _tar_falso(tmp, version="1.4.0", install_ok=True, nombre="lexa.tar.gz"):
    """Tar como el de GitHub (carpeta raíz única) con un install.sh de mentira."""
    marca = Path(tmp) / "home" / "instalado.txt"
    script = "#!/usr/bin/env bash\n" + (
        f'echo "args=$* no_inter=$LEXA_NO_INTERACTIVO dir=$(pwd)" > "{marca}"\n'
        "read -t 1 x && echo 'LEYO STDIN' >> " + f'"{marca}"\n' + "exit 0\n"
        if install_ok else "echo 'algo salió mal' >&2\nexit 3\n")
    ruta = Path(tmp) / nombre
    with tarfile.open(ruta, "w:gz") as tf:
        for rel, datos, modo in (("lexa-agent-public-main/install.sh", script, 0o755),
                                 ("lexa-agent-public-main/VERSION", version + "\n", 0o644),
                                 ("lexa-agent-public-main/bin/lexa", "#!/bin/sh\necho lexa\n", 0o755)):
            b = datos.encode()
            ti = tarfile.TarInfo(rel)
            ti.size, ti.mode = len(b), modo
            tf.addfile(ti, io.BytesIO(b))
    os.environ["LEXA_FUENTE_TAR"] = ruta.as_uri()
    return marca


# ---------------------------------------------------------------- versiones
def test_comparacion_numerica_no_de_texto():
    assert actualizar.es_mayor("1.10.0", "1.9.0")      # de texto daría al revés
    assert actualizar.es_mayor("1.3.1", "1.3.0")
    assert actualizar.es_mayor("2.0.0", "1.99.99")
    assert not actualizar.es_mayor("1.3.0", "1.3.0")
    assert not actualizar.es_mayor("1.2.9", "1.3.0")
    assert not actualizar.es_mayor("basura", "1.3.0")
    assert actualizar.parsear("v1.4") == (1, 4, 0)
    assert actualizar.parsear("1.x.0") is None


def test_version_unica_en_archivo_VERSION():
    import flow_lexa
    raiz = ROOT.parent
    v = (raiz / "VERSION").read_text().strip()
    assert v and all(x.isdigit() for x in v.split("."))
    assert flow_lexa.__version__ == v


def test_version_instalada_lee_archivo_y_respeta_xdg():
    with tempfile.TemporaryDirectory() as t:
        tmp, _ = _entorno(t, instalada="1.2.5")
        assert actualizar.archivo_version() == tmp / "data" / "lexa" / "version"
        assert actualizar.version_instalada() == "1.2.5"
        (tmp / "data" / "lexa" / "version").write_text("roto")
        import flow_lexa
        assert actualizar.version_instalada() == flow_lexa.__version__


# ---------------------------------------------------------------- fuente remota
def test_sin_red_no_cuelga_ni_lanza():
    with tempfile.TemporaryDirectory() as t:
        _entorno(t)
        os.environ["LEXA_FUENTE_VERSION"] = "http://127.0.0.1:9/VERSION"   # nadie escucha
        t0 = time.time()
        assert actualizar.version_remota(timeout=2) is None
        assert time.time() - t0 < 5


def test_404_devuelve_none():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t)
        os.environ["LEXA_FUENTE_VERSION"] = (tmp / "no-existe").as_uri()
        assert actualizar.version_remota() is None
        assert actualizar.hay_nueva(inicio=inicio) is False


def test_version_basura_se_ignora():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, remota="<html>404: Not Found</html>")
        assert actualizar.version_remota() is None
        assert not actualizar.hay_nueva(inicio=inicio)


def test_version_igual_no_hay_nueva():
    with tempfile.TemporaryDirectory() as t:
        _, inicio = _entorno(t, instalada="1.3.0", remota="1.3.0")
        assert actualizar.version_remota() == "1.3.0"
        assert actualizar.hay_nueva(inicio=inicio) is False


def test_version_nueva_hay_nueva():
    with tempfile.TemporaryDirectory() as t:
        _, inicio = _entorno(t, instalada="1.9.0", remota="1.10.0")
        assert actualizar.hay_nueva(inicio=inicio) is True
        assert actualizar.nueva_version(inicio=inicio) == "1.10.0"


def test_fuente_se_puede_fijar_en_config_txt():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t)
        f = tmp / "remota-cfg"
        f.write_text("2.0.0\n")
        cfg = tmp / "config" / "voz"
        cfg.mkdir(parents=True)
        (cfg / "config.txt").write_text(f"OTRA=1\nLEXA_FUENTE_VERSION={f.as_uri()}\n")
        assert actualizar.fuente_version() == f.as_uri()
        assert actualizar.version_remota() == "2.0.0"
        os.environ["LEXA_FUENTE_VERSION"] = (tmp / "otra").as_uri()      # el entorno gana
        assert actualizar.fuente_version().endswith("/otra")
        os.environ.pop("LEXA_FUENTE_VERSION")
        os.environ.pop("LEXA_FUENTE_TAR", None)
        (cfg / "config.txt").write_text("")
        assert "raw.githubusercontent.com" in actualizar.fuente_version()
        assert "archive/refs/heads/main.tar.gz" in actualizar.fuente_tar()


# ---------------------------------------------------------------- copia de desarrollo
def test_copia_de_desarrollo_no_busca_ni_ofrece():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.0.0", remota="9.9.9")
        repo = tmp / "lexa-agent"
        (repo / ".git").mkdir(parents=True)
        dev = repo / "app" / "flow_lexa" / "actualizar.py"
        assert actualizar.es_copia_desarrollo(dev) is True
        assert actualizar.es_copia_desarrollo(inicio) is False
        assert actualizar.hay_nueva(inicio=dev) is False
        assert actualizar.buscar_si_toca(inicio=dev) is None
        assert not (tmp / "cache" / "lexa" / "ultima-busqueda.json").exists()   # ni siquiera miró
        ok, msg = actualizar.actualizar(inicio=dev)
        assert not ok and msg
        # un repo git que ES la fuente instalada no es copia de desarrollo
        fuente = tmp / "data" / "lexa" / "fuente"
        (fuente / ".git").mkdir(parents=True)
        assert actualizar.es_copia_desarrollo(fuente / "app" / "flow_lexa" / "x.py") is False


def test_app_copiada_desde_repo_de_desarrollo_no_ofrece():
    """La app corre copiada (sin .git) pero se instaló desde ~/lexa-agent: nunca pisarla con lo publicado."""
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.0.0", remota="9.9.9")
        copia = tmp / "home/.local/share/flow-lexa-app/flow_lexa/actualizar.py"
        assert actualizar.es_copia_desarrollo(copia) is False
        repo = tmp / "lexa-agent"
        (repo / ".git").mkdir(parents=True)
        (tmp / "config/voz").mkdir(parents=True, exist_ok=True)
        (tmp / "config/voz/repo").write_text(str(repo) + "\n")
        assert actualizar.es_copia_desarrollo(copia) is True
        assert actualizar.hay_nueva(inicio=copia) is False
        # instalada con el instalador de un clic: repo = la fuente, sin .git → sí ofrece
        fuente = tmp / "data/lexa/fuente"
        fuente.mkdir(parents=True, exist_ok=True)
        (tmp / "config/voz/repo").write_text(str(fuente) + "\n")
        assert actualizar.es_copia_desarrollo(copia) is False


# ---------------------------------------------------------------- 24 horas
def test_busca_una_vez_cada_24_horas():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0", remota="1.4.0")
        ahora = 1_800_000_000.0
        assert actualizar.buscar_si_toca(ahora=ahora, inicio=inicio) == "1.4.0"
        # el servidor "cambia": dentro de las 24 h no se vuelve a mirar (repite lo ya encontrado)
        (tmp / "VERSION-remota").write_text("1.5.0\n")
        assert actualizar.buscar_si_toca(ahora=ahora + 3600, inicio=inicio) == "1.4.0"
        assert actualizar.buscar_si_toca(ahora=ahora + 23 * 3600, inicio=inicio) == "1.4.0"
        # pasadas las 24 h mira de nuevo
        assert actualizar.buscar_si_toca(ahora=ahora + 25 * 3600, inicio=inicio) == "1.5.0"
        # forzar (botón «Buscar ahora») se salta el límite
        (tmp / "VERSION-remota").write_text("1.6.0\n")
        assert actualizar.buscar_si_toca(forzar=True, ahora=ahora + 25 * 3600 + 5, inicio=inicio) == "1.6.0"
        assert (tmp / "cache" / "lexa" / "ultima-busqueda.json").is_file()


def test_busqueda_fallida_tambien_cuenta_y_no_muestra_nada():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t)
        os.environ["LEXA_FUENTE_VERSION"] = (tmp / "no-hay").as_uri()
        assert actualizar.buscar_si_toca(ahora=1_800_000_000.0, inicio=inicio) is None
        (tmp / "VERSION-remota").write_text("1.4.0\n")
        os.environ["LEXA_FUENTE_VERSION"] = (tmp / "VERSION-remota").as_uri()
        assert actualizar.buscar_si_toca(ahora=1_800_000_100.0, inicio=inicio) is None   # todavía no toca


# ---------------------------------------------------------------- una notificación por versión
def test_una_sola_notificacion_por_version():
    with tempfile.TemporaryDirectory() as t:
        _entorno(t)
        mandadas = []

        def enviar(titulo, cuerpo):
            mandadas.append((titulo, cuerpo))
            return True
        assert actualizar.avisar_una_vez("1.4.0", "T", "C", enviar=enviar) is True
        assert actualizar.avisar_una_vez("1.4.0", "T", "C", enviar=enviar) is False
        assert actualizar.avisar_una_vez("1.4.0", "T", "C", enviar=enviar) is False
        assert actualizar.avisar_una_vez("1.5.0", "T", "C", enviar=enviar) is True   # otra versión: avisa
        assert len(mandadas) == 2


def test_si_no_se_pudo_notificar_se_reintenta():
    with tempfile.TemporaryDirectory() as t:
        _entorno(t)
        assert actualizar.avisar_una_vez("1.4.0", "T", "C", enviar=lambda *a: False) is False
        assert actualizar.avisar_una_vez("1.4.0", "T", "C", enviar=lambda *a: True) is True


# ---------------------------------------------------------------- actualizar()
def test_actualizar_exito():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0")
        marca = _tar_falso(tmp, "1.4.0", install_ok=True)
        fuente = tmp / "data" / "lexa" / "fuente"
        fuente.mkdir(parents=True)
        (fuente / "viejo.txt").write_text("v1")
        pasos = []
        ok, msg = actualizar.actualizar(lambda f, c: pasos.append((f, c)), inicio=inicio)
        assert ok, msg
        assert [c for _, c in pasos][0] == "bajando" and pasos[-1] == (1.0, "listo")
        assert "instalando" in [c for _, c in pasos]
        assert [f for f, _ in pasos] == sorted(f for f, _ in pasos)
        txt = marca.read_text()
        assert ("args=--si-atajos" in txt or "args=--sin-atajos" in txt) and "no_inter=1" in txt and "LEYO STDIN" not in txt
        assert (fuente / "install.sh").is_file() and (fuente / "VERSION").read_text().strip() == "1.4.0"
        assert not (fuente / "viejo.txt").exists()                       # la vieja se reemplazó
        assert actualizar.version_instalada() == "1.4.0"
        sobras = [p.name for p in (tmp / "data" / "lexa").iterdir()]
        assert sorted(sobras) == ["fuente", "version"], sobras           # sin temporales ni copia vieja


def test_actualizar_deja_comando_lexa_apuntando_a_la_fuente():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t)
        _tar_falso(tmp, "1.4.0")
        bin_ = tmp / "home" / ".local" / "bin"
        bin_.mkdir(parents=True)
        # install.sh de verdad deja el link apuntando a la carpeta temporal: lo simulamos apuntando a ./bin/lexa
        script = "#!/usr/bin/env bash\nln -sfn \"$(pwd)/bin/lexa\" \"$HOME/.local/bin/lexa\"\n"
        with tarfile.open(tmp / "lexa2.tar.gz", "w:gz") as tf:
            for rel, d, modo in (("x/install.sh", script, 0o755), ("x/VERSION", "1.4.0\n", 0o644),
                                 ("x/bin/lexa", "#!/bin/sh\n", 0o755)):
                ti = tarfile.TarInfo(rel)
                ti.size, ti.mode = len(d.encode()), modo
                tf.addfile(ti, io.BytesIO(d.encode()))
        os.environ["LEXA_FUENTE_TAR"] = (tmp / "lexa2.tar.gz").as_uri()
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert ok, msg
        destino = Path(os.readlink(bin_ / "lexa"))
        assert destino == tmp / "data" / "lexa" / "fuente" / "bin" / "lexa"
        assert destino.exists()


def test_actualizar_falla_el_instalador_deja_todo_como_estaba():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0")
        _tar_falso(tmp, "1.4.0", install_ok=False)
        fuente = tmp / "data" / "lexa" / "fuente"
        fuente.mkdir(parents=True)
        (fuente / "viejo.txt").write_text("v1")
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert not ok
        assert msg == actualizar.ERR_INSTALAR
        for jerga in ("tar", "script", "repo", "commit", "exit", "código"):
            assert jerga not in msg.lower().split(), msg
        assert (fuente / "viejo.txt").read_text() == "v1" and not (fuente / "install.sh").exists()
        assert actualizar.version_instalada() == "1.3.0"
        assert sorted(p.name for p in (tmp / "data" / "lexa").iterdir()) == ["fuente", "version"]


def test_actualizar_sin_red_o_404_da_mensaje_simple():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t)
        os.environ["LEXA_FUENTE_TAR"] = (tmp / "no-existe.tar.gz").as_uri()
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert not ok and msg == actualizar.ERR_SIN_RED
        os.environ["LEXA_FUENTE_TAR"] = "http://127.0.0.1:9/x.tar.gz"
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert not ok and msg == actualizar.ERR_SIN_RED
        assert actualizar.version_instalada() == "1.3.0"


def test_actualizar_archivo_roto_o_peligroso():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t)
        roto = tmp / "roto.tar.gz"
        roto.write_bytes(b"esto no es un tar")
        os.environ["LEXA_FUENTE_TAR"] = roto.as_uri()
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert not ok and msg == actualizar.ERR_ARCHIVO
        mal = tmp / "mal.tar.gz"
        with tarfile.open(mal, "w:gz") as tf:
            ti = tarfile.TarInfo("../afuera.txt")
            ti.size = 1
            tf.addfile(ti, io.BytesIO(b"x"))
        os.environ["LEXA_FUENTE_TAR"] = mal.as_uri()
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert not ok and not (tmp / "data" / "afuera.txt").exists() and not (tmp / "afuera.txt").exists()
        sin = tmp / "sin.tar.gz"
        with tarfile.open(sin, "w:gz") as tf:
            ti = tarfile.TarInfo("a/leeme.txt")
            ti.size = 1
            tf.addfile(ti, io.BytesIO(b"x"))
        os.environ["LEXA_FUENTE_TAR"] = sin.as_uri()
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert not ok and msg == actualizar.ERR_ARCHIVO


# ---------------------------------------------------------------- comando y doctor
def test_comando_comprobar_codigos_de_salida():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0", remota="1.4.0")
        # el comando usa el código real (copia de desarrollo): simulamos instalación normal
        original = actualizar.es_copia_desarrollo
        actualizar.es_copia_desarrollo = lambda inicio=None: False
        try:
            o, e = io.StringIO(), io.StringIO()
            assert actualizar.cmd_actualizar(["--comprobar"], out=o, err=e) == 0 and "1.4.0" in o.getvalue()
            (tmp / "VERSION-remota").write_text("1.3.0\n")
            assert actualizar.cmd_actualizar(["--comprobar"], out=io.StringIO(), err=io.StringIO()) == 1
            os.environ["LEXA_FUENTE_VERSION"] = (tmp / "nada").as_uri()
            assert actualizar.cmd_actualizar(["--comprobar"], out=io.StringIO(), err=io.StringIO()) == 2
        finally:
            actualizar.es_copia_desarrollo = original


def test_comando_comprobar_en_copia_de_desarrollo_dice_no_hay():
    with tempfile.TemporaryDirectory() as t:
        _entorno(t, instalada="1.0.0", remota="9.9.9")
        assert actualizar.es_copia_desarrollo() is True     # estos tests corren desde el repo git
        assert actualizar.cmd_actualizar(["--comprobar"], out=io.StringIO(), err=io.StringIO()) == 1


def test_doctor_fila_de_version_sin_internet_en_test():
    from flow_lexa import doctor
    with tempfile.TemporaryDirectory() as t:
        _entorno(t)
        os.environ["LEXA_FUENTE_VERSION"] = "http://127.0.0.1:9/VERSION"
        os.environ.pop("LEXA_FUENTE_VERSION")
        original = actualizar.version_remota
        actualizar.version_remota = lambda *a, **k: (_ for _ in ()).throw(AssertionError("salió a internet"))
        try:
            it = doctor._chequeo_version()
        finally:
            actualizar.version_remota = original
        assert it["nombre"] == "Versión de Lexa" and it["estado"] == "ok"
        assert "1.3.0" in it["detalle"]


def test_doctor_fila_de_version_nueva_y_al_dia():
    from flow_lexa import doctor
    with tempfile.TemporaryDirectory() as t:
        tmp, _ = _entorno(t, instalada="1.3.0", remota="1.4.0")
        original = actualizar.es_copia_desarrollo
        actualizar.es_copia_desarrollo = lambda inicio=None: False
        try:
            it = doctor._chequeo_version()
            assert it["estado"] == "aviso" and "hay una nueva: 1.4.0" in it["detalle"]
            (tmp / "VERSION-remota").write_text("1.3.0\n")
            assert "al día" in doctor._chequeo_version()["detalle"]
            os.environ["LEXA_FUENTE_VERSION"] = (tmp / "nada").as_uri()
            assert "no se pudo comprobar" in doctor._chequeo_version()["detalle"]
        finally:
            actualizar.es_copia_desarrollo = original


def test_textos_en_ambos_idiomas_y_sin_jerga():
    from flow_lexa import textos, textos_en
    claves = [k for k in vars(textos) if k.startswith(("ACT_", "DOC_VERSION"))]
    assert len(claves) >= 20
    for k in claves:
        assert k in textos_en.EN, k
    prohibidas = ("repo", "tar ", "commit", "script", "install.sh")
    for k in claves:
        v = getattr(textos, k).lower()
        assert not any(p in v for p in prohibidas), (k, v)


# ---------------------------------------------------------------- interfaz (banner, diálogo, Ajustes)
def _con_ventana(prueba):
    """Abre la ventana real con datos falsos y corre prueba(win, GLib, Gtk). Sin display: no hace nada."""
    if os.environ.get("FLOW_LEXA_SKIP_UI") == "1":
        return
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib, Gtk
    from tests.test_fase2 import _entorno as entorno_ui
    display = Gdk.Display.get_default()
    if display is None:
        Adw.init()
        display = Gdk.Display.get_default()
    if display is None:
        return
    from flow_lexa.ventana import Ventana
    errores = []
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_ui(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.actualizar")

        def act(_app):
            win = Ventana(app)
            win.present()
            try:
                prueba(win, GLib, Gtk)
            except Exception as e:  # noqa: BLE001
                import traceback
                errores.append(traceback.format_exc())
            GLib.idle_add(app.quit)

        app.connect("activate", act)
        app.run([])
    assert not errores, "\n".join(errores)


def _bombear(GLib, hasta, segundos=5.0):
    fin = time.time() + segundos
    ctx = GLib.MainContext.default()
    while time.time() < fin and not hasta():
        ctx.iteration(False)
        time.sleep(0.01)
    return hasta()


def test_ui_banner_aparece_con_version_nueva_y_no_sin_ella():
    originales = (actualizar.buscar_si_toca, actualizar.avisar_una_vez)
    avisos = []

    def prueba(win, GLib, Gtk):
        assert win._banner_act.get_revealed() is False            # recién abierta: nada
        assert win._banner_act.get_title() == "Hay una versión nueva de Lexa"
        assert win._banner_act.get_button_label() == "Actualizar"
        # con versión nueva falsa: aparece (la búsqueda va en un hilo)
        actualizar.buscar_si_toca = lambda *a, **k: "9.9.9"
        actualizar.avisar_una_vez = lambda v, *a, **k: avisos.append(v) or True
        win._buscar_actualizacion()
        assert _bombear(GLib, lambda: win._banner_act.get_revealed())
        assert win._act_version == "9.9.9" and avisos == ["9.9.9"]
        # sin versión nueva: se esconde
        actualizar.buscar_si_toca = lambda *a, **k: None
        win._buscar_actualizacion()
        assert _bombear(GLib, lambda: not win._banner_act.get_revealed())
        # si la búsqueda explota, no pasa nada y no aparece nada
        def explota(*a, **k):
            raise RuntimeError("sin red")
        actualizar.buscar_si_toca = explota
        win._buscar_actualizacion()
        _bombear(GLib, lambda: False, 0.5)
        assert win._banner_act.get_revealed() is False
    try:
        _con_ventana(prueba)
    finally:
        actualizar.buscar_si_toca, actualizar.avisar_una_vez = originales


def test_ui_interruptor_apagado_no_busca_solo():
    from flow_lexa import ajustes
    llamadas = []
    original = actualizar.buscar_si_toca

    def prueba(win, GLib, Gtk):
        actualizar.buscar_si_toca = lambda *a, **k: llamadas.append(1) or "9.9.9"
        ajustes.guardar("avisar_actualizacion", "0")
        win._buscar_actualizacion_auto()
        _bombear(GLib, lambda: False, 0.4)
        assert not llamadas and not win._banner_act.get_revealed()
        ajustes.guardar("avisar_actualizacion", "1")
        win._buscar_actualizacion_auto()
        assert _bombear(GLib, lambda: win._banner_act.get_revealed())
    try:
        _con_ventana(prueba)
    finally:
        actualizar.buscar_si_toca = original


def test_ui_ajustes_tiene_interruptor_boton_y_version():
    def prueba(win, GLib, Gtk):
        from flow_lexa import ajustes
        assert ajustes.avisar_actualizacion() is True              # prendido por defecto
        win.mostrar("ajustes")
        textos = []

        def recorrer(w):
            if isinstance(w, Gtk.Label):
                textos.append(w.get_label() or "")
            if hasattr(w, "_texto"):
                textos.append(w._texto or "")
            if isinstance(w, Gtk.Button) and w.get_label():
                textos.append(w.get_label())
            h = w.get_first_child()
            while h is not None:
                recorrer(h)
                h = h.get_next_sibling()
        recorrer(win)
        junto = "\n".join(textos)
        assert "Avisarme cuando haya una versión nueva" in junto
        assert "Buscar ahora" in junto
        assert f"Versión instalada: {actualizar.version_instalada()}" in junto
    _con_ventana(prueba)


def test_ui_grabaciones_interruptor_resumir_solas():
    def prueba(win, GLib, Gtk):
        from flow_lexa import ajustes
        assert ajustes.resumir_llamadas_auto() is False            # apagado por defecto
        box = win._ajustes_notas()
        textos = []

        def recorrer(w):
            if isinstance(w, Gtk.Label):
                textos.append(w.get_label() or "")
            if hasattr(w, "_texto"):
                textos.append(w._texto or "")
            h = w.get_first_child()
            while h is not None:
                recorrer(h)
                h = h.get_next_sibling()
        recorrer(box)
        from flow_lexa import textos as tx
        assert tx.RESUMIR_AUTO_SW in "\n".join(textos)
        class _Sw:
            def __init__(self, v):
                self.v = v

            def get_active(self):
                return self.v
        win._al_resumir_auto(_Sw(True))
        assert ajustes.resumir_llamadas_auto() is True
        win._al_resumir_auto(_Sw(False))
        assert ajustes.resumir_llamadas_auto() is False
    _con_ventana(prueba)


def test_ui_dialogo_progreso_exito_y_error():
    original = actualizar.actualizar

    def prueba(win, GLib, Gtk):
        def bien(progreso=None, **k):
            for f, c in ((0.1, "bajando"), (0.6, "instalando"), (1.0, "listo")):
                progreso(f, c)
            return True, ""
        actualizar.actualizar = bien
        win._abrir_actualizar()
        assert _bombear(GLib, lambda: not win._act_ocupada)
        _bombear(GLib, lambda: False, 0.2)
        assert win._act_dlg.get_heading() == "Lexa se actualizó"
        assert win._act_dlg.has_response("reiniciar") and not win._act_dlg.has_response("reintentar")
        win._act_dlg.force_close()
        # falla: mensaje claro + Reintentar
        actualizar.actualizar = lambda progreso=None, **k: (False, actualizar.ERR_SIN_RED)
        win._abrir_actualizar()
        assert _bombear(GLib, lambda: not win._act_ocupada)
        _bombear(GLib, lambda: False, 0.2)
        assert win._act_dlg.get_heading() == "No se pudo actualizar"
        assert win._act_dlg.get_body() == actualizar.ERR_SIN_RED
        assert win._act_dlg.has_response("reintentar")
        win._act_dlg.force_close()
    try:
        _con_ventana(prueba)
    finally:
        actualizar.actualizar = original


def test_ventana_entra_en_pantallas_chicas():
    from flow_lexa.ventana import entrar_en_pantalla, VENTANA_MIN_W, VENTANA_MIN_H
    assert entrar_en_pantalla(1200, 800, (1600, 900)) == (1200, 720)   # Mint en la VM: antes quedaba en y=-110
    assert entrar_en_pantalla(1200, 800, (1366, 768)) == (1200, 588)
    assert entrar_en_pantalla(1300, 800, (1366, 768)) == (1206, 588)
    assert entrar_en_pantalla(1200, 800, (2560, 1440)) == (1200, 800)
    assert entrar_en_pantalla(1200, 800, None) == (1200, 800)
    assert entrar_en_pantalla(1200, 800, (800, 500)) == (VENTANA_MIN_W, VENTANA_MIN_H)


# ---------------------------------------------------------------- paquete del sistema (/usr/share/lexa)
def _paquete(tmp, version):
    d = Path(tmp) / "paquete"
    d.mkdir(exist_ok=True)
    (d / "VERSION").write_text(version + "\n")
    _tar_falso(tmp, version, nombre="paquete/lexa.tar.gz")      # deja LEXA_FUENTE_TAR apuntando acá: se pisa abajo
    os.environ.pop("LEXA_FUENTE_TAR", None)
    os.environ["LEXA_PAQUETE_DIR"] = str(d)
    return d


def test_paquete_local_mayor_se_ofrece_y_se_usa_sin_internet():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0")
        os.environ["LEXA_FUENTE_VERSION"] = (tmp / "no-existe").as_uri()     # sin red
        d = _paquete(tmp, "1.4.0")
        assert actualizar.nueva_version(inicio=inicio) == "1.4.0"
        assert actualizar.mejor_fuente() == ("1.4.0", (d / "lexa.tar.gz").as_uri())
        marca = tmp / "home" / "instalado.txt"
        ok, msg = actualizar.actualizar(inicio=inicio)
        assert ok, msg
        assert marca.exists() and actualizar.version_instalada() == "1.4.0"


def test_paquete_local_igual_a_la_instalada_no_ofrece():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.4.0")
        os.environ["LEXA_FUENTE_VERSION"] = (tmp / "no-existe").as_uri()
        _paquete(tmp, "1.4.0")
        assert actualizar.nueva_version(inicio=inicio) is None
        assert actualizar.mejor_fuente() is None


def test_github_mas_nuevo_que_el_paquete_gana():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0", remota="1.5.0")
        _paquete(tmp, "1.4.0")
        v, url = actualizar.mejor_fuente()
        assert v == "1.5.0" and url == actualizar.fuente_tar()
        assert actualizar.nueva_version(inicio=inicio) == "1.5.0"


def test_paquete_igual_a_github_gana_el_local():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0", remota="1.4.0")
        d = _paquete(tmp, "1.4.0")
        assert actualizar.mejor_fuente() == ("1.4.0", (d / "lexa.tar.gz").as_uri())


def test_sin_paquete_se_usa_github_como_siempre():
    with tempfile.TemporaryDirectory() as t:
        tmp, inicio = _entorno(t, instalada="1.3.0", remota="1.4.0")
        assert actualizar.version_paquete() is None
        v, url = actualizar.mejor_fuente()
        assert v == "1.4.0" and url == actualizar.fuente_tar()
