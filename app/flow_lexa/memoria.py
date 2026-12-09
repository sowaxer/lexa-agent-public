"""Lo que Lexa recuerda de la charla, para verlo y borrarlo desde Ajustes.
La nota vive en Obsidian si elegiste una carpeta (Lexa/Memoria.md), si no en la carpeta de datos y la escribe voice (voz_memoria.py)."""
import os
import re
from pathlib import Path

from flow_lexa.paths import lexa_notas_dir

_LINEA = re.compile(r"^- (.+?)(?: \((\d{4}-\d{2}-\d{2})\))?$")


def _ruta():
    return lexa_notas_dir() / "Memoria.md"


def leer():
    try:
        lineas = _ruta().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    datos = []
    for linea in lineas:
        m = _LINEA.match(linea.strip())
        if m:
            datos.append({"texto": m.group(1), "fecha": m.group(2) or ""})
    return datos


def borrar(texto=None):
    """Borra un dato por su texto, o todos con None. Lo demás de la nota queda igual."""
    ruta = _ruta()
    if texto is None:
        ruta.unlink(missing_ok=True)
        return
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    def es_el_dato(linea):
        m = _LINEA.match(linea.strip())
        return bool(m) and m.group(1) == texto
    tmp = ruta.with_name(f"{ruta.name}.{os.getpid()}.tmp")
    tmp.write_text("\n".join(l for l in lineas if not es_el_dato(l)) + "\n", encoding="utf-8")
    os.replace(tmp, ruta)
