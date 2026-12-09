"""Atajos de Lexa en Hyprland: un archivo de binds propio y UNA línea de include en tu config.

    flow-lexa atajos instalar [--dictado auto|copilot|alt]
    flow-lexa atajos quitar
    flow-lexa atajos mostrar

Soporta config Lua (hyprland.lua) y clásica (hyprland.conf). Nunca pisa una combinación que tu
config ya use para otra cosa, y antes de tocar tu archivo hace un backup <archivo>.bak-FECHA.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from glob import glob
from pathlib import Path

from flow_lexa import ajustes, tecla_lexa
from flow_lexa import textos as tx

NOMBRE = "flow-lexa-binds"
MARCA = "Flow Lexa: atajos (flow-lexa atajos quitar)"
CONF_LINEA = f"source = ~/.config/hypr/{NOMBRE}.conf"
LUA_LINEA = tecla_lexa.LINEA_CARGA
COPILOT = "SUPER + SHIFT + code:201"
ALT_D = "SUPER + ALT + D"
_BIN = ".local/bin"


# ---------- rutas y formato ----------
def dir_hypr():
    return Path.home() / ".config" / "hypr"


def principal():
    """(formato, ruta de la config del usuario o None). Lua gana si existen las dos."""
    d = dir_hypr()
    if (d / "hyprland.lua").is_file():
        return "lua", d / "hyprland.lua"
    if (d / "hyprland.conf").is_file():
        return "conf", d / "hyprland.conf"
    return "lua", None


def ruta_binds(formato):
    return dir_hypr() / f"{NOMBRE}.{formato}"


def linea_include(formato):
    return LUA_LINEA if formato == "lua" else CONF_LINEA


# ---------- detección de Copilot ----------
def _bit(valor_hex_words, n):
    ancho = 64 if sys.maxsize > 2**32 else 32
    total = 0
    for w in valor_hex_words:
        total = (total << ancho) | int(w, 16)
    return bool(total >> n & 1)


def _nombres_hyprctl():
    try:
        r = subprocess.run(["hyprctl", "devices", "-j"], capture_output=True, text=True, timeout=3)
        if r.returncode != 0:
            return None
        import json
        return [str(k.get("name", "")) for k in json.loads(r.stdout).get("keyboards", [])]
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None


def detectar_copilot(proc="/proc/bus/input/devices", nombres=None):
    """True si algún teclado declara la tecla F23 (la que manda Copilot, code:201).

    Si no se puede saber, False."""
    try:
        texto = Path(proc).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    if nombres is None:
        nombres = _nombres_hyprctl()
    norm = {re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-") for n in nombres or [] if n}
    for bloque in texto.split("\n\n"):
        nom = re.search(r'^N: Name="(.*)"', bloque, re.M)
        if not nom or not re.search(r"^H: .*\bkbd\b", bloque, re.M):
            continue
        nombre = nom.group(1)
        if "copilot" in nombre.lower():
            return True
        if norm and re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-") not in norm:
            continue
        k = re.search(r"^B: KEY=(.*)$", bloque, re.M)
        if k:
            try:
                if _bit(k.group(1).split(), 193):
                    return True
            except ValueError:
                pass
    return False


def elegir_dictado(forzar=None, copilot=None):
    """→ 'copilot' | 'alt'. forzar='auto' redetecta; sin forzar usa lo guardado, si no detecta."""
    forzar = (forzar or "").strip().lower() or None
    if forzar not in (None, "auto", "copilot", "alt"):
        raise ValueError(tx.ATAJOS_DICTADO_INVALIDO)
    if forzar in ("copilot", "alt"):
        eleccion = forzar
    else:
        guardado = (ajustes.leer("tecla_dictado") or "").strip().lower()
        if forzar is None and guardado in ("copilot", "alt"):
            return guardado
        hay = detectar_copilot() if copilot is None else copilot
        eleccion = "copilot" if hay else "alt"
    ajustes.guardar("tecla_dictado", eleccion)
    return eleccion


# ---------- lectura de la config del usuario ----------
def _expandir(ruta):
    return os.path.expanduser(os.path.expandvars(ruta.strip().strip('"\'')))


def _incluidos(texto, ruta, formato):
    base = Path(ruta).parent
    salida = []
    if formato == "conf":
        for m in re.finditer(r"^\s*source\s*=\s*(\S.*?)\s*$", texto, re.M):
            p = _expandir(m.group(1))
            p = p if os.path.isabs(p) else str(base / p)
            salida += [Path(x) for x in sorted(glob(p))]
    else:
        for m in re.finditer(r"^[^-\n]*\bdofile\(([^\n]*)\)", texto, re.M):
            partes = re.findall(r'"([^"]*)"', m.group(1))
            if not partes:
                continue
            p = "".join(partes)
            if "HOME" in m.group(1) and p.startswith("/"):
                p = str(Path.home()) + p
            p = _expandir(p)
            salida.append(Path(p) if os.path.isabs(p) else base / p)
        for m in re.finditer(r'^[^-\n]*\brequire\(\s*"([^"]+)"\s*\)', texto, re.M):
            salida.append(base / (m.group(1).replace(".", "/") + ".lua"))
    return salida


def archivos_config():
    """[(ruta, texto, formato)] de la config del usuario y todo lo que incluye (sin repetir)."""
    formato, raiz = principal()
    if raiz is None:
        return []
    vistos, cola, res = set(), [(raiz, formato)], []
    while cola:
        ruta, fmt = cola.pop(0)
        try:
            real = ruta.resolve()
        except OSError:
            continue
        if real in vistos or not ruta.is_file():
            continue
        vistos.add(real)
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        res.append((ruta, texto, fmt))
        cola += [(p, "conf" if p.suffix == ".conf" else "lua") for p in _incluidos(texto, ruta, fmt)]
    return res


_MODS = {"SUPER": "SUPER", "MOD4": "SUPER", "WIN": "SUPER", "META": "SUPER", "MAINMOD": "SUPER",
         "$MAINMOD": "SUPER", "CTRL": "CTRL", "CONTROL": "CTRL", "ALT": "ALT", "MOD1": "ALT",
         "SHIFT": "SHIFT"}


def _combo(mods, tecla):
    ms = set()
    for t in re.split(r"[\s+_]+", mods.strip()):
        if t:
            ms.add(_MODS.get(t.upper(), t.upper()))
    return frozenset(ms), tecla.strip().lower()


def combo_de(spec):
    partes = [p.strip() for p in spec.split("+")]
    return _combo(" ".join(partes[:-1]), partes[-1])


def combos_usados(archivos):
    """{combo: [comandos]} de los binds del usuario (ignora el archivo de Lexa)."""
    usados = {}
    variables = {}
    for _r, texto, _f in archivos:
        variables.update(re.findall(r"^\s*\$(\w+)\s*=\s*(\S+)", texto, re.M))
    for ruta, texto, fmt in archivos:
        if NOMBRE in ruta.name:
            continue
        for linea in texto.splitlines():
            if fmt == "conf":
                m = re.match(r"^\s*bind\w*\s*=\s*([^,]*),\s*([^,]+),\s*(.*)$", linea)
                if m:
                    mods = re.sub(r"\$(\w+)", lambda x: variables.get(x.group(1), x.group(0)), m.group(1))
                    usados.setdefault(_combo(mods, m.group(2)), []).append(m.group(3))
            else:
                m = re.match(r"^\s*hl\.bind\(\s*(.+?)\s*,\s*hl\.", linea)
                if m:
                    arg = re.sub(r"\bmainMod\b", '"SUPER"', m.group(1))
                    spec = "".join(re.findall(r'"([^"]*)"', arg)) if '"' in arg else ""
                    if "+" in spec:
                        usados.setdefault(combo_de(spec), []).append(linea)
                    elif spec:
                        usados.setdefault(_combo("", spec), []).append(linea)
    return usados


def _es_de_lexa(cmds):
    return all("voz" in c or "charla-alternar" in c or NOMBRE in c for c in cmds)


def ya_tiene_binds(archivos):
    """El usuario ya tiene a mano los binds de Lexa (voz-indicador + code:201)."""
    todo = "\n".join(t for r, t, _ in archivos if NOMBRE not in r.name)
    return "voz-indicador" in todo and "code:201" in todo


def tiene_include(archivos):
    return any(NOMBRE in t for _, t, _ in archivos)


# ---------- generador ----------
def _grupos(tecla, dictado):
    """[(nombre, combo_texto, [(comando, release)])]"""
    tecla_d = tecla_lexa.leer_dictar() or (COPILOT if dictado == "copilot" else ALT_D)
    return [
        (tx.ATAJOS_N_LEXA, tecla, [("voz --f12", False), ("voz-indicador soltar", True)]),
        (tx.ATAJOS_N_DICTADO, tecla_d, [("voz-indicador", False), ("voz-indicador soltar", "ignore")]),
        (tx.ATAJOS_N_CHARLA, "SUPER + SHIFT + L", [("voz-isla --alternar", False)]),
        (tx.ATAJOS_N_HISTORIAL, "SUPER + SHIFT + H", [("voz-historial", False)]),
        (tx.ATAJOS_N_COMANDO, "SUPER + SHIFT + C", [("voz-comando", False)]),
    ]


def _lua(combo, cmd, rel):
    if cmd.startswith("voz-indicador soltar") and rel == "ignore":
        combo = combo.split(" + ")[-1]
    opc = ""
    if rel == "ignore":
        opc = ", { release = true, ignore_mods = true }"
    elif rel:
        opc = ", { release = true }"
    return f'hl.bind("{combo}", hl.dsp.exec_cmd(bin .. "{cmd}"){opc})\n'


def _conf(combo, cmd, rel):
    partes = [p.strip() for p in combo.split(" + ")]
    if rel == "ignore":
        partes = partes[-1:]
    mods, tecla = " ".join(partes[:-1]), partes[-1]
    flag = {"ignore": "bindri", True: "bindr", False: "bind"}[rel]
    return f"{flag} = {mods}, {tecla}, exec, {Path.home() / _BIN}/{cmd}\n"


def generar(formato, tecla, dictado, omitir=()):
    """Texto del archivo de binds. omitir: nombres de grupos a no escribir."""
    if formato == "lua":
        out = ("-- Generado por Flow Lexa (flow-lexa atajos / Ajustes). Se reescribe solo.\n"
               'local bin = os.getenv("HOME") .. "/.local/bin/"\n')
        f = _lua
    else:
        out = "# Generado por Flow Lexa (flow-lexa atajos / Ajustes). Se reescribe solo.\n"
        f = _conf
    for nombre, combo, binds in _grupos(tecla, dictado):
        if nombre in omitir:
            continue
        for cmd, rel in binds:
            out += f(combo, cmd, rel)
    return out


def _omitidos(tecla, dictado, archivos):
    usados = combos_usados(archivos)
    omit = []
    for nombre, combo, _ in _grupos(tecla, dictado):
        cmds = usados.get(combo_de(combo))
        if cmds:
            # Ya está en la config del usuario: si es de Lexa ya anda (repetirlo dispara dos veces);
            # si es de otra cosa, no se pisa. En los dos casos no va al archivo de Lexa.
            omit.append((nombre, combo, _es_de_lexa(cmds)))
    return omit


def _backup(ruta):
    b = ruta.with_name(f"{ruta.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(ruta, b)
    return b


def _escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, ruta)


def _reescribir_conservando_modo(ruta, texto):
    """Reemplazo atómico de un archivo del usuario: mismo modo, y si es un symlink (dotfiles) se escribe el destino."""
    from flow_lexa import io_atomico
    real = os.path.realpath(ruta)
    try:
        modo = os.stat(real).st_mode & 0o7777
    except OSError:
        modo = 0o644
    io_atomico.escribir_unico(real, texto, modo)


def recargar():
    """hyprctl reload solo si hay Hyprland corriendo. → True/False/None (no aplica)."""
    if not shutil.which("hyprctl") or not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return None
    return tecla_lexa.recargar()


def regenerar(tecla=None):
    """Reescribe solo el archivo de binds (lo usa Ajustes al cambiar la tecla). → ruta."""
    formato, _ = principal()
    tecla = tecla or tecla_lexa.leer()
    dictado = elegir_dictado()
    omit = [n for n, _c, _l in _omitidos(tecla, dictado, archivos_config())]
    ruta = ruta_binds(formato)
    if ruta.exists():
        shutil.copy2(ruta, ruta.with_name(ruta.name + ".bak"))
    _escribir(ruta, generar(formato, tecla, dictado, omit))
    return ruta


# ---------- comandos ----------
def instalar(dictado=None, copilot=None, out=print):
    formato, main = principal()
    if main is None:
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            out(tx.ATAJOS_SIN_CONFIG.format(dir=dir_hypr()))
            return 1
        from flow_lexa import atajos_escritorio  # GNOME, KDE, XFCE, Sway…: sin Hyprland
        return atajos_escritorio.instalar(out=out)
    archivos = archivos_config()
    if ya_tiene_binds(archivos) and not tiene_include(archivos):
        out(tx.ATAJOS_YA_TUYOS)
        return 0
    tecla = tecla_lexa.leer()
    eleccion = elegir_dictado(dictado, copilot)
    omit = _omitidos(tecla, eleccion, archivos)
    for nombre, combo, de_lexa in omit:
        if not de_lexa:
            out(tx.ATAJOS_OMITIDO.format(nombre=nombre, combo=combo))
    ruta = ruta_binds(formato)
    nuevo = generar(formato, tecla, eleccion, [n for n, _c, _l in omit])
    cambio = not ruta.exists() or ruta.read_text(encoding="utf-8") != nuevo
    if cambio:
        if ruta.exists():
            _backup(ruta)
        _escribir(ruta, nuevo)
    agregado = False
    if not tiene_include(archivos):
        _backup(main)
        t = main.read_text(encoding="utf-8")
        pref = "\n" if t and not t.endswith("\n") else ""
        c = "--" if formato == "lua" else "#"
        _reescribir_conservando_modo(main, f"{t}{pref}{c} {MARCA}\n{linea_include(formato)}\n")
        agregado = True
    if not (cambio or agregado):
        out(tx.ATAJOS_NADA)
        return 0
    out(tx.ATAJOS_LISTO.format(archivo=ruta, dictado=etiqueta_dictado(eleccion)))
    if recargar() is False:
        out(tx.ATAJOS_RECARGA)
    return 0


def etiqueta_dictado(eleccion):
    propia = tecla_lexa.leer_dictar()
    if propia:
        return propia.replace(" + ", "+")
    return (COPILOT if eleccion == "copilot" else ALT_D).replace(" + ", "+")


def quitar(out=print):
    n = 0
    for formato in ("lua", "conf"):
        for ruta, texto, _f in archivos_config():
            lin = linea_include(formato)
            if lin not in texto or NOMBRE in ruta.name:
                continue
            c = "--" if formato == "lua" else "#"
            nuevo = texto.replace(f"{c} {MARCA}\n", "").replace(lin + "\n", "").replace(lin, "")
            if nuevo != texto:
                _backup(ruta)
                _reescribir_conservando_modo(ruta, nuevo)
                n += 1
        ruta = ruta_binds(formato)
        if ruta.exists():
            _backup(ruta)
            ruta.unlink()
            n += 1
    try:
        from flow_lexa import atajos_escritorio
        n += atajos_escritorio.quitar_todos()
    except Exception:
        pass
    out(tx.ATAJOS_QUITADO if n else tx.ATAJOS_NADA_QUITAR)
    if n:
        recargar()
    return 0


def mostrar(out=print):
    formato, main = principal()
    out(f"{tx.ATAJOS_FORMATO}: {formato}  ({main or tx.ATAJOS_SIN_ARCHIVO})")
    arch = archivos_config()
    out(f"{tx.ATAJOS_INCLUDE}: {tx.ATAJOS_SI if tiene_include(arch) else tx.ATAJOS_NO}")
    out(f"{tx.ATAJOS_DICTADO_AJUSTE}: {ajustes.leer('tecla_dictado') or 'auto'}")
    ruta = ruta_binds(formato)
    if ruta.exists():
        out(f"--- {ruta}")
        out(ruta.read_text(encoding="utf-8").rstrip("\n"))
    else:
        out(tx.ATAJOS_SIN_ARCHIVO_BINDS)
    return 0


def cmd_atajos(argv):
    import argparse
    p = argparse.ArgumentParser(prog="flow-lexa atajos")
    p.add_argument("accion", choices=["instalar", "quitar", "mostrar"])
    p.add_argument("--dictado", choices=["auto", "copilot", "alt"])
    a = p.parse_args(argv)
    if a.accion == "instalar":
        return instalar(a.dictado)
    return quitar() if a.accion == "quitar" else mostrar()
