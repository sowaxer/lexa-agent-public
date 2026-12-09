"""Atajos de Lexa fuera de Hyprland.

GNOME (y Budgie, que usa la misma config): se agregan como atajos personalizados con gsettings, sin tocar los
tuyos; `flow-lexa atajos quitar` los saca. Cinnamon (Linux Mint): igual, con org.cinnamon.desktop.keybindings
(custom-list + custom-lexa-N; Cinnamon solo recarga los que tienen "custom" en el nombre). Como hyprwhspr no deja
atajo de dictado en Cinnamon, ahí Lexa suma Super+Alt+D → voz-indicador. KDE Plasma: un .desktop oculto por atajo (net.local.lexa-N.desktop,
como los que crea Configuración del sistema) registrado en kglobalaccel por D-Bus como "presente": andan al instante.
En KDE hyprwhspr tampoco deja su atajo (da instrucciones para cargarlo a mano): Lexa suma Super+Alt+D.
XFCE, Sway, COSMIC y el resto: Lexa no edita su config; da la lista exacta para cargarla en Configuración →
Teclado → Atajos personalizados.

F12 funciona como interruptor (apretás = empieza a escuchar; apretás otra vez = corta), así que no hace falta
"al soltar". El dictado lo maneja hyprwhspr con su propio atajo (hyprwhspr setup).
"""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from flow_lexa import textos as tx

LISTA = "org.gnome.settings-daemon.plugins.media-keys"
ESQUEMA = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
RAIZ = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
PREFIJO = "lexa-"
GNOME = ("gnome", "budgie", "ubuntu", "unity", "pop")
CIN_LISTA = "org.cinnamon.desktop.keybindings"
CIN_ESQUEMA = "org.cinnamon.desktop.keybindings.custom-keybinding"
CIN_RAIZ = "/org/cinnamon/desktop/keybindings/custom-keybindings/"
CIN_PREFIJO = "custom-lexa-"


def escritorio(env=None):
    from flow_lexa import arranque
    return arranque._escritorio(dict(env if env is not None else os.environ))


def es_gnome(env=None):
    e = dict(env if env is not None else os.environ)
    crudo = (e.get("XDG_CURRENT_DESKTOP") or e.get("XDG_SESSION_DESKTOP") or "").lower()
    return not e.get("HYPRLAND_INSTANCE_SIGNATURE") and any(g in crudo for g in GNOME)


def es_cinnamon(env=None):
    e = dict(env if env is not None else os.environ)
    crudo = (e.get("XDG_CURRENT_DESKTOP") or e.get("XDG_SESSION_DESKTOP") or "").lower()
    return not e.get("HYPRLAND_INSTANCE_SIGNATURE") and "cinnamon" in crudo


def _crudo(env):
    e = dict(env if env is not None else os.environ)
    if e.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return ""
    return (e.get("XDG_CURRENT_DESKTOP") or e.get("XDG_SESSION_DESKTOP") or "").lower()


def es_xfce(env=None):
    return "xfce" in _crudo(env)


def es_mate(env=None):
    return "mate" in _crudo(env).split(":")


def es_sway(env=None):
    return "sway" in _crudo(env)


def es_cosmic(env=None):
    return "cosmic" in _crudo(env)


def es_kde(env=None):
    e = dict(env if env is not None else os.environ)
    crudo = (e.get("XDG_CURRENT_DESKTOP") or e.get("XDG_SESSION_DESKTOP") or "").lower()
    return not e.get("HYPRLAND_INSTANCE_SIGNATURE") and ("kde" in crudo or "plasma" in crudo)


def _bin(nombre):
    """Ruta absoluta (los atajos de GNOME no siempre ven ~/.local/bin en el PATH)."""
    local = Path.home() / ".local" / "bin" / nombre
    return str(local) if local.exists() else (shutil.which(nombre) or str(local))


def lista(tecla=None, dictado=False):
    """[(nombre, combo estilo Lexa 'SUPER + SHIFT + L', comando)]. dictado: suma Super+Alt+D (sin atajo de hyprwhspr)."""
    from flow_lexa import tecla_lexa
    if not tecla:
        try:
            tecla = tecla_lexa.leer()
        except Exception:
            tecla = tecla_lexa.DEFECTO
    filas = [
        (tx.ATAJOS_N_LEXA, tecla, _bin("voz") + " --f12"),
        (tx.ATAJOS_N_CHARLA, "SUPER + SHIFT + L", _bin("voz-isla") + " --alternar"),
        (tx.ATAJOS_N_HISTORIAL, "SUPER + SHIFT + H", _bin("voz-historial")),
        (tx.ATAJOS_N_COMANDO, "SUPER + SHIFT + C", _bin("voz-comando")),
    ]
    if dictado:
        filas.insert(1, (tx.ATAJOS_N_DICTADO, tecla_lexa.leer_dictar() or tecla_lexa.DICTAR_DEFECTO,
                         _bin("voz-indicador")))
    return filas


