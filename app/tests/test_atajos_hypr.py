"""Atajos de Lexa en Hyprland (sin pantalla, HOME temporal)."""
import pytest

from flow_lexa import atajos_hypr as ah


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FLOW_LEXA_DATA_DIR", str(tmp_path / "datos"))
    monkeypatch.delenv("FLOW_LEXA_BINDS", raising=False)
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)
    (tmp_path / ".config" / "hypr").mkdir(parents=True)
    return tmp_path


def hypr(home):
    return home / ".config" / "hypr"


LUA = 'local mainMod = "SUPER"\nhl.bind(mainMod .. " + Q", hl.dsp.exec_cmd("kitty"))\n'
CONF = "$mainMod = SUPER\nbind = $mainMod, Q, exec, kitty\n"


def poner(home, nombre, texto):
    (hypr(home) / nombre).write_text(texto)
    return hypr(home) / nombre


def correr(**kw):
    salida = []
    rc = ah.instalar(out=salida.append, **kw)
    return rc, salida


def test_lua_instala(home):
    main = poner(home, "hyprland.lua", LUA)
    rc, _ = correr(dictado="copilot")
    assert rc == 0
    assert main.read_text() == LUA + f"-- {ah.MARCA}\n{ah.LUA_LINEA}\n"
    b = (hypr(home) / "flow-lexa-binds.lua").read_text()
    assert 'hl.bind("F12", hl.dsp.exec_cmd(bin .. "voz --f12"))' in b
    assert 'hl.bind("SUPER + SHIFT + code:201", hl.dsp.exec_cmd(bin .. "voz-indicador"))' in b
    assert 'hl.bind("code:201", hl.dsp.exec_cmd(bin .. "voz-indicador soltar"), { release = true, ignore_mods = true })' in b
    assert "voz-isla --alternar" in b and "SUPER + SHIFT + L" in b
    assert "voz-historial" in b and "SUPER + SHIFT + H" in b


def test_conf_instala(home):
    main = poner(home, "hyprland.conf", CONF)
    correr(dictado="copilot")
    assert main.read_text().endswith(ah.CONF_LINEA + "\n")
    b = (hypr(home) / "flow-lexa-binds.conf").read_text()
    assert f"bind = , F12, exec, {home}/.local/bin/voz --f12" in b
    assert "bind = SUPER SHIFT, code:201, exec" in b
    assert "bindri = , code:201, exec" in b
    assert "bind = SUPER SHIFT, L, exec" in b and "voz-historial" in b


@pytest.mark.parametrize("nombre,texto", [("hyprland.lua", LUA), ("hyprland.conf", CONF)])
def test_idempotente(home, nombre, texto):
    main = poner(home, nombre, texto)
    correr(dictado="alt")
    primero = main.read_text()
    rc, salida = correr()
    assert main.read_text() == primero
    assert primero.count("flow-lexa-binds") == 1
    assert len(list(hypr(home).glob(nombre + ".bak-*"))) == 1


def test_backup_creado(home):
    main = poner(home, "hyprland.lua", LUA)
    correr(dictado="alt")
    baks = list(hypr(home).glob("hyprland.lua.bak-*"))
    assert len(baks) == 1 and baks[0].read_text() == LUA
    assert main.read_text() != LUA


def test_no_pisa_combinacion_lua(home):
    poner(home, "hyprland.lua",
          LUA + 'hl.bind(mainMod .. " + SHIFT + H", hl.dsp.exec_cmd("otra-cosa"))\n')
    rc, salida = correr(dictado="alt")
    b = (hypr(home) / "flow-lexa-binds.lua").read_text()
    assert "voz-historial" not in b and "voz-isla" in b
    assert any("SUPER + SHIFT + H" in s for s in salida)


def test_no_pisa_combinacion_conf_en_source(home):
    poner(home, "hyprland.conf", "$mod = SUPER\nsource = ~/.config/hypr/mis.conf\n")
    poner(home, "mis.conf", "bind = $mod ALT, D, exec, otra-cosa\nbind = , F12, exec, algo\n")
    rc, salida = correr(dictado="alt")
    b = (hypr(home) / "flow-lexa-binds.conf").read_text()
    assert "voz-indicador" not in b and "voz --f12" not in b
    assert "voz-historial" in b
    assert len(salida) >= 3  # dos omitidos + listo


