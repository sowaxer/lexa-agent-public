"""Atajos fuera de Hyprland: GNOME por gsettings (de mentira) y lista manual para el resto. No toca tu escritorio."""
import os
import types
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["FLOW_LEXA_TEST"] = "1"
os.environ.setdefault("FLOW_LEXA_IDIOMA", "es")

from flow_lexa import atajos_escritorio as A  # noqa: E402
from flow_lexa import distro  # noqa: E402


class GSettingsFalso:
    def __init__(self, lista="['/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/']"):
        self.lista, self.valores, self.llamadas = lista, {}, []

    def __call__(self, args):
        self.llamadas.append(args)
        if args[1] == "get" or args[1] == "list-keys":
            return subprocess.CompletedProcess(args, 0, self.lista + "\n", "")
        if args[1] == "set" and args[3] == "custom-keybindings":
            self.lista = args[4]
        elif args[1] == "set":
            self.valores[(args[2], args[3])] = args[4]
        elif args[1] == "reset-recursively":
            self.valores = {k: v for k, v in self.valores.items() if k[0] != args[2]}
        return subprocess.CompletedProcess(args, 0, "", "")


def test_combo_gnome():
    assert A.combo_gnome("SUPER + SHIFT + L") == "<Super><Shift>l"
    assert A.combo_gnome("F12") == "F12"
    assert A.combo_gnome("CTRL + ALT + F10") == "<Control><Alt>F10"


def test_es_gnome():
    assert A.es_gnome({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})
    assert not A.es_gnome({"XDG_CURRENT_DESKTOP": "KDE"})
    assert not A.es_gnome({"XDG_CURRENT_DESKTOP": "GNOME", "HYPRLAND_INSTANCE_SIGNATURE": "x"})


def test_instalar_y_quitar_gnome_respeta_los_tuyos():
    g = GSettingsFalso()
    assert A.instalar_gnome(g, tecla="F12") == 4
    assert "custom0" in g.lista and g.lista.count("lexa-") == 4
    f12 = [v for (esq, k), v in g.valores.items() if k == "binding" and v == "F12"]
    assert f12 and A.tiene_gnome(g)
    cmds = [v for (esq, k), v in g.valores.items() if k == "command"]
    assert any(c.endswith("voz --f12") for c in cmds) and all(os.path.isabs(c.split()[0]) for c in cmds)
    A.instalar_gnome(g, tecla="F12")  # otra vez: no duplica
    assert g.lista.count("lexa-") == 4
    assert A.quitar_gnome(g) == 4
    assert "lexa-" not in g.lista and "custom0" in g.lista and not g.valores


def test_otros_escritorios_dan_la_lista():
    salida = []
    assert A.instalar(out=salida.append, env={"XDG_CURRENT_DESKTOP": "LXQt"}) == 0
    assert "voz --f12" in salida[0] and "SUPER+SHIFT+L" in salida[0]


def test_actual_reconoce_cada_escritorio():
    casos = {"XFCE": "xfce", "MATE": "mate", "X-Cinnamon": "cinnamon", "KDE": "kde", "ubuntu:GNOME": "gnome",
             "LXQt": None, "Hyprland": None}
    for crudo, ident in casos.items():
        e = A.actual({"XDG_CURRENT_DESKTOP": crudo})
        assert (e.id if e else None) == ident, crudo
    assert A.actual({"XDG_CURRENT_DESKTOP": "XFCE", "HYPRLAND_INSTANCE_SIGNATURE": "x"}) is None
    assert not A.es_mate({"XDG_CURRENT_DESKTOP": "ultimate"})


class XfconfFalso:
    def __init__(self, props=None):
        self.props = dict(props or {})

    def __call__(self, args):
        assert args[:3] == ["xfconf-query", "-c", A.XFCE_CANAL]
        a = args[3:]
        out = ""
        if a == ["-l", "-v"]:
            out = "".join(f"{k} {v}\n" for k, v in sorted(self.props.items()))
        elif a[0] == "-r":
            self.props.pop(a[2], None)
        elif "-s" in a:
            self.props[a[a.index("-p") + 1]] = a[a.index("-s") + 1]
        return types.SimpleNamespace(returncode=0, stdout=out, stderr="")