def combo_gnome(combo):
    """'SUPER + SHIFT + L' -> '<Super><Shift>l'; 'F12' -> 'F12'."""
    mods = {"SUPER": "<Super>", "SHIFT": "<Shift>", "CTRL": "<Control>", "ALT": "<Alt>"}
    partes = [p.strip() for p in combo.split("+") if p.strip()]
    tecla = partes[-1]
    tecla = tecla.lower() if len(tecla) == 1 else tecla
    return "".join(mods.get(p.upper(), "") for p in partes[:-1]) + tecla


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=5)


# Budgie 10.10 (Wayland, labwc) tiene su propio esquema: su puente labwc_bridge.py lo copia al rc.xml de labwc y
# solo limpia ids que contengan "custom" (por eso custom-lexa-N). Budgie viejo (X11) usa el de GNOME.
BUD_LISTA = "org.buddiesofbudgie.settings-daemon.plugins.media-keys"
BUD_ESQUEMA = BUD_LISTA + ".custom-keybinding"
BUD_RAIZ = "/org/buddiesofbudgie/settings-daemon/plugins/media-keys/custom-keybindings/"
BUD_PREFIJO = "custom-lexa-"
_GNOME = (LISTA, ESQUEMA, RAIZ, PREFIJO, False)
_BUDGIE = (BUD_LISTA, BUD_ESQUEMA, BUD_RAIZ, BUD_PREFIJO, True)
# Pantheon (elementary OS) corre gsd-media-keys y usa el esquema de GNOME, pero hyprwhspr no deja atajo de dictado
# ahí: se suma Super+Alt+D → voz-indicador.
_PANTHEON = (LISTA, ESQUEMA, RAIZ, PREFIJO, True)


def _leer_lista(run, cfg=_GNOME):
    r = run(["gsettings", "get", cfg[0], "custom-keybindings"])
    if r.returncode != 0:
        raise OSError(r.stderr.strip() or "gsettings")
    t = r.stdout.strip()
    if t.startswith("@as"):
        t = t[3:].strip()
    return [x.strip().strip("'\"") for x in t.strip("[]").split(",") if x.strip()]


def _escribir_lista(rutas, run, cfg=_GNOME):
    valor = "[" + ", ".join(f"'{r}'" for r in rutas) + "]"
    run(["gsettings", "set", cfg[0], "custom-keybindings", valor])


def tiene_gnome(run=None, cfg=_GNOME):
    try:
        return any(cfg[3] in r for r in _leer_lista(run or _run, cfg))
    except (OSError, subprocess.SubprocessError):
        return False


def instalar_gnome(run=None, tecla=None, cfg=_GNOME):
    """Agrega (o actualiza) los atajos de Lexa; los demás quedan como estaban. Devuelve cuántos."""
    run = run or _run
    lista_k, esquema, raiz, prefijo, dictado = cfg
    rutas = [r for r in _leer_lista(run, cfg) if prefijo not in r]
    nuevos = []
    for i, (nombre, combo, cmd) in enumerate(lista(tecla, dictado=dictado), 1):
        ruta = f"{raiz}{prefijo}{i}/"
        for k, v in (("name", f"Lexa: {nombre}"), ("command", cmd), ("binding", combo_gnome(combo))):
            run(["gsettings", "set", f"{esquema}:{ruta}", k, v])
        nuevos.append(ruta)
    _escribir_lista(rutas + nuevos, run, cfg)
    return len(nuevos)


def quitar_gnome(run=None, cfg=_GNOME):
    run = run or _run
    try:
        rutas = _leer_lista(run, cfg)
    except (OSError, subprocess.SubprocessError):
        return 0
    nuestras = [r for r in rutas if cfg[3] in r]
    if not nuestras:
        return 0
    _escribir_lista([r for r in rutas if cfg[3] not in r], run, cfg)
    for r in nuestras:
        run(["gsettings", "reset-recursively", f"{cfg[1]}:{r}"])
    return len(nuestras)