def test_con_y_sin_copilot(home):
    poner(home, "hyprland.lua", LUA)
    correr(copilot=True)
    b = (hypr(home) / "flow-lexa-binds.lua").read_text()
    assert "code:201" in b and "SUPER + ALT + D" not in b
    assert ah.ajustes.leer("tecla_dictado") == "copilot"
    ah.quitar(out=lambda s: None)
    ah.ajustes.guardar("tecla_dictado", "")
    correr(copilot=False)
    b = (hypr(home) / "flow-lexa-binds.lua").read_text()
    assert 'hl.bind("SUPER + ALT + D", hl.dsp.exec_cmd(bin .. "voz-indicador"))' in b
    assert 'hl.bind("D", hl.dsp.exec_cmd(bin .. "voz-indicador soltar"), { release = true, ignore_mods = true })' in b
    assert "code:201" not in b
    assert ah.ajustes.leer("tecla_dictado") == "alt"


def test_forzar_dictado(home):
    poner(home, "hyprland.conf", CONF)
    correr(dictado="alt")
    correr(dictado="copilot")
    assert "code:201" in (hypr(home) / "flow-lexa-binds.conf").read_text()
    assert ah.ajustes.leer("tecla_dictado") == "copilot"


def test_detectar_copilot(tmp_path):
    def blq(nombre, key):
        return f'N: Name="{nombre}"\nH: Handlers=sysrq kbd event3\nB: KEY={key}\n\n'
    sin = "0 0 0 0 0 0 0"
    p = tmp_path / "devices"
    p.write_text(blq("Teclado normal", sin))
    assert ah.detectar_copilot(proc=p, nombres=[]) is False
    p.write_text(blq("Teclado con F23", "ffff 0 0 0 2 0 0 0"))
    assert ah.detectar_copilot(proc=p, nombres=[]) is True
    assert ah.detectar_copilot(proc=tmp_path / "nada", nombres=[]) is False


def test_ya_tiene_binds_no_hace_nada(home):
    main = poner(home, "hyprland.lua", LUA + 'hl.bind("SUPER + SHIFT + code:201", '
                 'hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/voz-indicador"))\n')
    antes = main.read_text()
    rc, salida = correr()
    assert main.read_text() == antes
    assert not (hypr(home) / "flow-lexa-binds.lua").exists()


@pytest.mark.parametrize("nombre,texto", [("hyprland.lua", LUA), ("hyprland.conf", CONF)])
def test_quitar_deja_todo_como_estaba(home, nombre, texto):
    main = poner(home, nombre, texto)
    correr(dictado="alt")
    ah.quitar(out=lambda s: None)
    assert main.read_text() == texto
    assert not (hypr(home) / f"flow-lexa-binds.{nombre[-3:]}").exists()
    assert list(hypr(home).glob(nombre + ".bak-*"))


def test_sin_config_no_hace_nada(home, monkeypatch):
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "prueba")  # en Hyprland sin config: no inventa nada
    rc, salida = correr()
    assert rc == 1 and not list(hypr(home).iterdir())


def test_lua_preferido_si_hay_las_dos(home):
    poner(home, "hyprland.lua", LUA)
    poner(home, "hyprland.conf", CONF)
    correr(dictado="alt")
    assert (hypr(home) / "flow-lexa-binds.lua").exists()
    assert not (hypr(home) / "flow-lexa-binds.conf").exists()


def test_cli(home, capsys):
    poner(home, "hyprland.lua", LUA)
    assert ah.cmd_atajos(["instalar", "--dictado", "alt"]) == 0
    assert ah.cmd_atajos(["mostrar"]) == 0
    assert "SUPER + ALT + D" in capsys.readouterr().out


def test_tecla_lexa_aplicar_reescribe_archivo_completo(home, monkeypatch):
    from flow_lexa import tecla_lexa
    poner(home, "hyprland.lua", LUA)
    monkeypatch.setattr(tecla_lexa, "recargar", lambda: True)
    correr(dictado="alt")
    tecla_lexa.aplicar("SUPER+F10")
    b = (hypr(home) / "flow-lexa-binds.lua").read_text()
    assert 'hl.bind("SUPER + F10", hl.dsp.exec_cmd(bin .. "voz --f12"))' in b
    assert "voz-historial" in b


def test_no_duplica_binds_de_lexa_ya_puestos(home):
    """Si la config ya tiene el dictado y el historial de Lexa a mano, no se repiten (se dispararían dos veces)."""
    poner(home, "hyprland.lua",
          'hl.bind("SUPER + SHIFT + code:201", hl.dsp.exec_cmd("~/.local/bin/voz-indicador"))\n'
          'hl.bind("SUPER + SHIFT + H", hl.dsp.exec_cmd("~/.local/bin/voz-historial"))\n'
          'dofile(os.getenv("HOME") .. "/.config/hypr/flow-lexa-binds.lua")\n')
    correr(copilot=True)
    texto = (home / ".config/hypr/flow-lexa-binds.lua").read_text()
    assert "voz --f12" in texto
    assert "code:201" not in texto
    assert "voz-historial" not in texto
