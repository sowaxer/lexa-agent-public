"""Tecla de Lexa configurable.

La tecla se guarda en Ajustes (tecla_lexa, F12 por defecto) y se escribe en un archivo de binds
de Hyprland (~/.config/hypr/flow-lexa-binds.lua) que tu config carga con una sola línea.
"""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from flow_lexa import ajustes
from flow_lexa import textos as tx

DEFECTO = "F12"
MODS = ("SUPER", "CTRL", "ALT", "SHIFT")
_ALIAS = {"CONTROL": "CTRL", "META": "SUPER", "WIN": "SUPER", "MOD4": "SUPER"}
_CLAVE = re.compile(r"^(code:\d+|[A-Za-z0-9_]+)$")
_SOLA_NO = re.compile(
    r"^([A-Za-z0-9]|space|Return|Escape|BackSpace|Tab|Delete|minus|plus|comma|period|slash)$", re.I)
LINEA_CARGA = 'dofile(os.getenv("HOME") .. "/.config/hypr/flow-lexa-binds.lua")'


def normalizar(spec):
    """'super+f10' → 'SUPER + F10'. ValueError si no sirve como tecla de Lexa."""
    partes = [p.strip() for p in str(spec or "").replace("+", " + ").split("+") if p.strip()]
    mods, tecla = [], None
    for p in partes:
        up = _ALIAS.get(p.upper(), p.upper())
        if up in MODS:
            if up not in mods:
                mods.append(up)
        elif tecla is None and _CLAVE.match(p):
            tecla = p if p.lower().startswith("code:") else (
                p.upper() if len(p) == 1 or re.fullmatch(r"[Ff]\d{1,2}", p) else p)
        else:
            raise ValueError(tx.TECLA_NO_ENTIENDO)
    if tecla is None:
        raise ValueError(tx.TECLA_FALTA)
    if not mods and _SOLA_NO.match(tecla):
        raise ValueError(
            tx.TECLA_SOLA)
    return " + ".join([m for m in MODS if m in mods] + [tecla])


def leer(path=None):
    try:
        return normalizar(ajustes.leer("tecla_lexa", path=path) or DEFECTO)
    except ValueError:
        return DEFECTO


DICTAR_DEFECTO = "SUPER + ALT + D"


def leer_dictar(path=None):
    """Tecla de dictado elegida por la persona ('' = la de siempre: Copilot si el teclado la tiene, si no Super+Alt+D)."""
    try:
        v = ajustes.leer("tecla_dictar", path=path) or ""
        return normalizar(v) if v.strip() else ""
    except Exception:   # sin base de datos (tests, primera vez): la tecla de siempre
        return ""


def etiqueta_dictar(path=None):
    return (leer_dictar(path) or DICTAR_DEFECTO).replace(" + ", "+")


def ruta_binds():
    env = os.environ.get("FLOW_LEXA_BINDS")
    return Path(env) if env else Path.home() / ".config" / "hypr" / "flow-lexa-binds.lua"


def texto_lua(tecla):
    return (
        "-- Generado por Flow Lexa (Ajustes > Voz y atajos). Se reescribe al cambiar la tecla.\n"
        'local bin = os.getenv("HOME") .. "/.local/bin/"\n'
        f'hl.bind("{tecla}", hl.dsp.exec_cmd(bin .. "voz --f12"))\n'
        f'hl.bind("{tecla}", hl.dsp.exec_cmd(bin .. "voz-indicador soltar"), {{ release = true }})\n'
    )


def escribir(tecla, ruta=None):
    if ruta is None and not os.environ.get("FLOW_LEXA_BINDS"):
        from flow_lexa import atajos_hypr   # archivo completo (formato lua o conf), sin duplicar lógica
        return atajos_hypr.regenerar(tecla)
    ruta = Path(ruta) if ruta else ruta_binds()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists():
        shutil.copy2(ruta, ruta.with_name(ruta.name + ".bak"))
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(texto_lua(tecla), encoding="utf-8")
    os.replace(tmp, ruta)
    return ruta


def recargar():
    try:
        r = subprocess.run(["hyprctl", "reload"], capture_output=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def aplicar(spec):
    """Guarda la tecla, reescribe el archivo de binds y recarga Hyprland. → (tecla, recargó)."""
    tecla = normalizar(spec)
    escribir(tecla)
    ajustes.guardar("tecla_lexa", tecla)
    return tecla, recargar()


def migrar(binds_lua):
    """Cambia los dos binds fijos de F12 por la carga del archivo generado, con backup.

    → 'ya' (ya estaba), 'hecho' o 'manual' (no reconocí tu config: agregá LINEA_CARGA a mano).
    """
    binds_lua = Path(binds_lua)
    texto = binds_lua.read_text(encoding="utf-8")
    if "flow-lexa-binds" in texto:
        return "ya"
    patron = re.compile(
        r'^hl\.bind\("F12", hl\.dsp\.exec_cmd\(os\.getenv\("HOME"\) \.\. "/\.local/bin/voz --f12"\)\)\n'
        r'hl\.bind\("F12", hl\.dsp\.exec_cmd\(os\.getenv\("HOME"\) \.\. "/\.local/bin/voz-indicador soltar"\), '
        r'\{ release = true \}\)\n', re.M)
    if not patron.search(texto):
        return "manual"
    shutil.copy2(binds_lua, binds_lua.with_name(f"{binds_lua.name}.bak-tecla-{time.strftime('%Y%m%d-%H%M%S')}"))
    binds_lua.write_text(patron.sub(LINEA_CARGA + "\n", texto, count=1), encoding="utf-8")
    return "hecho"


def etiqueta(tecla=None):
    """Para mostrar en la interfaz: 'SUPER + F10' → 'SUPER+F10'."""
    return (tecla or leer()).replace(" + ", "+")