def hay_esquema_budgie(run=None):
    try:
        r = (run or _run)(["gsettings", "list-keys", BUD_LISTA])
        return r.returncode == 0 and "custom-keybindings" in r.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def es_budgie(env=None):
    return "budgie" in _crudo(env)


def tiene_budgie(run=None):
    return tiene_gnome(run, _BUDGIE)


def instalar_budgie(run=None, tecla=None):
    return instalar_gnome(run, tecla, _BUDGIE)


def quitar_budgie(run=None):
    return quitar_gnome(run, _BUDGIE)


def es_pantheon(env=None):
    return "pantheon" in _crudo(env)


def instalar_pantheon(run=None, tecla=None):
    return instalar_gnome(run, tecla, _PANTHEON)


# ---------- Cinnamon (Linux Mint) ----------
def _leer_cin(run):
    r = run(["gsettings", "get", CIN_LISTA, "custom-list"])
    if r.returncode != 0:
        raise OSError(r.stderr.strip() or "gsettings")
    t = r.stdout.strip()
    if t.startswith("@as"):
        t = t[3:].strip()
    return [x.strip().strip("'\"") for x in t.strip("[]").split(",") if x.strip()]


def _escribir_cin(ids, run):
    run(["gsettings", "set", CIN_LISTA, "custom-list", "[" + ", ".join(f"'{i}'" for i in ids) + "]"])


def tiene_cinnamon(run=None):
    try:
        return any(i.startswith(CIN_PREFIJO) for i in _leer_cin(run or _run))
    except (OSError, subprocess.SubprocessError):
        return False


def instalar_cinnamon(run=None, tecla=None):
    """Como GNOME, pero binding es una lista y custom-list guarda ids. Suma el atajo de dictado. Devuelve cuántos."""
    run = run or _run
    ids = [i for i in _leer_cin(run) if not i.startswith(CIN_PREFIJO)]
    nuevos = []
    for n, (nombre, combo, cmd) in enumerate(lista(tecla, dictado=True), 1):
        ident = f"{CIN_PREFIJO}{n}"
        ruta = f"{CIN_ESQUEMA}:{CIN_RAIZ}{ident}/"
        run(["gsettings", "set", ruta, "name", f"Lexa: {nombre}"])
        run(["gsettings", "set", ruta, "command", cmd])
        run(["gsettings", "set", ruta, "binding", f"['{combo_gnome(combo)}']"])
        nuevos.append(ident)
    _escribir_cin(ids + nuevos, run)  # al final: Cinnamon recarga al cambiar la lista
    return len(nuevos)


def quitar_cinnamon(run=None):
    run = run or _run
    try:
        ids = _leer_cin(run)
    except (OSError, subprocess.SubprocessError):
        return 0
    nuestros = [i for i in ids if i.startswith(CIN_PREFIJO)]
    if not nuestros:
        return 0
    _escribir_cin([i for i in ids if not i.startswith(CIN_PREFIJO)], run)
    for i in nuestros:
        run(["gsettings", "reset-recursively", f"{CIN_ESQUEMA}:{CIN_RAIZ}{i}/"])
    return len(nuestros)


# ---------- atajos que pisan uno tuyo: se guarda el anterior y `quitar` lo devuelve ----------
def _previos_ruta():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "voz" / "atajos-previos.json"