def test_xfce_instala_quita_y_devuelve_el_tuyo(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    x = XfconfFalso({"/commands/custom/<Super>t": "exo-open --launch TerminalEmulator",
                     "/commands/custom/<Super>r/startup-notify": "true",
                     "/commands/custom/F12": "xfce4-terminal --drop-down"})
    assert A.instalar_xfce(x, tecla="F12") == 5
    assert x.props["/commands/custom/F12"].endswith("voz --f12")
    assert x.props["/commands/custom/<Super><Alt>d"].endswith("voz-indicador")
    assert A.tiene_xfce(x)
    A.instalar_xfce(x, tecla="F12")      # otra vez: no duplica ni pierde el anterior guardado
    assert sum(v.startswith(os.sep) for v in x.props.values()) == 5
    assert A.quitar_xfce(x) == 5
    assert x.props["/commands/custom/F12"] == "xfce4-terminal --drop-down"     # el tuyo vuelve
    assert x.props["/commands/custom/<Super>t"] == "exo-open --launch TerminalEmulator"
    assert not A.tiene_xfce(x) and len(x.props) == 3


class DconfFalso:
    def __init__(self):
        self.vals = {}

    def __call__(self, args):
        out = ""
        if args[:2] == ["dconf", "list"]:
            out = "".join(sorted({k.split(":")[1][len(A.MATE_RAIZ):].split("/")[0] + "/\n" for k in self.vals}))
        elif args[:3] == ["dconf", "reset", "-f"]:
            self.vals = {k: v for k, v in self.vals.items() if not k.split(":")[1].startswith(args[3])}
        elif args[:2] == ["gsettings", "set"]:
            self.vals[args[2] + "#" + args[3]] = args[4]
        return types.SimpleNamespace(returncode=0, stdout=out, stderr="")


def test_mate_instala_y_quita():
    d = DconfFalso()
    d.vals[f"{A.MATE_ESQUEMA}:{A.MATE_RAIZ}custom0/#name"] = "el tuyo"
    assert A.instalar_mate(d, tecla="F12") == 5
    assert A.tiene_mate(d)
    acciones = {k: v for k, v in d.vals.items() if k.endswith("#action")}
    assert any(v.endswith("voz-indicador") for v in acciones.values())
    assert d.vals[f"{A.MATE_ESQUEMA}:{A.MATE_RAIZ}lexa-1/#binding"] == "F12"
    A.instalar_mate(d, tecla="F12")
    assert len([k for k in d.vals if k.endswith("#action")]) == 5
    assert A.quitar_mate(d) == 5
    assert list(d.vals) == [f"{A.MATE_ESQUEMA}:{A.MATE_RAIZ}custom0/#name"]


def test_combo_qt():
    assert A.combo_qt("F12") == 0x0100003B
    assert A.combo_qt("SUPER + SHIFT + L") == 0x10000000 | 0x02000000 | ord("L")
    assert A.combo_qt("CTRL + ALT + F10") == 0x04000000 | 0x08000000 | 0x01000039


def test_es_kde():
    assert A.es_kde({"XDG_CURRENT_DESKTOP": "KDE"})
    assert not A.es_kde({"XDG_CURRENT_DESKTOP": "KDE", "HYPRLAND_INSTANCE_SIGNATURE": "x"})
    assert not A.es_kde({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})


def test_instalar_y_quitar_kde(tmp_path=None):
    import tempfile
    apps = Path(tmp_path or tempfile.mkdtemp()) / "applications"
    llamadas = []
    corridas = []
    n = A.instalar_kde(llamar=lambda *a: llamadas.append(a), apps=apps, tecla="F12", run=corridas.append,
                       dictado=False)
    assert n == 4 and A.tiene_kde(apps)
    f12 = (apps / "net.local.lexa-1.desktop").read_text(encoding="utf-8")
    assert "Exec=" in f12 and "voz --f12" in f12 and "NoDisplay=true" in f12
    claves = [a for a in llamadas if a[0] == "setShortcutKeys"]
    assert claves[0][2][0] == "net.local.lexa-1.desktop" and claves[0][2][1] == "_launch"
    assert claves[0][3] == [([0x0100003B, 0, 0, 0],)]
    assert claves[0][4] == A.KDE_PRESENTE      # activo ya, sin cerrar la sesión
    llamadas.clear()
    assert A.quitar_kde(llamar=lambda *a: llamadas.append(a), apps=apps) == 4
    assert not A.tiene_kde(apps)
    assert {a[0] for a in llamadas} == {"setForeignShortcutKeys", "unRegister"}


def test_kde_suma_dictado_y_cae_a_foreign_si_no_hay_setShortcutKeys(tmp_path=None):
    import tempfile
    apps = Path(tmp_path or tempfile.mkdtemp()) / "applications"
    llamadas = []

    def llamar(*a):
        if a[0] == "setShortcutKeys":
            raise OSError("método desconocido")
        llamadas.append(a)
    n = A.instalar_kde(llamar=llamar, apps=apps, tecla="F12", run=lambda *_a: None, dictado=True)
    assert n == 5
    dictar = (apps / "net.local.lexa-2.desktop").read_text(encoding="utf-8")
    assert "voz-indicador" in dictar
    claves = [a for a in llamadas if a[0] == "setForeignShortcutKeys"]
    assert len(claves) == 5
    assert claves[1][3] == [([A.combo_qt("SUPER + ALT + D"), 0, 0, 0],)]
    # sin dictado después: el 5.º .desktop sobra y se va
    A.instalar_kde(llamar=lambda *a: None, apps=apps, tecla="F12", run=lambda *_a: None, dictado=False)
    assert sorted(f.name for f in apps.glob("net.local.lexa-*.desktop")) == [f"net.local.lexa-{i}.desktop" for i in range(1, 5)]


def test_kde_reintenta_si_kwin_todavia_no_vio_los_desktop(tmp_path=None):
    import tempfile
    apps = Path(tmp_path or tempfile.mkdtemp()) / "applications"
    vistas = {"n": 0}
    llamadas = []

    def llamar(*a):
        llamadas.append(a[0])
        if a[0] == "getComponent":
            vistas["n"] += 1
            if vistas["n"] <= 5:          # la primera vuelta kglobalaccel no los conoce
                raise OSError("org.kde.kglobalaccel.NoSuchComponent")
    esperas = []
    n = A.instalar_kde(llamar=llamar, apps=apps, tecla="F12", run=lambda *_a: None, dictado=True,
                       esperar=esperas.append)
    assert n == 5 and esperas == [1]
    assert llamadas.count("setShortcutKeys") == 10      # dos vueltas de 5


def test_kde_no_se_cuelga_si_kglobalaccel_nunca_los_ve(tmp_path=None):
    import tempfile
    apps = Path(tmp_path or tempfile.mkdtemp()) / "applications"

    def llamar(*a):
        if a[0] == "getComponent":
            raise OSError("NoSuchComponent")
    esperas = []
    assert A.instalar_kde(llamar=llamar, apps=apps, tecla="F12", run=lambda *_a: None, dictado=False,
                          intentos=3, esperar=esperas.append) == 4
    assert esperas == [1, 1]


def test_hyprwhspr_lee_teclado(tmp_path=None):
    import tempfile
    d = Path(tmp_path or tempfile.mkdtemp())
    (d / "c.json").write_text('{"external_bindings": false}', encoding="utf-8")
    assert A.hyprwhspr_lee_teclado(d / "c.json") is True
    (d / "c.json").write_text('{"external_bindings": true}', encoding="utf-8")
    assert A.hyprwhspr_lee_teclado(d / "c.json") is False
    assert A.hyprwhspr_lee_teclado(d / "no-existe.json") is False


def test_instalar_en_kde_sin_kglobalaccel_da_la_lista(monkeypatch=None):
    salida = []
    viejo = A.instalar_kde
    A.instalar_kde = lambda: (_ for _ in ()).throw(OSError("sin d-bus"))
    try:
        assert A.instalar(out=salida.append, env={"XDG_CURRENT_DESKTOP": "KDE"}) == 0
    finally:
        A.instalar_kde = viejo
    assert "voz --f12" in salida[-1]


def test_distro_comandos():
    w = lambda nombres: (lambda x: "/usr/bin/" + x if x in nombres else None)  # noqa: E731
    assert distro.gestor(w({"apt-get"})) == "apt"
    assert distro.comando_instalar("ydotool", w({"dnf"})) == "sudo dnf install ydotool"
    assert distro.comando_instalar("python-cairo", w({"apt-get"})) == "sudo apt install python3-gi-cairo"
    assert distro.comando_hyprwhspr(w({"pacman", "yay"})) == "yay -S hyprwhspr"
    assert "hyprwhspr.com/install.sh" in distro.comando_hyprwhspr(w({"zypper"}))


class CinnamonFalso:
    """gsettings de Cinnamon: custom-list guarda ids y binding es una lista."""
    def __init__(self, lista="['__dummy__', 'custom0']"):
        self.lista, self.valores, self.orden = lista, {}, []

    def __call__(self, args):
        if args[1] == "get" or args[1] == "list-keys":
            return subprocess.CompletedProcess(args, 0, self.lista + "\n", "")
        if args[1] == "set" and args[3] == "custom-list":
            self.lista = args[4]
            self.orden.append("lista")
        elif args[1] == "set":
            self.valores[(args[2], args[3])] = args[4]
            self.orden.append(args[3])
        elif args[1] == "reset-recursively":
            self.valores = {k: v for k, v in self.valores.items() if k[0] != args[2]}
        return subprocess.CompletedProcess(args, 0, "", "")


def test_es_cinnamon():
    assert A.es_cinnamon({"XDG_CURRENT_DESKTOP": "X-Cinnamon"})
    assert not A.es_gnome({"XDG_CURRENT_DESKTOP": "X-Cinnamon"})
    assert not A.es_cinnamon({"XDG_CURRENT_DESKTOP": "X-Cinnamon", "HYPRLAND_INSTANCE_SIGNATURE": "x"})


def test_instalar_y_quitar_cinnamon_respeta_los_tuyos():
    c = CinnamonFalso()
    assert A.instalar_cinnamon(c, tecla="F12") == 5
    assert "'__dummy__'" in c.lista and "'custom0'" in c.lista and c.lista.count("custom-lexa-") == 5
    assert c.orden[-1] == "lista"  # la lista al final: Cinnamon recarga con los valores ya puestos
    binds = {v for (esq, k), v in c.valores.items() if k == "binding"}
    assert "['F12']" in binds and "['<Super><Alt>d']" in binds
    cmds = [v for (esq, k), v in c.valores.items() if k == "command"]
    assert any(x.endswith("voz-indicador") for x in cmds) and all(os.path.isabs(x.split()[0]) for x in cmds)
    assert all(esq.startswith(A.CIN_ESQUEMA + ":" + A.CIN_RAIZ) and esq.endswith("/") for esq, _ in c.valores)
    assert A.tiene_cinnamon(c)
    A.instalar_cinnamon(c, tecla="F12")  # otra vez: no duplica
    assert c.lista.count("custom-lexa-") == 5
    assert A.quitar_cinnamon(c) == 5
    assert "custom-lexa-" not in c.lista and "'custom0'" in c.lista and not c.valores
    assert not A.tiene_cinnamon(c)


def test_instalar_en_cinnamon_usa_gsettings():
    c, salida = CinnamonFalso("@as []"), []
    assert A.instalar(out=salida.append, run=c, env={"XDG_CURRENT_DESKTOP": "X-Cinnamon"}) == 0
    assert c.lista.count("custom-lexa-") == 5 and "Cinnamon" in salida[0]


def test_budgie_usa_su_esquema_con_ids_custom_y_dictado():
    g = GSettingsFalso(lista="@as []")
    assert A.instalar_budgie(g, tecla="F12") == 5
    assert all(c[2] == A.BUD_LISTA for c in g.llamadas if c[1] in ("get",) or c[3] == "custom-keybindings")
    assert g.lista.count("/custom-lexa-") == 5 and A.BUD_RAIZ in g.lista
    assert any(v.endswith("voz-indicador") for (esq, k), v in g.valores.items() if k == "command")
    assert A.tiene_budgie(g) and not A.tiene_gnome(GSettingsFalso())
    assert A.quitar_budgie(g) == 5 and g.lista == "[]" and not g.valores


def test_combo_sway():
    assert A.combo_sway("F12") == "F12"
    assert A.combo_sway("SUPER + SHIFT + L") == "Mod4+Mod1+l"
    assert A.combo_sway("SUPER + ALT + D") == "Mod4+Mod1+d"


def test_sway_con_config_propia_sin_config_d(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "sway").mkdir()
    cfg = tmp_path / "sway" / "config"
    cfg.write_text("set $mod Mod4\nbindsym $mod+Shift+c reload\n")
    llamadas = []
    assert A.instalar_sway(run=llamadas.append, tecla="F12") == 5
    conf = (tmp_path / "sway" / "config.d" / "60-lexa.conf").read_text()
    assert "bindsym --no-warn F12 exec" in conf and "Mod4+Mod1+d exec" in conf and "Shift" not in conf
    assert f"include {tmp_path}/sway/config.d/60-lexa.conf" in cfg.read_text()
    assert list((tmp_path / "sway").glob("config.bak-*")) and ["swaymsg", "reload"] in llamadas
    A.instalar_sway(run=llamadas.append, tecla="F12")          # otra vez: no duplica el include
    assert cfg.read_text().count("60-lexa.conf") == 1 and A.tiene_sway()
    assert A.quitar_sway(run=llamadas.append) == 5
    assert cfg.read_text() == "set $mod Mod4\nbindsym $mod+Shift+c reload\n" and not A.tiene_sway()


def test_sway_config_que_ya_incluye_config_d_no_se_toca(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "sway").mkdir()
    cfg = tmp_path / "sway" / "config"
    texto = 'include \'$(/usr/libexec/sway/layered-include "${XDG_CONFIG_HOME:-$HOME/.config}/sway/config.d/*.conf")\'\n'
    cfg.write_text(texto)
    A.instalar_sway(run=lambda a: None, tecla="F12")
    assert cfg.read_text() == texto and A.tiene_sway()


def test_cosmic_respeta_lo_tuyo_y_lo_devuelve(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    arch = tmp_path / "cosmic" / "com.system76.CosmicSettings.Shortcuts" / "v1" / "custom"
    arch.parent.mkdir(parents=True)
    # como lo guarda cosmic-settings: entradas en varias líneas; una tuya en F12 y otra que no choca
    arch.write_text('{\n    (\n        modifiers: [],\n        key: "F12",\n    ): Spawn("mi-cosa, con coma"),\n'
                    '    (modifiers: [Super], key: "t"): Spawn("cosmic-term"),\n}\n')
    assert A.instalar_cosmic(tecla="F12") == 5
    t = arch.read_text()
    assert 'key: "F12"): Spawn("' in t and "mi-cosa" not in t and 'Spawn("cosmic-term")' in t
    assert '(modifiers: [Ctrl, Alt], key: "l")' in t and '(modifiers: [Super, Alt], key: "d")' in t
    assert A.tiene_cosmic() and t.count("Spawn(") == 6
    A.instalar_cosmic(tecla="F12")                              # otra vez: igual, sin duplicar
    assert arch.read_text().count("Spawn(") == 6
    assert A.quitar_cosmic() == 5
    t = arch.read_text()
    assert "mi-cosa, con coma" in t and 'Spawn("cosmic-term")' in t and not A.tiene_cosmic()
    assert A.actual({"XDG_CURRENT_DESKTOP": "COSMIC"}).id == "cosmic"


def test_pantheon_usa_el_esquema_de_gnome_y_suma_dictado():
    env = {"XDG_CURRENT_DESKTOP": "Pantheon"}
    e = A.actual(env)
    assert e is not None and e.id == "pantheon" and e.dictado
    g = GSettingsFalso()
    assert A.instalar_pantheon(g, tecla="F12") == 5
    assert A.tiene_gnome(g)
    assert "<Super><Alt>d" in g.valores.values()
    assert A.quitar_gnome(g) == 5 and "lexa-" not in g.lista and "custom0" in g.lista