def _leer_previos():
    import json
    try:
        return json.loads(_previos_ruta().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _guardar_previos(d):
    import json
    p = _previos_ruta()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _comandos_lexa():
    return {cmd for _n, _c, cmd in lista(dictado=True)}


# ---------- XFCE (Xubuntu) ----------
XFCE_CANAL = "xfce4-keyboard-shortcuts"
XFCE_RAIZ = "/commands/custom/"


def _leer_xfce(run):
    """{'<Super>t': 'exo-open ...'} de /commands/custom (sin las sub-propiedades como …/startup-notify)."""
    r = run(["xfconf-query", "-c", XFCE_CANAL, "-l", "-v"])
    if r.returncode != 0:
        raise OSError(r.stderr.strip() or "xfconf-query")
    props = {}
    for linea in r.stdout.splitlines():
        prop, _, valor = linea.partition(" ")
        if prop.startswith(XFCE_RAIZ) and "/" not in prop[len(XFCE_RAIZ):]:
            props[prop[len(XFCE_RAIZ):]] = valor.strip()
    return props


def tiene_xfce(run=None):
    try:
        cmds = _comandos_lexa()
        return any(v in cmds for v in _leer_xfce(run or _run).values())
    except (OSError, subprocess.SubprocessError):
        return False


def instalar_xfce(run=None, tecla=None):
    """Un atajo por propiedad /commands/custom/<combo> = comando. XFCE los toma al instante. Devuelve cuántos."""
    run = run or _run
    actuales = _leer_xfce(run)
    cmds = _comandos_lexa()
    for combo, cmd in list(actuales.items()):      # los nuestros viejos (p. ej. otra tecla de Lexa) se van
        if cmd in cmds:
            run(["xfconf-query", "-c", XFCE_CANAL, "-r", "-p", XFCE_RAIZ + combo])
            actuales.pop(combo)
    previos = _leer_previos()
    filas = lista(tecla, dictado=True)
    for _nombre, combo, cmd in filas:
        k = combo_gnome(combo)
        if k in actuales:
            previos.setdefault("xfce", {})[k] = actuales[k]
        run(["xfconf-query", "-c", XFCE_CANAL, "-p", XFCE_RAIZ + k, "-n", "-t", "string", "-s", cmd])
    if previos.get("xfce"):
        _guardar_previos(previos)
    return len(filas)


def quitar_xfce(run=None):
    run = run or _run
    try:
        actuales = _leer_xfce(run)
    except (OSError, subprocess.SubprocessError):
        return 0
    cmds = _comandos_lexa()
    previos = _leer_previos()
    devolver = previos.pop("xfce", {})
    n = 0
    for combo, cmd in actuales.items():
        if cmd in cmds:
            if combo in devolver:
                run(["xfconf-query", "-c", XFCE_CANAL, "-p", XFCE_RAIZ + combo, "-s", devolver[combo]])
            else:
                run(["xfconf-query", "-c", XFCE_CANAL, "-r", "-p", XFCE_RAIZ + combo])
            n += 1
    if devolver:
        _guardar_previos(previos)
    return n


# ---------- MATE (Ubuntu MATE) ----------
MATE_ESQUEMA = "org.mate.control-center.keybinding"
MATE_RAIZ = "/org/mate/desktop/keybindings/"
MATE_PREFIJO = "lexa-"


def _leer_mate(run):
    """Ids de /org/mate/desktop/keybindings/ (mate-settings-daemon recorre esa carpeta; no hay lista aparte)."""
    r = run(["dconf", "list", MATE_RAIZ])
    if r.returncode != 0:
        raise OSError(r.stderr.strip() or "dconf")
    return [x.strip().rstrip("/") for x in r.stdout.splitlines() if x.strip().endswith("/")]


def tiene_mate(run=None):
    try:
        return any(i.startswith(MATE_PREFIJO) for i in _leer_mate(run or _run))
    except (OSError, subprocess.SubprocessError):
        return False


def quitar_mate(run=None):
    run = run or _run
    try:
        nuestros = [i for i in _leer_mate(run) if i.startswith(MATE_PREFIJO)]
    except (OSError, subprocess.SubprocessError):
        return 0
    for i in nuestros:
        run(["dconf", "reset", "-f", f"{MATE_RAIZ}{i}/"])
    return len(nuestros)


def instalar_mate(run=None, tecla=None):
    """Un atajo por carpeta lexa-N con name/action/binding. MATE los toma al instante. Devuelve cuántos."""
    run = run or _run
    _leer_mate(run)          # que dconf ande (si no, OSError y van las instrucciones)
    quitar_mate(run)
    filas = lista(tecla, dictado=True)
    for n, (nombre, combo, cmd) in enumerate(filas, 1):
        ruta = f"{MATE_ESQUEMA}:{MATE_RAIZ}{MATE_PREFIJO}{n}/"
        run(["gsettings", "set", ruta, "name", f"Lexa: {nombre}"])
        run(["gsettings", "set", ruta, "action", cmd])
        run(["gsettings", "set", ruta, "binding", combo_gnome(combo).replace("<Super>", "<Mod4>")])  # como los de MATE
    return len(filas)


# ---------- KDE Plasma ----------
KDE_PREFIJO = "net.local.lexa-"
QT_MODS = {"SUPER": 0x10000000, "META": 0x10000000, "SHIFT": 0x02000000, "CTRL": 0x04000000, "ALT": 0x08000000}


def combo_qt(combo):
    """'SUPER + SHIFT + L' -> entero de Qt (modificadores | tecla); 'F12' -> Qt::Key_F12."""
    partes = [p.strip().upper() for p in combo.split("+") if p.strip()]
    tecla = partes[-1]
    if len(tecla) > 1 and tecla[0] == "F" and tecla[1:].isdigit():
        codigo = 0x01000030 + int(tecla[1:]) - 1
    elif len(tecla) == 1:
        codigo = ord(tecla)
    else:
        raise ValueError(combo)
    for m in partes[:-1]:
        codigo |= QT_MODS.get(m, 0)
    return codigo


def _apps_dir():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "applications"


def _kglobalaccel(metodo, firma, *args):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    try:
        return bus.call_sync("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", metodo,
                             GLib.Variant(firma, args), None, 0, 5000, None)
    except GLib.Error as e:
        raise OSError(str(e)) from e


def _accion_kde(comp, nombre):
    return [comp, "_launch", f"Lexa: {nombre}", f"Lexa: {nombre}"]


def tiene_kde(apps=None):
    return any((apps or _apps_dir()).glob(KDE_PREFIJO + "*.desktop"))


def hyprwhspr_lee_teclado(cfg=None):
    """True si hyprwhspr escucha el teclado él mismo (external_bindings: false): ahí un atajo de Lexa para dictar
    lo prendería y apagaría dos veces."""
    cfg = cfg or Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "hyprwhspr" / "config.json"
    try:
        import json
        return json.loads(Path(cfg).read_text(encoding="utf-8")).get("external_bindings") is False
    except (OSError, ValueError, AttributeError):
        return False


KDE_PRESENTE = 2   # KGlobalAccel::SetPresent: el atajo queda activo ya, sin esperar a la próxima sesión


def instalar_kde(llamar=None, apps=None, tecla=None, run=None, dictado=None, intentos=12, esperar=None):
    """Escribe un .desktop oculto por atajo y lo registra en kglobalaccel. Devuelve cuántos."""
    llamar = llamar or _kglobalaccel
    apps = apps or _apps_dir()
    apps.mkdir(parents=True, exist_ok=True)
    if dictado is None:
        dictado = not hyprwhspr_lee_teclado()
    filas = lista(tecla, dictado=dictado)
    for viejo in apps.glob(KDE_PREFIJO + "*.desktop"):   # con o sin dictado cambia la numeración
        if viejo.name not in {f"{KDE_PREFIJO}{i}.desktop" for i in range(1, len(filas) + 1)}:
            try:
                accion = [viejo.name, "_launch", "", ""]
                llamar("setForeignShortcutKeys", "(asa(ai))", accion, [])
                llamar("unRegister", "(as)", accion)
            except (OSError, ImportError):
                pass
            viejo.unlink()
    for i, (nombre, _combo, cmd) in enumerate(filas, 1):
        (apps / f"{KDE_PREFIJO}{i}.desktop").write_text(
            "[Desktop Entry]\nType=Application\n"
            f"Name=Lexa: {nombre}\nExec={cmd}\nNoDisplay=true\nX-KDE-GlobalAccel-CommandShortcut=true\n",
            encoding="utf-8")
    if shutil.which("kbuildsycoca6"):
        try:
            (run or _run)(["kbuildsycoca6"])
        except (OSError, subprocess.SubprocessError):
            pass
    pendientes = list(enumerate(filas, 1))
    # kwin lee los .desktop nuevos un rato después de kbuildsycoca6: si registramos antes, kglobalaccel los descarta
    # sin avisar (pasaba en cada instalación nueva de Kubuntu). Se registra, se mira que estén y se reintenta.
    for intento in range(intentos):
        if intento:
            (esperar or time.sleep)(1)
        for i, (nombre, combo, _cmd) in pendientes:
            accion = _accion_kde(f"{KDE_PREFIJO}{i}.desktop", nombre)
            llamar("doRegister", "(as)", accion)
            teclas = [([combo_qt(combo), 0, 0, 0],)]
            try:
                llamar("setShortcutKeys", "(asa(ai)u)", accion, teclas, KDE_PRESENTE)
            except OSError:   # kglobalaccel viejo: queda guardado y anda desde la próxima sesión
                llamar("setForeignShortcutKeys", "(asa(ai))", accion, teclas)
        pendientes = [(i, f) for i, f in pendientes if not _componente_kde(llamar, f"{KDE_PREFIJO}{i}.desktop")]
        if not pendientes:
            break
    return len(filas)


def _componente_kde(llamar, comp):
    """True si kglobalaccel ya tiene el componente (getComponent falla con NoSuchComponent si no)."""
    try:
        llamar("getComponent", "(s)", comp)
        return True
    except OSError:
        return False


def quitar_kde(llamar=None, apps=None):
    llamar = llamar or _kglobalaccel
    n = 0
    for f in sorted((apps or _apps_dir()).glob(KDE_PREFIJO + "*.desktop")):
        accion = [f.name, "_launch", "", ""]
        try:
            llamar("setForeignShortcutKeys", "(asa(ai))", accion, [])
            llamar("unRegister", "(as)", accion)
        except (OSError, ImportError):
            pass
        f.unlink()
        n += 1
    return n


# ---------- Sway ----------
# Un archivo propio en ~/.config/sway/config.d/ (Fedora ya lo incluye; si tu config no menciona config.d, Lexa
# agrega UNA línea include con backup). En Sway, Super+Shift+C recarga y Super+Shift+H/L mueven ventanas: los de
# Lexa van con Super+Alt (dictado: Super+Alt+D).
SWAY_MARCA = "# Lexa: atajos (flow-lexa atajos quitar los saca)"


def _sway_dir():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sway"


def _sway_archivo():
    return _sway_dir() / "config.d" / "60-lexa.conf"


def combo_sway(combo):
    """'SUPER + SHIFT + L' -> 'Mod4+Mod1+l' (Shift pasa a Alt: Super+Shift+letra ya es de Sway); 'F12' -> 'F12'."""
    partes = [p.strip().upper() for p in combo.split("+") if p.strip()]
    tecla = partes[-1]
    mods = {"SUPER": "Mod4", "SHIFT": "Mod1", "ALT": "Mod1", "CTRL": "Control"}
    usados = []
    for m in partes[:-1]:
        if mods.get(m) and mods[m] not in usados:
            usados.append(mods[m])
    return "+".join(usados + [tecla.lower() if len(tecla) == 1 else tecla])


def _sway_config_base():
    for p in (Path("/etc/sway/config"), Path("/usr/share/sway/config"), Path("/usr/local/etc/sway/config")):
        if p.is_file():
            return p
    return None


def _incluye_config_d(texto):
    """¿La config de Sway ya incluye la carpeta config.d del usuario?"""
    return any(m in texto for m in ("~/.config/sway/config.d", "$HOME/.config/sway/config.d", "XDG_CONFIG_HOME",
                                    str(_sway_dir() / "config.d")))


def tiene_sway():
    return _sway_archivo().is_file()


def instalar_sway(run=None, tecla=None):
    """Escribe 60-lexa.conf, se asegura de que la config lo incluya y recarga Sway. Devuelve cuántos."""
    import time
    filas = lista(tecla, dictado=True)
    arch = _sway_archivo()
    arch.parent.mkdir(parents=True, exist_ok=True)
    arch.write_text(SWAY_MARCA + "\n" + "".join(f"bindsym --no-warn {combo_sway(c)} exec {cmd}\n"
                                                for _n, c, cmd in filas), encoding="utf-8")
    cfg = _sway_dir() / "config"
    linea = f"include {arch}"
    if cfg.is_file():
        texto = cfg.read_text(encoding="utf-8")
        if not _incluye_config_d(texto) and linea not in texto:
            (cfg.parent / f"config.bak-{time.strftime('%Y%m%d-%H%M%S')}").write_text(texto, encoding="utf-8")
            cfg.write_text(texto.rstrip("\n") + f"\n\n{SWAY_MARCA}\n{linea}\n", encoding="utf-8")
    else:
        base = _sway_config_base()
        texto = base.read_text(encoding="utf-8") if base else ""
        if not _incluye_config_d(texto):   # la config del sistema no mira tu config.d: una tuya que sí
            cfg.write_text((texto.rstrip("\n") + "\n\n" if texto else "") + f"{SWAY_MARCA}\n{linea}\n",
                           encoding="utf-8")
    try:
        (run or _run)(["swaymsg", "reload"])
    except (OSError, subprocess.SubprocessError):
        pass
    return len(filas)


def quitar_sway(run=None):
    arch = _sway_archivo()
    n = 0
    if arch.is_file():
        n = sum(1 for l in arch.read_text(encoding="utf-8").splitlines() if l.startswith("bindsym"))
        arch.unlink()
    cfg = _sway_dir() / "config"
    if cfg.is_file():
        texto = cfg.read_text(encoding="utf-8")
        limpio = "\n".join(l for l in texto.splitlines() if l not in (SWAY_MARCA, f"include {arch}")).rstrip("\n")
        if limpio != texto.rstrip("\n"):
            cfg.write_text(limpio + "\n", encoding="utf-8")
    if n:
        try:
            (run or _run)(["swaymsg", "reload"])
        except (OSError, subprocess.SubprocessError):
            pass
    return n


# ---------- COSMIC (Pop!_OS 24.04) ----------
# Atajos propios en ~/.config/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom (RON; COSMIC lo relee solo).
# Super+Shift+H/L y Super+Alt+H/L ya mueven ventanas: los de Lexa van con Ctrl+Alt (dictado: Super+Alt+D).
def _cosmic_archivo():
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "cosmic" / "com.system76.CosmicSettings.Shortcuts" / "v1" / "custom"


def combo_cosmic(combo):
    """'SUPER + SHIFT + L' -> ([Ctrl, Alt], 'l'); 'SUPER + ALT + D' -> ([Super, Alt], 'd'); 'F12' -> ([], 'F12')."""
    partes = [p.strip().upper() for p in combo.split("+") if p.strip()]
    tecla = partes[-1]
    mods = partes[:-1]
    if mods == ["SUPER", "SHIFT"]:
        mods = ["CTRL", "ALT"]
    nombres = {"SUPER": "Super", "SHIFT": "Shift", "CTRL": "Ctrl", "ALT": "Alt"}
    return [nombres[m] for m in mods if m in nombres], (tecla.lower() if len(tecla) == 1 else tecla)


def _linea_cosmic(combo, cmd):
    mods, tecla = combo_cosmic(combo)
    return f'(modifiers: [{", ".join(mods)}], key: "{tecla}"): Spawn("{cmd}")'


def _partir_ron(texto):
    """Entradas de un mapa RON '{ a: b, c: d }' (cortando en comas de afuera de paréntesis y comillas)."""
    texto = texto.strip()
    if texto.startswith("{"):
        texto = texto[1:]
    if texto.endswith("}"):
        texto = texto[:-1]
    entradas, actual, prof, en_str, esc = [], [], 0, False, False
    for ch in texto:
        if en_str:
            esc = (ch == "\\") and not esc
            if ch == '"' and not esc:
                en_str = False
        elif ch == '"':
            en_str = True
        elif ch in "([{":
            prof += 1
        elif ch in ")]}":
            prof -= 1
        elif ch == "," and prof == 0:
            entradas.append("".join(actual).strip())
            actual = []
            continue
        actual.append(ch)
    entradas.append("".join(actual).strip())
    return [e for e in entradas if e and not e.startswith("//")]


def _lineas_cosmic():
    arch = _cosmic_archivo()
    if not arch.is_file():
        return []
    return _partir_ron(arch.read_text(encoding="utf-8"))


def _es_de_lexa(linea, comandos):
    return any(f'Spawn("{c}")' in linea for c in comandos)


def tiene_cosmic(run=None):
    return any(_es_de_lexa(l, _comandos_lexa()) for l in _lineas_cosmic())


def _escribir_cosmic(lineas):
    arch = _cosmic_archivo()
    arch.parent.mkdir(parents=True, exist_ok=True)
    arch.write_text("{\n" + "".join(f"    {l},\n" for l in lineas) + "}\n", encoding="utf-8")


def _clave_cosmic(linea):
    """'(modifiers: [Ctrl, Alt], key: "l"): ...' -> ('alt,ctrl', 'l'): la tecla que ocupa, sin importar el orden."""
    m = re.search(r'modifiers:\s*\[([^\]]*)\]\s*,\s*key:\s*"([^"]*)"', linea)
    if not m:
        return None
    return ",".join(sorted(x.strip().lower() for x in m.group(1).split(",") if x.strip())), m.group(2).lower()


def instalar_cosmic(run=None, tecla=None):
    """Pone los atajos de Lexa; si uno tuyo usaba la misma tecla, lo guarda y quitar_cosmic te lo devuelve."""
    filas = lista(tecla, dictado=True)
    nuevas = [_linea_cosmic(c, cmd) for _n, c, cmd in filas]
    ocupadas = {_clave_cosmic(l) for l in nuevas}
    comandos = _comandos_lexa() | {cmd for _n, _c, cmd in filas}
    previos = _leer_previos()
    guardadas = previos.get("cosmic", [])
    quedan = []
    for l in _lineas_cosmic():
        if _es_de_lexa(l, comandos):
            continue
        if _clave_cosmic(l) in ocupadas:
            if l not in guardadas:
                guardadas.append(l)
            continue
        quedan.append(l)
    if guardadas:
        previos["cosmic"] = guardadas
        _guardar_previos(previos)
    _escribir_cosmic(quedan + nuevas)
    return len(filas)


def quitar_cosmic(run=None):
    lineas = _lineas_cosmic()
    quedan = [l for l in lineas if not _es_de_lexa(l, _comandos_lexa())]
    n = len(lineas) - len(quedan)
    previos = _leer_previos()
    devolver = previos.pop("cosmic", [])
    if n or devolver:
        libres = {_clave_cosmic(l) for l in quedan}
        _escribir_cosmic(quedan + [l for l in devolver if _clave_cosmic(l) not in libres])
        if devolver:
            _guardar_previos(previos)
    return n


# ---------- despacho por escritorio ----------
class Escritorio:
    def __init__(self, ident, nombre, es, tiene, instalar, quitar, dictado):
        self.id, self.nombre, self.es, self.tiene, self.instalar, self.quitar = ident, nombre, es, tiene, instalar, quitar
        self.dictado = dictado   # Lexa pone Super+Alt+D porque hyprwhspr no deja atajo ahí


def escritorios():
    # los específicos antes que GNOME (GNOME también reconoce "ubuntu" y "pop")
    return [
        Escritorio("cinnamon", "Cinnamon", es_cinnamon, tiene_cinnamon, instalar_cinnamon, quitar_cinnamon, True),
        Escritorio("xfce", "XFCE", es_xfce, tiene_xfce, instalar_xfce, quitar_xfce, True),
        Escritorio("mate", "MATE", es_mate, tiene_mate, instalar_mate, quitar_mate, True),
        Escritorio("budgie", "Budgie", lambda env=None: es_budgie(env) and hay_esquema_budgie(), tiene_budgie,
                   instalar_budgie, quitar_budgie, True),
        Escritorio("cosmic", "COSMIC", es_cosmic, tiene_cosmic, instalar_cosmic, quitar_cosmic, True),
        Escritorio("sway", "Sway", es_sway, lambda run=None: tiene_sway(), instalar_sway, quitar_sway, True),
        Escritorio("kde", "KDE Plasma", es_kde, tiene_kde, lambda: instalar_kde(), lambda: quitar_kde(), True),
        Escritorio("pantheon", "Pantheon", es_pantheon, tiene_gnome, instalar_pantheon, quitar_gnome, True),
        Escritorio("gnome", "GNOME", es_gnome, tiene_gnome, instalar_gnome, quitar_gnome, False),
    ]


def actual(env=None):
    """El Escritorio donde Lexa sabe poner los atajos sola, o None (Hyprland u otro)."""
    return next((e for e in escritorios() if e.es(env)), None)


def tiene_actual(env=None):
    e = actual(env)
    return bool(e and e.tiene())


def quitar_todos(env=None):
    """Saca los atajos de Lexa del escritorio actual (KDE siempre: son archivos propios)."""
    n = 0
    e = actual(env)
    if e is not None and e.id != "kde":
        n += e.quitar()
    if e is not None and e.id == "budgie":
        n += quitar_gnome()     # Lexa de antes los ponía en el esquema de GNOME
    return n + quitar_kde()


def instrucciones(tecla=None):
    """Texto para cargar los atajos a mano en cualquier escritorio."""
    _id, nombre = escritorio()
    filas = [f"  {combo.replace(' ', '')}  →  {cmd}   ({n})" for n, combo, cmd in lista(tecla)]
    return tx.ATAJOS_MANUAL.format(escritorio=nombre or tx.ATAJOS_TU_ESCRITORIO) + "\n" + "\n".join(filas)


def instalar(out=print, run=None, env=None):
    """Para `flow-lexa atajos instalar` cuando no hay Hyprland."""
    e = actual(env)
    if e is None:
        out(instrucciones())
        return 0
    try:
        n = e.instalar() if run is None or e.id == "kde" else e.instalar(run)
    except (OSError, ImportError, ValueError, subprocess.SubprocessError):
        out(instrucciones())
        return 0 if e.id == "kde" else 1
    listo = {"gnome": tx.ATAJOS_GNOME_LISTO, "cinnamon": tx.ATAJOS_CINNAMON_LISTO, "kde": tx.ATAJOS_KDE_LISTO}
    out(listo.get(e.id, tx.ATAJOS_ESC_LISTO).format(n=n, escritorio=e.nombre))
    return 0
